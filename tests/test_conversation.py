"""The conversation's parts: closing when quiet, the delegate's tools, and announcements."""

import asyncio
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from alfred import idle
from alfred import questions as questions_module
from alfred.agent import Agent
from alfred.announcer import Announcer, opening_messages
from alfred.apps import Apps
from alfred.audit import AuditLog
from alfred.config import Config
from alfred.db import Database
from alfred.idle import QuietTimer
from alfred.memory import Memory
from alfred.projects import Projects
from alfred.questions import Questions
from alfred.reminders import Reminders
from alfred.skills import Skills
from alfred.tools import delegate_tools


class Fake:
    """Stands in for the pipeline worker and the audio engine."""

    def __init__(self):
        self.played, self.frames = [], []
        self.speaking = False

    def play(self, sound):
        self.played.append(sound)

    async def queue_frame(self, frame):
        self.frames.append(type(frame).__name__)

    async def cancel(self, reason=None):
        self.frames.append("cancel")


def timer(monkeypatch, busy=False):
    monkeypatch.setattr(idle, "WARNING_SECONDS", 0.05)
    monkeypatch.setattr(idle, "GOODBYE_STARTS_WITHIN", 0.05)
    monkeypatch.setattr(idle, "GOODBYE_PAUSE", 0.02)
    monkeypatch.setattr(idle, "LISTEN_EVERY", 0.005)
    fake, closed = Fake(), []
    return fake, closed, QuietTimer(fake, fake, "tone", 25, lambda: busy, lambda: closed.append(1))


def test_quiet_warns_then_closes(monkeypatch):
    async def main():
        fake, closed, quiet = timer(monkeypatch)
        clock = SimpleNamespace(monotonic=lambda: 1_234_567.891)  # a Pi up for days
        monkeypatch.setattr(idle, "time", clock)  # idle.py's clock only, not asyncio's
        await quiet.on_idle()
        assert fake.played == ["tone"] and fake.frames == []
        await asyncio.sleep(0.1)
        assert fake.frames == ["EndFrame"] and closed

    asyncio.run(main())


def test_speaking_after_the_warning_keeps_it_open(monkeypatch):
    async def main():
        fake, _, quiet = timer(monkeypatch)
        await quiet.on_idle()
        quiet.you_spoke()
        await asyncio.sleep(0.1)
        assert fake.frames == []

    asyncio.run(main())


def test_no_tone_while_his_answer_to_you_is_coming(monkeypatch):
    async def main():  # you asked after his last words: the quiet counts from your question
        fake, _, quiet = timer(monkeypatch)
        quiet.you_spoke()
        await quiet.on_idle()
        assert fake.played == [] and fake.frames == []
        quiet._quiet_since -= 25  # then nobody speaks for the whole time: the tone
        await quiet.on_idle()
        assert fake.played == ["tone"]

    asyncio.run(main())


def test_stays_open_while_the_agent_works(monkeypatch):
    async def main():
        fake, _, quiet = timer(monkeypatch, busy=True)
        await quiet.on_idle()
        assert fake.played == []

    asyncio.run(main())


def test_go_to_sleep_closes_as_soon_as_the_goodbye_ends(monkeypatch):
    async def main():
        fake, closed, quiet = timer(monkeypatch)
        monkeypatch.setattr(idle, "GOODBYE_STARTS_WITHIN", 5)  # not waited for once he spoke
        quiet.sleep_after_goodbye()
        fake.speaking = True
        await asyncio.sleep(0.03)
        fake.speaking = False
        await asyncio.sleep(0.1)
        assert fake.frames == ["cancel"] and closed

    asyncio.run(main())


def test_go_to_sleep_closes_when_the_goodbye_turn_ends(monkeypatch):
    async def main():
        fake, closed, quiet = timer(monkeypatch)
        monkeypatch.setattr(idle, "GOODBYE_PAUSE", 5)  # the turn's end is enough
        monkeypatch.setattr(idle, "GOODBYE_STARTS_WITHIN", 5)
        quiet.sleep_after_goodbye()
        fake.speaking = True
        await asyncio.sleep(0.03)
        fake.speaking = False
        quiet.goodbye_said()  # a second goodnight would come next: it isn't waited for
        await asyncio.sleep(0.3)
        assert fake.frames == ["cancel"] and closed

    asyncio.run(main())


def test_go_to_sleep_closes_after_the_goodbye(monkeypatch):
    async def main():
        fake, closed, quiet = timer(monkeypatch)
        quiet.sleep_after_goodbye()
        fake.speaking = True  # "Goodnight, sir."
        await asyncio.sleep(0.08)
        assert fake.frames == []
        fake.speaking = False
        await asyncio.sleep(0.08)
        assert fake.frames == ["cancel"] and closed and fake.played == []  # no tone

    asyncio.run(main())


class Params:
    async def result_callback(self, result):
        self.result = result


