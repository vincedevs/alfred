"""Questions a background job asks you: "may I send this email?" or "this year or the
last five?". The job waits, Alfred asks you out loud, and your answer lets it carry on.

A question is saved in the database while it waits. Nobody answering within
QUESTION_TIMEOUT seconds counts as "no"; so does Alfred restarting meanwhile.
"""

import asyncio
import re
import time
from collections.abc import Callable

from loguru import logger

from alfred import display
from alfred.db import Database, Question

QUESTION_TIMEOUT = 5 * 60  # seconds; a voice assistant shouldn't leave things hanging
HEARD_WITHIN = 120  # a spoken yes or no answers a question asked this many seconds ago
JUST_ANSWERED = 30  # seconds an answer counts as just given, when the delegate passes it too
LATE_COPY = 8  # seconds after a heard yes or no that the delegate's copy of it may arrive
YES = {"yes", "y", "yeah", "yep", "approved"}  # anything else is a no


SAYS_YES = {"yes", "yeah", "yep", "yup", "sure"}
SAYS_NO = {"no", "nope"}
HEDGES = {"but", "not", "except", "only", "wait", "which", "what", "why", "how", "maybe"}


def spoken_decision(text: str) -> str | None:
    """A short, plain spoken yes or no ("Yes, delete them", "No"), as yes, always or no;
    None for anything longer, hedged or unclear: the delegate decides those."""
    words = re.findall(r"[a-z']+", text.lower())
    if not words or len(words) > 6 or HEDGES & set(words):
        return None
    if words[0] in SAYS_NO:
        return "no"
    if words[0] in SAYS_YES or words[0] == "always":
        return "always" if "always" in words or "again" in words else "yes"
    return None


def asked_last(alfred_said: str) -> bool:
    """His last words were an approval question: they're asked as "May I …?"."""
    said = alfred_said.lower()
    return "may i" in said and said.rstrip(" .!\"'”").endswith("?")


def is_decision(answer: str | None) -> bool:
    """A plain yes, always or no: what a yes-or-no question takes."""
    word = (answer or "").strip().lower().rstrip(".!")
    return word in YES or word in ("always", "no", "n", "nope")


def is_yes(answer: str | None) -> bool:
    return (answer or "").strip().lower().rstrip(".!") in YES


def is_always(answer: str | None) -> bool:
    """ "always": yes, and don't ask again today for this kind of action in this project."""
    return (answer or "").strip().lower().rstrip(".!") == "always"


class Questions:
    def __init__(self, db: Database, timeout: float = QUESTION_TIMEOUT):
        self._db = db
        self._timeout = timeout
        self._waiting: dict[int, asyncio.Future] = {}  # question id -> its answer
        # Called with each new question: Alfred says it (voice.py), or wakes up to say it.
        self.on_asked: list[Callable[[Question], None]] = []
        self.new_question = asyncio.Event()  # __main__.py wakes Alfred up with this
        self._answered_at: dict[int, float] = {}  # task -> when its last answer was given
        self._heard: dict[int, tuple[float, str]] = {}  # task -> (when, yes or no) heard
        db.expire_waiting_questions()  # from before a restart: nobody is waiting for those

    async def ask(
        self, task_id: int, kind: str, text: str, timeout: float | None = None, detail: str = ""
    ) -> str | None:
        """kind: "approve" (yes or no) or "clarify" (any answer). None if nobody answered
        within `timeout` seconds (QUESTION_TIMEOUT unless given). detail: shown on screen
        with it (the exact command), not said."""
        timeout = timeout or self._timeout
        question = self._db.add_question(task_id, kind, text)
        answer = asyncio.get_running_loop().create_future()
        self._waiting[question.id] = answer
        logger.info(f"Task {task_id} asks: {text}")
        display.asking(question.id, task_id, text, detail)
        self.new_question.set()
        for listener in list(self.on_asked):
            listener(question)
        try:
            said = await asyncio.wait_for(answer, timeout)
        except TimeoutError:
            logger.info(f"Task {task_id}: no answer within {timeout:.0f} s")
            self._db.close_question(question.id, "expired")
            said = None
        finally:
            self._waiting.pop(question.id, None)
            display.closed(question.id)
        display.answered(text, said)
        return said

    def answer(self, task_id: int, text: str) -> Question | None:
        """Answer the job's oldest waiting question. None if it has none."""
        question = next((q for q in self.waiting() if q.task_id == task_id), None)
        if question is None:
            return None
        logger.info(f"Task {task_id}: you answered {text!r}")
        self._answered_at[task_id] = time.monotonic()
        self._db.close_question(question.id, "answered", text)
        if future := self._waiting.get(question.id):
            future.set_result(text)
        return question

    def answer_from_speech(self, text: str, alfred_said: str = "") -> Question | None:
        """You said a plain yes or no while one yes-or-no question waits, just asked, and
        it was the last thing Alfred said (alfred_said: his last words): it's passed on
        now, not left to the voice model, which can miss a quick reply. A yes to anything
        else he asked ("the site, or the repository too?") is left to the voice model."""
        decision = spoken_decision(text)
        waiting = [q for q in self.waiting() if q.kind == "approve"]
        if decision is None or len(waiting) != 1 or not asked_last(alfred_said):
            return None
        if time.time() - waiting[0].created_at > HEARD_WITHIN:
            return None
        logger.info(f"Task {waiting[0].task_id}: heard {decision!r} in {text!r}")
        self._heard[waiting[0].task_id] = (time.time(), decision)
        return self.answer(waiting[0].task_id, decision)

    def just_answered(self, task_id: int) -> bool:
        return time.monotonic() - self._answered_at.get(task_id, -1e9) < JUST_ANSWERED

    def late_copy(self, question: Question, answer: str) -> bool:
        """The delegate passing on a yes or no that was already heard and passed on (by
        answer_from_speech) moments ago, now that the task has asked something new: it
        belongs to the earlier question. A real reply to this one, a plain yes or no, is
        heard the same way; only the delegate's copy arrives this soon."""
        when, decision = self._heard.get(question.task_id, (0.0, ""))
        said = (answer or "").strip().lower().rstrip(".!")
        same = said == decision or (decision == "yes" and is_yes(answer))
        return same and question.created_at >= when and time.time() - when < LATE_COPY

    def waiting(self) -> list[Question]:
        return self._db.waiting_questions()

    def cancel_for_task(self, task_id: int) -> None:
        """The job ended (stopped, say) while asking: its questions no longer need answers."""
        for question in self.waiting():
            if question.task_id == task_id:
                self._db.close_question(question.id, "expired")
                if future := self._waiting.get(question.id):
                    future.cancel()
