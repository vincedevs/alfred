"""The terminal, for watching Alfred work (a demo, a presentation).

The conversation scrolls as a chat, each answer with its steps and checked quotes. Below
it, a live dock: Alfred's reply as it grows, the tasks running (how long, and what each
is doing now), a question waiting for your answer, and the status bar (what he's doing,
the library, and what this run has cost). The full log still goes to logs/.
`uv run alfred --plain` shows the plain log instead.

Two lines below the bar are for developers: how the last answer went (time to his first
word and to the end, and who answered: GPT-Live alone, the delegate or Claude), how long
the session took to open, tokens, the machine (CPU and memory, Claude's processes
included, and the event loop's worst delay), and Alfred's own state. A thread samples
the machine every two seconds, so none of it is measured on the conversation's time.

The cost is an estimate since Alfred started: OpenAI (the voice by the minute it's
open, embeddings by the token; not the delegate) and Claude (tasks and the library's
reading, which your Claude plan covers if Alfred signs in with it).
"""

import asyncio
import os
import threading
import time
from pathlib import Path

from rich.align import Align
from rich.console import Console, Group
from rich.live import Live
from rich.padding import Padding
from rich.panel import Panel
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text

console = Console(highlight=False)
on = False  # main() turns it on unless --plain
claude_plan = False  # Claude through your plan (CLAUDE_CODE_OAUTH_TOKEN): not billed
_live: Live | None = None
_state = {"mode": "Starting", "files": "no files", "problems": ""}
_spent = {"openai": 0.0, "claude": 0.0}
_voice = {"since": 0.0, "per_minute": 0.0}  # the open conversation, billed by the minute
_tasks: dict[int, dict] = {}  # running: project, started, now (what it's doing)
_questions: dict[int, dict] = {}  # waiting for your answer, by id: task, text, detail
_asked = {"at": 0.0, "route": "", "first": 0.0, "via": ""}
_dev = {
    "answer": "", "opened": "", "live_tokens": 0, "claude_tokens": 0, "delegations": 0,
    "cpu": 0.0, "ram": 0.0, "loop": 0.0, "build": "", "log": "", "warnings": 0, "errors": 0,
}  # fmt: skip
LOOP_EVERY = 1.0  # seconds between checks of the event loop's delay
MACHINE_EVERY = 2.0  # seconds between samples of CPU and memory
_reply = {"text": "", "note": ""}  # Alfred's reply so far: live until something else prints
COLOURS = {"Listening": "green", "Hearing you": "green", "Thinking": "yellow",
           "Speaking": "cyan", "Starting": "dim"}  # fmt: skip
BUSY = {"Thinking", "Starting"}  # a spinner instead of a dot
_spinner = Spinner("dots", style="yellow")


def start() -> None:
    global _live
    if on:
        _live = Live(console=console, refresh_per_second=4, get_renderable=_view)
        _live.start()  # it redraws on its own thread: the conversation never waits for it
        watch_machine()


def watch_machine() -> None:
    """CPU and memory of Alfred and his Claude processes, on a thread of its own."""

    def sample() -> None:
        import psutil

        me = psutil.Process(os.getpid())
        me.cpu_percent(None)
        while True:
            time.sleep(MACHINE_EVERY)
            try:
                family = [me, *me.children(recursive=True)]
                _dev["cpu"] = sum(p.cpu_percent(None) for p in family) / (os.cpu_count() or 1)
                _dev["ram"] = sum(p.memory_info().rss for p in family) / 2**20
            except psutil.Error:
                continue  # a process ended while it was read

    threading.Thread(target=sample, name="machine", daemon=True).start()


async def watch_loop() -> None:
    """The event loop's worst delay lately: how late a one-second sleep wakes up."""
    worst: list[float] = []
    while True:
        started = time.monotonic()
        await asyncio.sleep(LOOP_EVERY)
        worst = [*worst[-9:], (time.monotonic() - started - LOOP_EVERY) * 1000]
        _dev["loop"] = max(worst)


def build(text: str, log: str) -> None:
    """At start: Alfred's branch and commit, settings worth knowing, and the log file."""
    _dev.update(build=text, log=log)


def logged(message) -> None:
    """A loguru sink: counts warnings and errors."""
    _dev["errors" if message.record["level"].no >= 40 else "warnings"] += 1


