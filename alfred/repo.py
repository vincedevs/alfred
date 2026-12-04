"""The git tool: what changes a repository or GitHub, run outside the sandbox.

The OS sandbox (agent.py) won't let shell commands write a repository's .git folder, so
the agent can't start, clone or commit from its shell. These run here instead, in plain
code with fixed arguments:

    start           a new repository in the project
    clone           a GitHub repository into the project
    commit          everything that changed, with a message
    switch          to a branch (create: a new one)
    merge           a branch into the current one
    pull            the newest from GitHub (fast-forward only)
    push            the current branch to GitHub                  asks: push
    create_repo     a GitHub repository for the project          asks: github
    publish_pages   the site on GitHub Pages, until it's live     asks: pages
    delete_repo     one of your GitHub repositories, for good     asks, always
    remove_git      the project's own git history (.git), here    asks: delete

What the agent passes never becomes a git option or setting: branch names are checked,
addresses must be GitHub's over https, and every run switches off what could start
another program (hooks, fsmonitor, pagers, editors, other transports, your git config).
permissions.py asks before the last three unless they're in ALFRED_TRUST. Commits carry
the GitHub account's name and private email, read with the token.

The github tool runs any other gh command here too (pull requests, issues, releases,
runs, gists, the API): gh can't reach GitHub from the sandbox on a Mac at all (it can't
check certificates there). permissions.py decides which commands may run and asks
before changes; files it names must be in the project.
"""

import asyncio
import fnmatch
import json
import os
import re
import shlex
import shutil
import time
from pathlib import Path

from loguru import logger

ACTIONS = (
    "start", "clone", "commit", "switch", "merge", "pull", "push", "create_repo", "publish_pages",
    "delete_repo", "remove_git",
)  # fmt: skip
GITHUB_URL = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")
SECONDS = 300  # the most one git or gh command gets (a big clone)
PAGES_WAIT = 180  # how long publish_pages waits for the site to go live
PAGES_EVERY = 5.0
SAID_AT_MOST = 3000  # characters of git's output passed back
PASSED_ON = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "USER")  # the rest of Alfred's stays


IGNORED = [  # never committed in any project: Alfred's caches, and the usual secret files
    ".cache/", ".alfred/", ".env", ".env.*", "!.env.example", "*.pem", "*.key", "*.p12",
    "*.pfx", "*.keystore", "id_rsa*", "id_ed25519*", "id_ecdsa*", "credentials*.json",
    "service-account*.json", ".npmrc", ".pypirc", ".netrc", "*-login.json", "web-code",
]  # fmt: skip
SECRET_FILES = [p for p in IGNORED if not p.startswith("!") and not p.endswith("/")]
SHAREABLE = [p[1:] for p in IGNORED if p.startswith("!")]  # .env.example: meant to be seen
SECRETS = re.compile(  # a token or key in a file's text
    r"gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9_-]{20,}"
    r"|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|xox[abpr]-[A-Za-z0-9-]{10,}"
    r"|ya29\.[\w-]{20,}|\b1//0[\w-]{30,}"  # Google sign-in tokens (access, refresh)
    r"|-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"
)
SCOPES = {  # what a classic token needs, in words
    "repo": "work on your repositories",
    "workflow": "change GitHub Actions workflows",
    "delete_repo": "delete repositories",
}


def gh_args(tool_input: dict) -> list[str]:
    """The github tool's gh arguments: a list, or one line split as a shell would; [] if
    it can't be split. permissions.py checks exactly what runs."""
    raw = tool_input.get("args") or []
    try:
        args = shlex.split(raw) if isinstance(raw, str) else [str(a) for a in raw]
    except ValueError:
        return []
    return args[1:] if args[:1] == ["gh"] else args


def repo_names(args: dict) -> list[str]:
    """delete_repo's repositories: names (a list) and name (one, or several with commas)."""
    named = [*(args.get("names") or []), *str(args.get("name") or "").split(",")]
    return [n.strip().removeprefix("https://github.com/") for n in named if str(n).strip()]