def services(tmp_path, run):
    config = Config(openai_api_key="sk-test", data_dir=tmp_path)
    db = Database(config.database_path)
    questions = Questions(db)
    memory = Memory(db, config)
    agent = Agent(
        db,
        config,
        questions,
        AuditLog(config.audit_path),
        Projects(config.projects_dir),
        Skills(config.skills_dir),
        run=run,
    )
    tools = {
        t.__name__: t
        for t in delegate_tools(
            agent,
            db,
            questions,
            memory,
            Reminders(db, config.tz),
            Apps(agent.projects, lambda port: f"http://host:{port}/"),
        )
    }
    return db, questions, agent, tools


def test_the_delegate_hands_work_to_the_agent(tmp_path):
    async def run(task_id, project, request, resuming):
        return f"Did it in {project}."

    async def main():
        db, _, _, tools = services(tmp_path, run)
        params = Params()
        await tools["do_task"](params, request="add a dark mode", project="the Portfolio")
        assert params.result["status"] == "done" and params.result["project"] == "portfolio"
        assert db.untold_results() == []  # answered now, not again later
        await tools["task_status"](params)
        assert params.result["tasks"][0]["result"] == "Did it in portfolio."

    asyncio.run(main())


def test_the_clock_gives_the_time_now_not_when_the_conversation_began(tmp_path):
    async def main():
        _, _, agent, tools = services(tmp_path, None)
        params = Params()
        await tools["clock"](params)
        now = agent._config.now()
        assert params.result["now"].startswith(f"{now:%A %d %B %Y}")
        assert "When this conversation started" in agent._config.context_text()

    asyncio.run(main())


def test_a_yes_or_no_question_takes_only_yes_always_or_no(tmp_path):
    async def main():
        _, questions, _, tools = services(tmp_path, None)
        params = Params()
        asking = asyncio.create_task(questions.ask(9, "approve", "May I delete it?"))
        await asyncio.sleep(0.01)
        wordy = "Yes. The user already said to delete both."  # was taken as a no
        await tools["answer_task"](params, task_id=9, answer=wordy)
        assert "exactly" in params.result["note"] and not asking.done()
        await tools["answer_task"](params, task_id=9, answer="Yes.")
        assert await asking == "Yes."
        clarify = asyncio.create_task(questions.ask(9, "clarify", "Which repository?"))
        await asyncio.sleep(0.01)
        await tools["answer_task"](params, task_id=9, answer="The bakery one")
        assert await clarify == "The bakery one"

    asyncio.run(main())


def test_a_plain_spoken_yes_answers_the_question_at_once(tmp_path, monkeypatch):
    from alfred.questions import spoken_decision

    heard = [
        ("Yes", "yes"),
        ("Yes, delete them!", "yes"),
        ("Nope.", "no"),
        ("Yes, and don't ask again", "always"),
        ("Yes but not that one", None),
        ("Which repository?", None),
        ("Okay", None),
        ("Yes, delete the old site and the new one too please", None),  # too long to be sure
    ]
    for said, decision in heard:
        assert spoken_decision(said) == decision, said

    async def main():
        _, questions, _, tools = services(tmp_path, None)
        params = Params()
        asking = asyncio.create_task(questions.ask(9, "approve", "May I delete it?"))
        await asyncio.sleep(0.01)
        said = "Alfred: Do you mean the site, or the repository too?"
        assert questions.answer_from_speech("Yes", said) is None  # his own question, not it
        asked = "May I permanently delete the GitHub repository velantra-site?"
        assert questions.answer_from_speech("Yes, delete them", asked) is not None
        assert await asking == "yes"
        await tools["answer_task"](params, task_id=9, answer="yes")  # the delegate, late
        assert params.result["note"].startswith("Passed on")  # not "nothing was done"
        push = asyncio.create_task(questions.ask(9, "approve", "May I push?"))  # asked at once
        await asyncio.sleep(0.01)
        await tools["answer_task"](params, task_id=9, answer="yes")  # the same late copy
        assert params.result["note"].startswith("Passed on")
        assert [q.text for q in questions.waiting()] == ["May I push?"]  # not answered by it
        monkeypatch.setattr(questions_module, "LATE_COPY", 0)  # later: a real reply to it
        await tools["answer_task"](params, task_id=9, answer="no")
        assert await push == "no"
        two = [asyncio.create_task(questions.ask(t, "approve", "May I?")) for t in (1, 2)]
        await asyncio.sleep(0.01)
        assert questions.answer_from_speech("Yes", asked) is None  # which one? the delegate
        for task in two:
            task.cancel()

    asyncio.run(main())