def session_opened(seconds: float) -> None:
    _dev["opened"] = f"opened {seconds:.1f} s after waking"


def delegated() -> None:
    _dev["delegations"] += 1
    _asked["via"] = _asked["via"] or "the delegate"


def speaking() -> None:
    """His voice started: the time to his first word."""
    status(mode="Speaking")
    if _asked["at"] and not _asked["first"]:
        _asked["first"] = time.monotonic()


def tokens(live: int = 0, claude: int = 0) -> None:
    _dev["live_tokens"] += live
    _dev["claude_tokens"] += claude


def claude_used(result) -> int:
    """A Claude ResultMessage's cost and tokens, added to this run's; returns the tokens."""
    usage = result.usage or {}
    used = int(usage.get("input_tokens") or 0) + int(usage.get("output_tokens") or 0)
    spend(claude=result.total_cost_usd or 0)
    tokens(claude=used)
    return used


def stop() -> None:
    _flush()
    if _live:
        _live.stop()


def status(**changes) -> None:
    """mode ("Listening"), files ("9 files ready"), problems ("Spotify")."""
    _state.update(changes)


def spend(openai: float = 0.0, claude: float = 0.0) -> None:
    """Dollars to add to this run's estimate."""
    _spent["openai"] += openai
    _spent["claude"] += claude


def voice_open(per_minute: float) -> None:
    _voice.update(since=time.monotonic(), per_minute=per_minute)


def voice_closed() -> None:
    if _voice["since"]:
        spend(openai=(time.monotonic() - _voice["since"]) / 60 * _voice["per_minute"])
        _voice["since"] = 0.0


def costs() -> tuple[float, float]:
    """(OpenAI, Claude) dollars so far, the open conversation included."""
    live = (
        (time.monotonic() - _voice["since"]) / 60 * _voice["per_minute"] if _voice["since"] else 0
    )
    return _spent["openai"] + live, _spent["claude"]


def task_started(task_id: int, project: str, request: str, model: str = "") -> None:
    _tasks[task_id] = {"project": project, "started": time.monotonic(), "now": request[:70],
                       "model": model_name(model)}  # fmt: skip


def model_name(model: str) -> str:
    """ "claude-sonnet-5-5" -> "Sonnet"; anything else as it is."""
    parts = model.split("-")
    return parts[1].title() if len(parts) > 1 and parts[0] == "claude" else model


def task_ran(task_id: int, turns: int, used: int, cost: float) -> None:
    """How a task went, for its last line: Claude's turns, tokens and cost."""
    if task_id in _tasks:
        _tasks[task_id]["ran"] = f" · {turns} turns · {_count(used)} tokens · ${cost:.3f}"


def task_finished(task_id: int, how: str) -> None:
    task = _tasks.pop(task_id, None)
    if task and on:
        took = _clock(time.monotonic() - task["started"])
        icon, style = {"done": ("✓", "green"), "failed": ("✗", "red")}.get(how, ("■", "yellow"))
        _print(Text(f"  {icon} task #{task_id} {how} after {took}{task.get('ran', '')}", style))


def asking(question_id: int, task_id: int, text: str, detail: str = "") -> None:
    """A task's question, shown until it's answered or dropped (closed)."""
    _questions[question_id] = {"task": task_id, "text": text, "detail": detail}


def closed(question_id: int) -> None:
    _questions.pop(question_id, None)


def answered(text: str, answer: str | None) -> None:
    """The answer (None: nobody answered in time), above the dock."""
    if not on:
        return
    if answer is None:
        _print(Text(f"  … no answer: {text}", "yellow"))
    elif text.startswith("May I"):
        yes = answer.strip().lower().rstrip(".!") in ("yes", "y", "yeah", "yep", "always")
        _print(
            Text(f"  {'✓ approved' if yes else '✗ declined'}: {text}", "green" if yes else "red")
        )
    else:
        _print(Text(f"  ↳ you answered: {answer}", "dim"))


def _view() -> Group:
    """The dock, redrawn by Live's thread: it copies what it reads."""
    tasks, questions = dict(_tasks), list(_questions.values())
    parts = [_bubble("Alfred", **_reply)] if _reply["text"] else []
    if tasks:
        parts.append(_tasks_panel(tasks, {q["task"] for q in questions}))
    parts += [_question_panel(q) for q in questions]
    return Group(*parts, _bar(), *_dev_lines())


