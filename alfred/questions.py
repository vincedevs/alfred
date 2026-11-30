"""Questions a background job asks you: "may I send this email?" or "this year or the
last five?". The job waits, Alfred asks you out loud, and your answer lets it carry on.

A question is saved in the database while it waits. Nobody answering within
QUESTION_TIMEOUT seconds counts as "no"; so does Alfred restarting meanwhile.
"""

import asyncio
from collections.abc import Callable

from loguru import logger

from alfred import display
from alfred.db import Database, Question

QUESTION_TIMEOUT = 5 * 60  # seconds; a voice assistant shouldn't leave things hanging
YES = {"yes", "y", "yeah", "yep", "approved"}  # anything else is a no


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
        self._db.close_question(question.id, "answered", text)
        if future := self._waiting.get(question.id):
            future.set_result(text)
        return question

    def waiting(self) -> list[Question]:
        return self._db.waiting_questions()

    def cancel_for_task(self, task_id: int) -> None:
        """The job ended (stopped, say) while asking: its questions no longer need answers."""
        for question in self.waiting():
            if question.task_id == task_id:
                self._db.close_question(question.id, "expired")
                if future := self._waiting.get(question.id):
                    future.cancel()