def test_a_waiting_question_isnt_answered_by_stopping_the_task(tmp_path):
    async def run(task_id, project, request, resuming):
        await asyncio.sleep(60)

    async def main():
        _, questions, agent, tools = services(tmp_path, run)
        params = Params()
        task_id = agent.start("delete the repos", "general")
        asking = asyncio.create_task(questions.ask(task_id, "approve", "May I delete them?"))
        await asyncio.sleep(0.01)
        await tools["stop_task"](params, task_id=task_id)
        assert params.result["stopped"] is False and "answer_task" in params.result["note"]
        await tools["stop_task"](params, task_id=task_id, confirm=True)  # they said stop
        assert params.result["stopped"] is True and "didn't finish" in params.result["note"]
        asking.cancel()
        await tools["answer_task"](params, task_id=task_id, answer="yes")
        assert "don't say it was" in params.result["note"]  # nothing was waiting any more

    asyncio.run(main())


def test_forgetting_says_what_would_go_and_waits_for_a_yes(tmp_path):
    async def main():
        _, _, _, tools = services(tmp_path, None)
        params = Params()
        await tools["remember"](params, fact="My name is Juan")
        await tools["remember"](params, fact="The project name is Harbor")
        await tools["forget"](params, about="my name")
        assert len(params.result["would_forget"]) == 2  # both say "name": read out, asked
        await tools["recall"](params, about="name")
        assert len(params.result["facts"]) == 2  # nothing gone yet
        await tools["forget"](params, about="my name", confirm=True)
        await tools["recall"](params, about="name")
        assert params.result["facts"] == []

    asyncio.run(main())


def test_memory_and_skills_tools(tmp_path):
    async def main():
        _, _, _, tools = services(tmp_path, None)
        params = Params()
        await tools["remember"](params, fact="Prefers direct pushes")
        await tools["recall"](params, about="pushes")
        assert params.result["facts"] == ["Prefers direct pushes."]
        await tools["list_skills"](params)
        names = [skill["name"] for skill in params.result["skills"]]
        assert {"writing-skills", "answering-from-documents"} <= set(names)

    asyncio.run(main())


class FakeLLM:
    def __init__(self):
        self.said = []

    def create_task(self, coroutine, name):
        coroutine.close()

    async def send_client_event(self, event):
        pass


def test_finished_work_and_questions_are_announced(tmp_path, monkeypatch):
    async def run(task_id, project, request, resuming):
        await asyncio.sleep(0.01)
        return "Tests pass."

    async def main():
        db, questions, agent, _ = services(tmp_path, run)
        announcer = Announcer(FakeLLM(), db, agent, questions, Reminders(db, ZoneInfo("UTC")))
        notes = []
        monkeypatch.setattr(announcer, "tell", notes.append)
        announcer.start()
        announcer.session_open = True
        agent.start("fix the test", "app")
        await asyncio.sleep(0.05)
        assert "Tests pass." in notes[-1] and db.untold_results() == []
        asking = asyncio.create_task(questions.ask(9, "approve", "May I push?"))
        await asyncio.sleep(0.01)
        assert "May I push?" in notes[-1]
        asking.cancel()
        announcer.stop()

    asyncio.run(main())


def test_news_from_between_conversations_opens_the_next(tmp_path):
    db, questions, _, _ = services(tmp_path, None)
    reminders = Reminders(db, ZoneInfo("UTC"))
    assert opening_messages(db, questions, reminders) == ([], [], [])
    task_id = db.add_task("app", "run the tests")
    db.finish_task(task_id, "done", "All green.")
    messages, told, said = opening_messages(db, questions, reminders)
    assert "All green." in messages[0]["content"] and told == [task_id]


def test_his_goodbye_ends_the_conversation():
    from alfred.voice import is_goodbye

    assert is_goodbye("Goodnight, sir.") and is_goodbye("I'll hand that off, sir. Goodnight, sir.")
    assert is_goodbye("Good night, sir.") and is_goodbye("Good-night, sir!")  # how he spells it
    assert not is_goodbye("Goodnight to you too, sir. What else?") and not is_goodbye("Yes, sir.")


def test_the_delegate_picks_the_stronger_model_for_hard_work_and_retries(tmp_path):
    async def run(task_id, project, request, resuming):
        if request == "build the pipeline":
            raise RuntimeError("tests failed")
        return "ok"

    async def main():
        db, _, _, tools = services(tmp_path, run)
        params = Params()
        await tools["do_task"](params, request="make a quick script", project="tools")
        assert db.last_task("tools").model == "claude-haiku-5-5"
        await tools["do_task"](params, request="build the pipeline", project="forecast", hard=True)
        assert db.last_task("forecast").model == "claude-sonnet-5-5"
        assert db.last_task("forecast").status == "failed"
        await tools["do_task"](params, request="try again", project="forecast")
        assert db.last_task("forecast").model == "claude-sonnet-5-5"  # a retry after a failure
        await tools["do_task"](params, request="one more quick script", project="tools")
        assert db.last_task("tools").model == "claude-haiku-5-5"

    asyncio.run(main())