def _tasks_panel(tasks: dict[int, dict], asking: set[int]) -> Panel:
    grid = Table.grid(padding=(0, 2))
    grid.add_column(width=2)
    grid.add_column(style="bold")
    grid.add_column(style="cyan")
    grid.add_column(style="dim", justify="right")
    grid.add_column(overflow="ellipsis", no_wrap=True)
    for task_id, task in tasks.items():
        waiting = task_id in asking
        grid.add_row(
            Text("?", "bold yellow") if waiting else _spinner,
            f"#{task_id}",
            f"{task['project']} · {task['model']}" if task.get("model") else task["project"],
            _clock(time.monotonic() - task["started"]),
            Text("waiting for your answer", "yellow") if waiting else task["now"],
        )
    return Panel(grid, title="[bold]Tasks[/]", title_align="left", border_style="blue")


def _question_panel(question: dict) -> Panel:
    body = Text(question["text"], "bold")
    if question["detail"]:
        body.append(f"\n{question['detail'][:300]}", "dim")
    title = f"[bold]Task #{question['task']} asks[/]"
    return Panel(body, title=title, title_align="left", border_style="yellow", expand=False)


def _bar() -> Text:
    mode = _state["mode"]
    openai, claude = costs()
    plan = " on your plan" if claude_plan else ""
    bar = Text.assemble(
        _spinner.render(time.monotonic()) if mode in BUSY else Text("● ", COLOURS.get(mode, "dim")),
        (f" {mode:<16}", "bold"),
        (
            f"library: {_state['files']}   OpenAI ≈${openai:.2f}   Claude ≈${claude:.2f}{plan}",
            "dim",
        ),
    )
    if _state["problems"]:
        bar.append(f"   ⚠ not working: {_state['problems']}", "bold red")
    return bar


def _dev_lines() -> list[Text]:
    d = _dev
    answer = f"last answer: {d['answer']}" if d["answer"] else "no answer yet"
    used = f"tokens: GPT-Live {_count(d['live_tokens'])} · Claude {_count(d['claude_tokens'])}"
    handed = _plural(d["delegations"], "delegation")
    first = "   ".join(filter(None, [answer, d["opened"], used, handed]))
    machine = f"CPU {d['cpu']:.0f}% · RAM {d['ram']:.0f} MB · loop delay ≤{d['loop']:.1f} ms"
    said = f"{_plural(d['warnings'], 'warning')} · {_plural(d['errors'], 'error')}"
    second = "   ".join(filter(None, [machine, d["build"], said, d["log"]]))
    return [Text(f"  {line}", "dim", no_wrap=True, overflow="ellipsis") for line in (first, second)]


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'s' * (n != 1)}"


def _count(n: int) -> str:
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def _clock(seconds: float) -> str:
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


def _bubble(who: str, text: str, note: str = "") -> Panel | Align:
    """A chat bubble: yours on the right, Alfred's on the left, with the time."""
    you = who == "You"
    title = f"[bold]{who}[/] [dim]{time.strftime('%H:%M')}[/]"
    width = min(max(len(text), len(note), len(who) + 6) + 6, int(console.width * 0.7))
    side = "right" if you else "left"
    bubble = Panel(
        text, title=title, title_align=side, subtitle=note or None,
        subtitle_align=side, border_style="magenta" if you else "cyan", width=width,
    )  # fmt: skip
    return Align.right(bubble) if you else bubble


def _flush() -> None:
    if _reply["text"]:
        console.print(_bubble("Alfred", **_reply))
        _reply.update(text="", note="")


def _print(thing) -> None:
    """Print above the dock (Alfred's reply first, if it's still growing)."""
    _flush()
    console.print(thing)


def card(version: str, address: str | None, about: list[str] = ()) -> None:
    """At start: the version, where to drop files, and what he runs on."""
    if not on:
        return
    text = f"[bold]▶◀  Alfred {version}[/]"
    if address:
        text += f"\nDrop files at [link={address}]{address}[/link]"
    text += "".join(f"\n[dim]{line}[/]" for line in about)
    _print(Panel(text, border_style="yellow", expand=False))