def secret_file(name: str) -> bool:
    """A file name that is a secret by convention (.env, a key), not one meant to be shared."""
    is_secret = any(fnmatch.fnmatch(name, p) for p in SECRET_FILES)
    return is_secret and not any(fnmatch.fnmatch(name, p) for p in SHAREABLE)


class GitError(Exception):
    """What went wrong, in words the agent can act on."""


class Git:
    def __init__(self, token: str | None, ignore_file: Path):
        self._token = token
        self._account: dict | None = None  # the token's GitHub account, read once
        env = {name: os.environ[name] for name in PASSED_ON if name in os.environ}
        env |= {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GH_PROMPT_DISABLED": "1",
            "GH_NO_UPDATE_NOTIFIER": "1",
        }
        settings = {
            "core.hooksPath": os.devnull,
            "core.fsmonitor": "false",
            "core.pager": "cat",
            "core.editor": "false",  # nothing opens an editor: a merge uses --no-edit
            "commit.gpgSign": "false",
            "protocol.allow": "never",
            "protocol.https.allow": "always",
            "submodule.recurse": "false",
            "credential.helper": "",  # forget any other helper
            "core.excludesFile": str(ignore_file),
        }
        if token:
            env["GH_TOKEN"] = token
            settings["credential.https://github.com.helper"] = "!gh auth git-credential"
        env["GIT_CONFIG_COUNT"] = str(len(settings))  # out of sight of `ps`, unlike -c
        for i, (key, value) in enumerate(settings.items()):
            env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = key, value
        self._env = env

    async def run(self, folder: Path, args: dict) -> str:
        """Do one action in the project folder; what happened, or why it didn't."""
        action = args.get("action", "")
        if action not in ACTIONS:
            return f"Failed: action must be one of {', '.join(ACTIONS)}."
        started = time.monotonic()
        try:
            said = await getattr(self, f"_{action}")(folder, args)
        except GitError as error:
            logger.info(f"git {action} in {folder.name} failed: {error}")
            return f"Failed: {error}"
        logger.info(f"git {action} in {folder.name}: {time.monotonic() - started:.0f} s")
        return said

    async def _start(self, folder: Path, _args: dict) -> str:
        if (folder / ".git").exists():
            return "It's already a git repository."
        await self._git(folder, "init", "-q", "-b", "main")
        return "Started a git repository on branch main."

    async def _clone(self, folder: Path, args: dict) -> str:
        found = GITHUB_URL.match((args.get("url") or "").strip())
        if not found:
            raise GitError("clone takes a GitHub address: https://github.com/<owner>/<name>")
        if (folder / ".git").exists():
            raise GitError("this project is already a repository: clone into a new project")
        owner, name = found.groups()
        try:
            await self._git(folder, "init", "-q", "-b", "main")
            await self._git(
                folder, "remote", "add", "origin", f"https://github.com/{owner}/{name}.git"
            )
            await self._git(folder, "fetch", "-q", "origin")
            head = await self._git(folder, "ls-remote", "--symref", "origin", "HEAD")
            branch = re.search(r"ref: refs/heads/(\S+)\s+HEAD", head)
            if branch:
                b = branch.group(1)
                await self._git(folder, "checkout", "-q", "-B", b, "--track", f"origin/{b}")
        except GitError:
            shutil.rmtree(folder / ".git", ignore_errors=True)  # so it can be tried again
            raise
        on = f" on branch {branch.group(1)}" if branch else ": it's empty"
        return f"Cloned {owner}/{name}{on}."

    async def _commit(self, folder: Path, args: dict) -> str:
        message = (args.get("message") or "").strip()
        if not message:
            raise GitError("commit needs a message")
        self._need_repo(folder)
        await self._git(folder, "add", "-A")
        if not await self._git(folder, "status", "--porcelain"):
            return "Nothing to commit."
        try:
            secrets = await self._secrets(folder)
        except GitError:
            await self._git(folder, "reset", "-q")
            raise
        if secrets:
            await self._git(folder, "reset", "-q")  # unstaged again; the files are untouched
            looks = "looks like a secret" if len(secrets) == 1 else "look like secrets"
            raise GitError(
                f"not committed: {', '.join(secrets[:8])} {looks} (keys or tokens). Take them "
                "out, or add them to .gitignore, and commit again"
            )
        await self._git(folder, *await self._identity(folder), "commit", "-q", "-m", message)
        return "Committed " + await self._git(folder, "log", "-1", "--format=%h: %s")

    async def _switch(self, folder: Path, args: dict) -> str:
        branch = await self._branch_name(folder, args)
        await self._git(folder, "switch", "-q", *(["-c"] if args.get("create") else []), branch)
        return f"On branch {branch}."

    async def _merge(self, folder: Path, args: dict) -> str:
        branch = await self._branch_name(folder, args)
        return (
            await self._git(folder, *await self._identity(folder), "merge", "--no-edit", branch)
            or f"Merged {branch}."
        )

    async def _pull(self, folder: Path, _args: dict) -> str:
        self._need_repo(folder)
        return await self._git(folder, "pull", "--ff-only") or "Up to date."

    async def _push(self, folder: Path, _args: dict) -> str:
        owner, name = await self._origin(folder)
        branch = await self._current_branch(folder)
        await self._git(folder, "push", "-q", "-u", "origin", branch)
        return f"Pushed {branch} to https://github.com/{owner}/{name}."

    async def _create_repo(self, folder: Path, args: dict) -> str:
        name = re.sub(r"[^a-z0-9._-]+", "-", (args.get("name") or folder.name).lower()).strip("-.")
        if not name:
            raise GitError("create_repo needs a name")
        if (folder / ".git").exists() and (remote := await self._remote(folder)):
            raise GitError(f"this project already has a GitHub repository: {remote}")
        login = (await self.account(folder))["login"]
        private = bool(args.get("private"))
        description = (args.get("description") or "").strip()
        await self._gh(
            folder,
            "repo", "create", f"{login}/{name}", "--private" if private else "--public",
            *([f"--description={description}"] if description else []),
        )  # fmt: skip
        await self._start(folder, {})
        await self._git(folder, "remote", "add", "origin", f"https://github.com/{login}/{name}.git")
        kind = "private" if private else "public"
        return f"Created https://github.com/{login}/{name} ({kind}). Commit and push to fill it."

    async def _publish_pages(self, folder: Path, args: dict) -> str:
        owner, name = await self._origin(folder)
        branch = await self._current_branch(folder)
        head = await self._git(folder, "rev-parse", "HEAD")
        if head != await self._git_or_empty(folder, "rev-parse", f"origin/{branch}"):
            raise GitError(f"{branch} has commits GitHub doesn't: push first")
        path = "/docs" if (args.get("path") or "").strip("/ ") == "docs" else "/"
        site = f"repos/{owner}/{name}/pages"
        source = json.dumps({"source": {"branch": branch, "path": path}})
        code, said = await self._run(
            folder, "gh", "api", "--method", "POST", site, "--input", "-", stdin=source
        )
        if code and "409" in said:  # on already: point it at this branch
            await self._gh(folder, "api", "--method", "PUT", site, "--input", "-", stdin=source)
        elif code:
            raise GitError(said)
        url = json.loads(await self._gh(folder, "api", site)).get("html_url", "")
        deadline = time.monotonic() + PAGES_WAIT
        while time.monotonic() < deadline:
            code, said = await self._run(folder, "gh", "api", f"{site}/builds/latest")
            build = {} if code else json.loads(said or "{}")  # none yet: GitHub says 404
            if build.get("commit") == head and build.get("status") == "built":
                return f"Live at {url}"
            if build.get("commit") == head and build.get("status") == "errored":
                raise GitError(
                    f"GitHub Pages couldn't build it: {(build.get('error') or {}).get('message')}"
                )
            await asyncio.sleep(PAGES_EVERY)
        return f"Still building after {PAGES_WAIT} s: it will be at {url} in a few minutes."

    async def _delete_repo(self, folder: Path, args: dict) -> str:
        """Every repository named (all checked first), one question for all of them."""
        login = (await self.account(folder))["login"]
        repos = []
        for name in repo_names(args):
            full = name if "/" in name else f"{login}/{name}"
            if not re.fullmatch(r"[\w.-]+/[\w.-]+", full):
                raise GitError("delete_repo needs repositories: <owner>/<name>, or just names")
            if full.split("/")[0].lower() != login.lower():
                raise GitError(f"only repositories on your own account ({login}) can be deleted")
            repos.append(full)
        if not repos:
            raise GitError("delete_repo needs repositories: names: [<owner>/<name>, ...]")
        remote = await self._remote(folder) if (folder / ".git").exists() else ""
        found = GITHUB_URL.match(remote)
        for full in repos:
            await self._gh(folder, "repo", "delete", full, "--yes")
            if found and "/".join(found.groups()).lower() == full.lower():
                await self._git(folder, "remote", "remove", "origin")  # so create_repo can follow
        return "Deleted " + " and ".join(f"https://github.com/{full}" for full in repos) + "."

    async def github(self, folder: Path, tool_input: dict) -> str:
        """A gh command permissions.py let through, as the user's GitHub account: its
        output, or GitHub's own reason it failed."""
        if not self._token:
            return "Failed: GitHub isn't set up: ALFRED_GITHUB_TOKEN is missing from .env"
        args = gh_args(tool_input)
        code, said = await self._run(folder, "gh", *args)
        logger.info(f"gh {' '.join(args[:2])} in {folder.name}: exit {code}")
        if code:
            return f"Failed: GitHub said: {said or f'gh exited with {code}'}"
        return said or "Done."

    async def check(self) -> str | None:
        """For the health check: does the token work, and may it do what Alfred does?"""
        if not self._token:
            return None
        code, said = await self._run(Path.home(), "gh", "api", "-i", "user", "--jq", ".login")
        if code:
            if "401" in said or "Bad credentials" in said:
                return "it refused ALFRED_GITHUB_TOKEN: make a new token and put it in .env."
            return "I can't reach it: check the internet connection."
        found = re.search(r"(?im)^x-oauth-scopes:(.*)$", said)
        if not found:
            return None  # a fine-grained token: GitHub doesn't list what it may do
        have = {scope.strip() for scope in found.group(1).split(",")}
        missing = [scope for scope in SCOPES if scope not in have]
        if not missing:
            return None
        cant = " or ".join(SCOPES[scope] for scope in missing)
        return f"the token can't {cant}: tick {', '.join(missing)} on GitHub's token page."

    async def _remove_git(self, folder: Path, args: dict) -> str:
        """The project's git history, here only (GitHub isn't touched): the sandbox can't.
        Refused while it holds work that exists nowhere else, unless lose_work is set (the
        user said so, having heard what would be lost)."""
        git = folder / ".git"
        if not git.exists():
            return "There's no .git folder here."
        if (lost := await self._only_here(folder)) and not args.get("lose_work"):
            raise GitError(
                f"not removed: {lost}, and would be lost for good (the files stay). Push first, "
                "or tell the user and, only if they say to lose it, call again with lose_work: true"
            )
        await asyncio.to_thread(shutil.rmtree, git)
        return "Removed this project's .git folder; GitHub wasn't touched."

    async def _only_here(self, folder: Path) -> str:
        """The history that exists only in this .git: commits on no remote, or every commit
        when there's no remote or it's gone (a deleted repository). The files stay either way."""
        remote = await self._remote(folder)
        reachable = remote and not (await self._run(folder, "git", "ls-remote", "-q", "origin"))[0]
        if reachable:
            log = await self._git_or_empty(folder, "log", "--branches", "--not", "--remotes",
                                           "--oneline")  # fmt: skip
        else:
            log = await self._git_or_empty(folder, "log", "--branches", "--oneline")
        commits = len(log.splitlines())
        if not commits:
            return ""
        where = "on GitHub" if reachable else "anywhere else (no GitHub copy)"
        be = "isn't" if commits == 1 else "aren't"
        return f"{commits} commit{'s' * (commits > 1)} of history {be} {where}"

    async def _secrets(self, folder: Path) -> list[str]:
        """The files about to be committed that are, or hold, a secret."""
        names = (await self._git(folder, "diff", "--cached", "--name-only")).splitlines()
        found = [n for n in names if secret_file(Path(n).name)]
        code, added = await self._run(folder, "git", "diff", "--cached", "-U0", keep=None)
        if code:
            raise GitError(
                f"couldn't check the changes for secrets, so nothing was committed: {added}"
            )
        current = ""
        for line in added.splitlines():
            if line.startswith("+++ b/"):
                current = line[6:]
            elif line.startswith("+") and SECRETS.search(line) and current not in found:
                found.append(current)
        return found

    async def account(self, folder: Path) -> dict:
        """The token's GitHub account: login, name and id."""
        if not self._token:
            raise GitError("GitHub isn't set up: ALFRED_GITHUB_TOKEN is missing from .env")
        if self._account is None:
            self._account = json.loads(await self._gh(folder, "api", "user"))
        return self._account

    async def _identity(self, folder: Path) -> list[str]:
        """Commits as the GitHub account, with its private email; Alfred without a token."""
        try:
            me = await self.account(folder)
        except GitError:
            return ["-c", "user.name=Alfred", "-c", "user.email=alfred@localhost"]
        email = f"{me['id']}+{me['login']}@users.noreply.github.com"
        return ["-c", f"user.name={me.get('name') or me['login']}", "-c", f"user.email={email}"]

    async def _branch_name(self, folder: Path, args: dict) -> str:
        self._need_repo(folder)
        branch = (args.get("branch") or "").strip()
        if not branch or branch.startswith("-"):
            raise GitError("that needs a branch name")
        await self._git(folder, "check-ref-format", "--branch", branch)
        return branch

    async def _current_branch(self, folder: Path) -> str:
        branch = await self._git_or_empty(folder, "symbolic-ref", "--short", "HEAD")
        if not branch or not await self._git_or_empty(folder, "rev-parse", "--verify", "HEAD"):
            raise GitError("nothing committed yet: commit first")
        return branch

    async def _origin(self, folder: Path) -> tuple[str, str]:
        self._need_repo(folder)
        found = GITHUB_URL.match(await self._remote(folder))
        if not found:
            raise GitError("no GitHub repository for this project yet: create_repo first")
        return found.group(1), found.group(2)

    async def _remote(self, folder: Path) -> str:
        return await self._git_or_empty(folder, "remote", "get-url", "origin")

    @staticmethod
    def _need_repo(folder: Path) -> None:
        if not (folder / ".git").exists():
            raise GitError("not a git repository yet: start or clone first")

    async def _git(self, folder: Path, *args: str) -> str:
        code, said = await self._run(folder, "git", *args)
        if code:
            raise GitError(said or f"git {args[0]} failed")
        return said

    async def _git_or_empty(self, folder: Path, *args: str) -> str:
        code, said = await self._run(folder, "git", *args)
        return "" if code else said

    async def _gh(self, folder: Path, *args: str, stdin: str | None = None) -> str:
        code, said = await self._run(folder, "gh", *args, stdin=stdin)
        if code:
            raise GitError(said or f"gh {args[0]} failed")
        return said

    async def _run(
        self, folder: Path, *command: str, stdin: str | None = None, keep: int | None = SAID_AT_MOST
    ) -> tuple[int, str]:
        """(exit code, output with the token blanked out). Never a shell."""
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                cwd=folder,
                env=self._env,
                stdin=asyncio.subprocess.PIPE if stdin else asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
        except FileNotFoundError:
            return 127, f"{command[0]} isn't installed"
        try:
            out, _ = await asyncio.wait_for(
                process.communicate(stdin.encode() if stdin else None), SECONDS
            )
        except BaseException:  # too slow, or the task was stopped: don't leave it running
            process.kill()
            await process.wait()
            if asyncio.current_task().cancelling():
                raise
            return 124, f"{command[0]} {command[1]} took over {SECONDS} s and was stopped"
        said = out.decode(errors="replace").strip()
        if self._token:
            said = said.replace(self._token, "***")
        return process.returncode or 0, said[-keep:] if keep else said
