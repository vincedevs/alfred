"""The terminal's dock: tasks, questions waiting, and an honest cost."""

import time

from rich.console import Console

from alfred import display


def test_the_dock_shows_tasks_questions_and_costs(monkeypatch):
    monkeypatch.setattr(display, "console", Console(record=True, width=110))
    monkeypatch.setattr(display, "claude_plan", True)
    monkeypatch.setattr(display, "_tasks", {})
    monkeypatch.setattr(display, "_questions", {})
    monkeypatch.setattr(display, "_spent", {"openai": 0.25, "claude": 0.5})
    monkeypatch.setattr(display, "_voice", {"since": time.monotonic() - 60, "per_minute": 0.05})
    display.task_started(23, "harbor-bakery", "Build a site", "claude-sonnet-5-5")
    display.tool("mcp__alfred__git", {"action": "commit", "message": "Add the site\n\nmore"}, 23)
    display.task_started(24, "general", "Delete a repo")
    display.asking(1, 24, "May I permanently delete the GitHub repository a/b?", "git tool: …")
    display.console.print(display._view())
    shown = display.console.export_text()
    assert "#23" in shown and "git commit: Add the site" in shown
    assert "harbor-bakery · Sonnet" in shown  # which model took the task
    assert "waiting for your answer" in shown and "Task #24 asks" in shown
    assert "OpenAI ≈$0.30" in shown and "Claude ≈$0.50 on your plan" in shown  # the minute open
    display.closed(1)
    display.task_finished(24, "stopped")
    assert list(display._tasks) == [23] and display._questions == {}
    display.voice_closed()
    assert round(display._spent["openai"], 2) == 0.30 and display._voice["since"] == 0.0


def test_every_kind_of_step_is_said_in_a_few_words():
    assert display.describe_tool("mcp__alfred__github", {"args": ["pr", "list"]}) == (
        "🐙", "gh pr list",
    )  # fmt: skip
    gone = {"action": "delete_repo", "names": ["a/b", "a/c"]}
    assert display.describe_tool("mcp__alfred__git", gone)[1] == "git delete_repo: a/b, a/c"
    assert display.describe_tool("Write", {"file_path": "/p/index.html"})[1] == "wrote index.html"
    assert display.describe_tool("TodoWrite", {}) is None  # not worth a line


def test_developers_see_how_the_answer_went(monkeypatch):
    monkeypatch.setattr(display, "console", Console(record=True, width=200))
    monkeypatch.setattr(display, "on", True)
    monkeypatch.setattr(display, "_dev", dict(display._dev, warnings=0, errors=0))
    monkeypatch.setattr(display, "_tasks", {})
    display.build("main@c964c95 · re-rank off", "logs/alfred-1.log")
    display.session_opened(1.3)
    display.said("You", "What's on my calendar?")
    display.delegated()
    display.speaking()
    display.tokens(live=1200)
    display.said("Alfred", "Nothing today, sir.")
    display._flush()
    display.task_started(3, "general", "x")
    display.task_ran(3, 12, 45_000, 0.021)
    display.task_finished(3, "done")
    display.console.print(display._view())
    shown = display.console.export_text()
    assert "first word 0.0 s · done 0.0 s · by the delegate" in shown
    assert "opened 1.3 s after waking" in shown and "GPT-Live 1.2k" in shown
    assert "main@c964c95 · re-rank off" in shown and "logs/alfred-1.log" in shown
    assert "task #3 done after 0:00 · 12 turns · 45.0k tokens · $0.021" in shown