def said(who: str, text: str) -> None:
    if not on or not text.strip():
        return
    if who == "You":
        _asked.update(at=time.monotonic(), route="", first=0.0, via="")
        _print(_bubble("You", text))
        status(mode="Thinking")
        return
    if not _reply["text"] and _asked["at"]:  # how long since the question, and how
        now = time.monotonic()
        first = f"first word {(_asked['first'] or now) - _asked['at']:.1f} s"
        via = "Claude" if "Claude" in _asked["route"] else _asked["via"] or "GPT-Live alone"
        _reply["note"] = " · ".join(filter(None, [f"{now - _asked['at']:.1f} s", _asked["route"]]))
        _dev["answer"] = f"{first} · done {now - _asked['at']:.1f} s · by {via}"
    _reply["text"] = f"{_reply['text']} {text.strip()}".strip()
    status(mode="Listening")
    if not _live:
        _flush()


def step(icon: str, text: str, route: str = "") -> None:
    """One thing Alfred did for the question: "🔎 searched your files · 0.3 s"."""
    if route:
        _asked["route"] = route
    if on:
        _print(Text(f"  {icon} {text}", "dim"))


def quotes(citations: list[dict]) -> None:
    """The checked quotes behind an answer, with where each is."""
    if not on or not citations:
        return
    web = any(c.get("url") for c in citations)
    files = any(not c.get("url") for c in citations)
    route = ("from your files" + (" and the web" if web else "")) if files else "from the web"
    by = f", {_asked['route']}" if _asked["route"].startswith("by Claude") else ""
    n = len(citations)
    step("✅", f"{n} quote{'s' * (n > 1)} checked", route + by)
    body = Group(*(
        Text.assemble((f"“{c.get('quote', '')}”\n", "italic"),
                      (c.get("url") or f"{c.get('document')}, {c.get('location')}", "dim"))
        for c in citations
    ))  # fmt: skip
    _print(Padding(Panel(body, border_style="green", expand=False), (0, 0, 0, 2)))


def tool(name: str, args: dict, task_id: int = 0) -> None:
    """A step a task (Claude) took, in a few words: printed, and shown as what it's doing."""
    said = describe_tool(name, args)
    if not said:
        return
    icon, text = said
    if task_id in _tasks:
        _tasks[task_id]["now"] = text
    step(icon, f"#{task_id} {text}" if task_id else text)


def describe_tool(name: str, args: dict) -> tuple[str, str] | None:
    name = name.removeprefix("mcp__alfred__")
    where = args.get("url") or args.get("query") or ""
    file = Path(args.get("file_path") or "").name
    if name == "git":
        what = args.get("message", "").split("\n")[0] or args.get("branch") or args.get("url")
        what = what or ", ".join(args.get("names") or []) or args.get("name") or ""
        return "🌿", f"git {args.get('action', '')}{': ' + what if what else ''}"[:90]
    if name == "github":
        line = args.get("args") or []
        return "🐙", ("gh " + (line if isinstance(line, str) else " ".join(line)))[:90]
    words = {
        "search_documents": ("🔎", f"searched your files: {args.get('query', '')}"),
        "find_in_documents": ("🔎", f"looked for “{args.get('pattern', '')}” in your files"),
        "list_documents": ("🗂", "listed your files"),
        "read_document": ("📄", f"{args.get('document', '')} · {args.get('location', '')}"),
        "cite_answer": ("✅", "checked the answer's quotes"),
        "ask_user": ("❓", "asked you a question"),
        "save_lesson": ("📝", "saved a lesson"),
        "serve_app": ("▶", "started the app"),
        "read_web_page": ("🌐", f"read {where}"), "WebFetch": ("🌐", f"read {where}"),
        "WebSearch": ("🌐", f"searched the web: {where}"),
        "Bash": ("⚙", f"ran: {args.get('description') or 'a command'}"),
        "Write": ("✏", f"wrote {file}"), "Edit": ("✏", f"edited {file}"),
        "Read": ("📄", f"read {file}"),
        "Skill": ("📘", f"used the {args.get('skill', '')} skill"),
        "Agent": ("🧭", f"started a {args.get('subagent_type', 'helper')}"),
    }  # fmt: skip
    return words.get(name)
