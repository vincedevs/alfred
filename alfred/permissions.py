"""What the agent may do: three rules, decided in plain code before every tool call, so
nothing the agent reads (a web page, a README) can change them.

    free    work inside the current project, the web, reading skills and the library,
            local git, reading GitHub, any other sandboxed command
    ask     anything public or hard to undo: pushing, creating a GitHub repository,
            publishing a site or package, deleting files, installing system software,
            sending data out, saving a skill
    never   secrets outside the project (keys, SSH, Alfred's own settings), sudo,
            leaving the sandbox, writing a repository's .git folder by hand

"Ask" pauses the task until you answer out loud; anything but a clear yes is a no. The
question is in plain words: what kind of action it is (decided here, not by the agent),
and what for (the agent's own description); the exact command is shown on screen.
"Always" is a yes for that kind of action (pushing, say) in that project until midnight,
or until Alfred restarts. Kinds listed in ALFRED_TRUST (config.TRUSTABLE) aren't asked
at all; discarding changes, deleting on GitHub and running a script from the web always
are, and nothing force-pushes. Every decision goes to the audit log. Shell commands also
run in the operating system's sandbox (agent.py), which keeps their writes inside the
project; git and gh that reach GitHub run in the git and github tools (repo.py).
"""

import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from loguru import logger

from alfred import display
from alfred.audit import AuditLog
from alfred.config import PROJECT_ROOT, TRUSTABLE
from alfred.questions import Questions, is_always, is_yes
from alfred.repo import gh_args, repo_names

FREE_TOOLS = {"WebSearch", "WebFetch", "Skill", "TodoWrite", "TaskStop", "Agent"} | {
    f"mcp__alfred__{name}"
    for name in (
        "ask_user", "save_lesson",
        "list_documents", "search_documents", "find_in_documents", "read_document",
        "cite_answer", "read_web_page",
    )
}  # fmt: skip
FILE_TOOLS = {"Read", "Write", "Edit", "Glob", "Grep", "NotebookEdit"}
WRITE_TOOLS = {"Write", "Edit", "NotebookEdit"}
NEVER = re.compile(
    r"\bsudo\b|\.ssh\b|\.aws\b|\.gnupg\b|\bkeychain\b|security\s+find-|\balfred\.db\b"
    r"|-login\.json\b|\bweb-code\b"  # Alfred's Google and Spotify sign-ins, the page's code
    + rf"|{re.escape(str(PROJECT_ROOT))}",
    re.IGNORECASE,
)
APPROVALS_KEPT = 10_000  # allowed tool calls remembered for the SDK's second check
GIT_TOOL = "mcp__alfred__git"
# The sandbox can't write .git: these go through the git tool (and its questions) instead.
GIT_WRITES = re.compile(
    r"\bgit\s+(?:-[Cc]\s+\S+\s+)*"
    r"(init|clone|add|commit|push|pull|fetch|switch|checkout|merge|remote|config)\b"
)
RM_GIT = re.compile(r"\brm\b[^|;&]*\.git\b(?!ignore|attributes|hub|modules)")
GIT_ASKS = {
    "push": "push",
    "create_repo": "github",
    "publish_pages": "pages",
    "delete_repo": "github-delete",
    "remove_git": "delete",
}
GITHUB_TOOL = "mcp__alfred__github"
SHELL_GH = re.compile(r"\bgh\s+[a-z]")  # gh can't reach GitHub from the sandbox on a Mac
# The github tool runs gh outside the sandbox, so only these groups: never auth, secret,
# ssh-key, gpg-key, config, extension, alias or codespace (logins, keys, other programs).
GH_GROUPS = {"repo", "pr", "issue", "release", "run", "workflow", "gist", "label", "search",
             "api", "status"}  # fmt: skip
GH_READS = {"view", "list", "status", "diff", "checks", "download", "clone", "watch"}
GH_NOUNS = {"pr": "pull request", "repo": "repository", "run": "workflow run"}
GH_API_VALUES = {  # gh api's options followed by a value
    "-X", "--method", "-H", "--header", "-f", "-F", "--field", "--raw-field", "--input",
    "-q", "--jq", "-t", "--template", "--cache", "-p", "--preview",
}  # fmt: skip
ASK = [  # (kind, pattern): the first match names the kind, for "always" answers
    ("undo", r"\bgit\s+reset\s+--hard\b|\bgit\s+clean\b|\bgit\s+branch\s+-D\b"),
    ("delete", r"\brm\s+(-\w*[rf]\w*\s+)+|\bshred\b"),
    (
        "install",
        r"\b(apt|apt-get|brew|snap|port)\s+(install|upgrade|remove|purge)\b"
        r"|\bnpm\s+(i|install)\s+(-g|--global)\b",
    ),
    ("publish", r"\b(npm|pnpm|yarn|uv|twine)\s+publish\b"),
    (  # -d and -F, not -D (save the headers) or -f (fail quietly)
        "send",
        r"\bcurl\b.*(-X\s*(POST|PUT|PATCH|DELETE)|--data|--form|--upload-file|(?-i:\s-[A-Za-z]*[dFT]\s))",
    ),
    ("run-download", r"\b(curl|wget)\b[^|]*\|\s*(ba|z)?sh\b"),
]
ASK = [(kind, re.compile(pattern, re.IGNORECASE)) for kind, pattern in ASK]
SAID = {  # each kind, as Alfred asks about it
    "push": "push to GitHub",
    "pages": "publish the site with GitHub Pages",
    "github-delete": "delete something on GitHub",  # these three are never trusted
    "github-api": "change something on GitHub through its API",
    "github-access": "change who can see a GitHub repository",
    "undo": "throw away changes in git",
    "github": "change something on GitHub",
    "delete": "delete files",
    "install": "install system software",
    "publish": "publish a package",
    "send": "send data to a website",
    "run-download": "run a script straight from the web",
}


@dataclass(frozen=True)
class Decision:
    action: str  # allow | ask | deny
    reason: str  # deny: why; ask: the action, in words Alfred reads out
    kind: str = ""  # ask: what an "always" answer covers (push, delete, skill...)
    detail: str = ""  # ask: the exact command, shown on screen


def decide(
    tool: str, tool_input: dict, project: Path, skills: Path, library: Path | None = None
) -> Decision:
    if tool in FREE_TOOLS:
        return Decision("allow", "free")
    if tool in FILE_TOOLS:
        return _decide_file(tool, tool_input, project, skills, library)
    if tool == "Bash":
        return _decide_command(tool_input)
    if tool == GIT_TOOL:
        return _decide_git(tool_input, project)
    if tool == GITHUB_TOOL:
        return _decide_github(tool_input, project)
    if tool == "mcp__alfred__serve_app":  # runs outside the sandbox
        return Decision(
            "ask", "start the app so you can try it", "app", tool_input.get("command", "")
        )
    return Decision("ask", f"use {tool} with {str(tool_input)[:150]}", f"tool {tool}")


def _decide_file(
    tool: str, tool_input: dict, project: Path, skills: Path, library: Path | None
) -> Decision:
    pattern = tool_input.get("pattern" if tool == "Glob" else "glob") or ""
    if pattern.startswith(("/", "~")) or ".." in pattern:
        return Decision("deny", "file searches stay inside the project")
    raw = tool_input.get("file_path") or tool_input.get("path") or tool_input.get("notebook_path")
    path = (project / Path(raw).expanduser()).resolve() if raw else project.resolve()
    if path.is_relative_to(project.resolve()):
        if tool in WRITE_TOOLS and ".git" in path.relative_to(project.resolve()).parts:
            return Decision("deny", "a repository's .git folder changes only through the git tool")
        return Decision("allow", "inside the project")
    if path.is_relative_to(skills.resolve()):
        if tool not in WRITE_TOOLS:
            return Decision("allow", "reading a skill")
        name = path.relative_to(skills.resolve()).parts[1:2] or ("skills",)
        return Decision("ask", f"save what I learned as the {name[0]} skill", "skill")
    if library and path.is_relative_to(library.resolve()) and tool not in WRITE_TOOLS:
        return Decision("allow", "reading the user's library")
    alfreds_own = path.is_relative_to(skills.resolve().parent) or path.is_relative_to(PROJECT_ROOT)
    if alfreds_own or path.name.startswith(".env") or NEVER.search(str(path)):
        return Decision("deny", "secrets and Alfred's own files are off limits")
    if tool in WRITE_TOOLS:
        return Decision("deny", f"{path} is outside the project")
    return Decision("allow", "reading outside the project")


def _decide_command(tool_input: dict) -> Decision:
    command = tool_input.get("command", "")
    if tool_input.get("dangerouslyDisableSandbox"):
        return Decision("deny", "commands run in the sandbox")
    if NEVER.search(command):
        return Decision("deny", "that touches secrets or needs admin rights")
    if RM_GIT.search(command):
        return Decision("deny", "the shell can't remove .git: use the git tool (remove_git)")
    if GIT_WRITES.search(command):
        return Decision("deny", "the shell can't write .git: use the git tool for that")
    if SHELL_GH.search(command):
        return Decision("deny", "your shell has no gh: use the github tool")
    for kind, pattern in ASK:
        if pattern.search(command):
            why = (tool_input.get("description") or "").strip().rstrip(".")[:120]
            said = SAID[kind] + (f", to {why[:1].lower()}{why[1:]}" if why else "")
            return Decision("ask", said, kind, command)
    return Decision("allow", "a sandboxed command")


def _decide_git(tool_input: dict, project: Path) -> Decision:
    kind = GIT_ASKS.get(tool_input.get("action", ""))
    if not kind:
        return Decision("allow", "local git")
    said = SAID[kind]
    if kind == "github":
        said = f"create the GitHub repository {tool_input.get('name') or 'for this project'}"
        said += " (private)" if tool_input.get("private") else ""
    if tool_input.get("action") == "remove_git":
        said = "delete this project's git history here (GitHub isn't touched)"
        if tool_input.get("lose_work"):
            said = "delete this project's git history here, with the work that isn't on GitHub"
    if kind == "github-delete":
        repos = repo_names(tool_input)
        which = "repositories" if len(repos) > 1 else "repository"
        said = f"permanently delete the GitHub {which} {' and '.join(repos) or '(none named)'}"
        if only := [r for r in repos if not has_local_copy(project.parent, r)]:
            said += f" (no copy of {' or '.join(only)} here: it's the only one)"
    shown = [f"{key}={json.dumps(value, ensure_ascii=False)}" for key, value in tool_input.items()]
    return Decision("ask", said, kind, "git tool: " + " ".join(shown))


def _decide_github(tool_input: dict, project: Path) -> Decision:
    args = gh_args(tool_input)
    group = args[0] if args else ""
    if group not in GH_GROUPS:
        return Decision("deny", f"gh {group} isn't allowed (it reaches logins, keys or programs)")
    words = [a for a in args[1:] if not a.startswith("-")]
    verb = words[0] if words and group not in ("api", "search", "status") else ""
    target = words[1] if len(words) > 1 else ""
    if any(a in ("--hostname", "--web", "-w") or a.startswith("--hostname=") for a in args):
        return Decision("deny", "GitHub only, and there's no browser here")
    endpoint = _api_endpoint(args) if group == "api" else ""
    for arg in args[1:]:
        if arg == endpoint:  # an api endpoint may start with /
            continue
        for value in {arg, arg.split("=", 1)[-1]}:
            value = value.removeprefix("@")
            if not value:
                continue
            path = (project / Path(value).expanduser()).resolve()  # a link is followed
            named = value.startswith(("/", "~")) or ".." in Path(value).parts or path.exists()
            if named and not path.is_relative_to(project.resolve()):
                return Decision("deny", "files given to gh must be in the project")
    detail = "gh " + " ".join(args)
    if group == "api":
        method = _api_method(args)
        if method == "GET":
            return Decision("allow", "reading GitHub")
        if method == "DELETE":
            return Decision("ask", f"delete on GitHub: {endpoint}", "github-delete", detail)
        return Decision("ask", f"{SAID['github-api']} ({method} {endpoint})", "github-api", detail)
    if group in ("search", "status") or verb in GH_READS:
        return Decision("allow", "reading GitHub")
    noun = f"GitHub {GH_NOUNS.get(group, group)}" + (f" {target}" if target else "")
    if verb in ("delete", "delete-asset"):
        return Decision("ask", f"permanently delete the {noun}", "github-delete", detail)
    if verb == "archive":
        return Decision("ask", f"archive the {noun}", "github-delete", detail)
    if group == "repo" and verb == "deploy-key" and target != "list":
        return Decision("ask", "give a key access to a GitHub repository", "github-access", detail)
    if group == "repo" and verb == "sync" and any(a in ("--force", "-f") for a in args):
        said = "overwrite a branch on GitHub (gh repo sync --force)"
        return Decision("ask", said, "github-delete", detail)
    if group == "repo" and verb == "rename":
        said = f"rename the GitHub repository{' ' + words[2] if len(words) > 2 else ''}"
        return Decision("ask", said + " (its links and site stop working)", "github-delete", detail)
    if group == "repo" and any(a.startswith("--visibility") for a in args):
        return Decision("ask", f"change who can see the {noun}", "github-access", detail)
    return Decision("ask", f"{verb or 'change'} the {noun}", "github", detail)


def has_local_copy(projects: Path, repo: str) -> bool:
    """Is there a clone of this GitHub repository among the projects here?"""
    wanted = repo.lower().removesuffix(".git").strip("/")
    for config in projects.glob("*/.git/config"):
        for url in re.findall(r"url\s*=\s*(\S+)", config.read_text(errors="replace")):
            path = url.lower().removesuffix(".git").rstrip("/").split("github.com", 1)[-1]
            if path.endswith("/" + wanted) or path.lstrip(":/") == wanted:
                return True
    return False


def _api_endpoint(args: list[str]) -> str:
    """gh api's endpoint: its first argument that isn't an option or an option's value."""
    for arg, before in zip(args[1:], args, strict=False):
        if not arg.startswith("-") and before not in GH_API_VALUES:
            return arg
    return ""


def _api_method(args: list[str]) -> str:
    """gh api's HTTP method: -X or --method, else POST when it sends fields, else GET.
    Anything unclear isn't a GET, so it's asked."""
    for arg, after in zip(args, [*args[1:], ""], strict=True):
        if arg in ("-X", "--method"):
            return after.upper()
        if arg.startswith(("-X", "--method=")):
            return arg.removeprefix("--method=").removeprefix("-X").upper()
        if "method-override" in arg.lower():
            return "OVERRIDE"
    fields = ("-f", "-F", "--field", "--raw-field", "--input")
    return "POST" if any(a.startswith(fields) for a in args) else "GET"


class Guard:
    """Checks every tool call the agent makes (the SDK's PreToolUse hook)."""

    def __init__(
        self,
        questions: Questions,
        audit: AuditLog,
        skills: Path,
        tz: ZoneInfo,
        library: Path | None = None,
        trusted: frozenset[str] = frozenset(),
    ):
        self._trusted = trusted & set(TRUSTABLE)  # never more than may be trusted
        self._questions, self._audit = questions, audit
        self._skills, self._tz, self._library = skills, tz, library
        self._declined: set[tuple[int, str]] = set()  # (task, action) you said no to
        self._said_yes: set[tuple[int, str, str]] = set()  # (task, action, exact command)
        self._always: dict[tuple[str, str], date] = {}  # (project, kind) -> the day allowed
        self._approved: dict[str, None] = {}  # tool calls allowed here, for backstop()

    def hook_for(self, task_id: int, project: Path):
        async def pre_tool_use(hook_input: dict, tool_use_id, _context) -> dict:
            allowed, reason = await self.check(
                task_id, project, hook_input["tool_name"], hook_input.get("tool_input") or {}
            )
            call = tool_use_id or hook_input.get("tool_use_id", "")
            if allowed and call:
                self._approved[call] = None
                while len(self._approved) > APPROVALS_KEPT:  # most never reach the backstop
                    self._approved.pop(next(iter(self._approved)))  # the oldest first
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "allow" if allowed else "deny",
                    "permissionDecisionReason": reason,
                }
            }

        return pre_tool_use

    async def backstop(self, tool: str, _input: dict, context) -> object:
        """The SDK's can_use_tool, which Claude Code consults after the hook for some calls
        anyway (a file outside the project, a .git folder): exactly the calls the hook
        allowed go through, once; anything else is refused."""
        from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

        call = getattr(context, "tool_use_id", None) or ""
        if call and call in self._approved:
            del self._approved[call]
            return PermissionResultAllow()
        logger.warning(f"Refused {tool}: it skipped the permission check")
        return PermissionResultDeny(message="Not allowed.")

    async def check(
        self, task_id: int, project: Path, tool: str, tool_input: dict
    ) -> tuple[bool, str]:
        """Returns (may it run, what the agent is told)."""
        decision = decide(tool, tool_input, project, self._skills, self._library)
        allowed, outcome = decision.action == "allow", decision.action
        if decision.action == "ask":
            allowed, outcome = await self._ask(task_id, (str(project), decision.kind), decision)
        self._audit.record(task_id, tool, tool_input, outcome, decision.reason)
        if allowed:
            return True, decision.reason
        logger.info(f"Task {task_id}: {tool} refused ({outcome}): {decision.reason}")
        if outcome == "deny":
            return False, f"Not allowed: {decision.reason}."
        if outcome == "no answer":
            return False, "The user did not answer in time, so this was not done. Don't retry."
        return False, "The user said no. Don't try this again; finish and say it wasn't done."

    async def _ask(
        self, task_id: int, standing: tuple[str, str], decision: Decision
    ) -> tuple[bool, str]:
        if decision.kind in self._trusted:
            display.step("✓", f"{decision.reason} (trusted, not asked)")
            return True, "trusted (ALFRED_TRUST)"
        today = datetime.now(self._tz).date()
        if self._always.get(standing) == today:
            return True, "approved (standing)"
        if (task_id, decision.reason) in self._declined:
            return False, "declined before"
        asked = (task_id, decision.reason, decision.detail)
        if asked in self._said_yes:  # the same command again (a retry): not asked twice
            return True, "approved (this task, this command)"
        answer = await self._questions.ask(
            task_id, "approve", f"May I {decision.reason}?", detail=decision.detail
        )
        if is_always(answer) and decision.kind in TRUSTABLE:
            self._always[standing] = today
            return True, "approved for today"
        if is_yes(answer) or is_always(answer):  # never-trusted kinds: yes, this once
            self._said_yes.add(asked)
            return True, "approved"
        self._declined.add((task_id, decision.reason))
        return False, "no answer" if answer is None else "declined"
