"""The git tool: real git in a temporary folder, and a stand-in gh for GitHub."""

import asyncio
import os
import subprocess

import pytest

from alfred.repo import Git

GH = """#!/bin/sh
printf '%s\\n' "$*" >> {log}
case "$*" in
  "api user") echo '{{"login": "vincedevs", "name": "Juan Dela Cruz", "id": 42}}' ;;
  "repo create"*) echo "https://github.com/vincedevs/harbor-bakery" ;;
  "repo delete"*) ;;
  "pr list") echo "#3  Add dark mode" ;;
  "pr merge"*) echo "GraphQL: Pull request is not mergeable" >&2; exit 1 ;;
  "api -i user --jq .login") printf 'HTTP/2.0 200 OK\nX-Oauth-Scopes: repo, workflow\n\n' ;;
  "api --method POST"*) cat > /dev/null; echo '{{}}' ;;
  *"/builds/latest") printf '{{"status": "built", "commit": "%s"}}' "$(git rev-parse HEAD)" ;;
  "api repos/"*"/pages") echo '{{"html_url": "https://vincedevs.github.io/harbor-bakery/"}}' ;;
esac
"""


@pytest.fixture
def project(tmp_path, monkeypatch):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "gh").write_text(GH.format(log=tmp_path / "gh.log"))
    (bin_ / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_}:{os.environ['PATH']}")
    folder = tmp_path / "harbor"
    folder.mkdir()
    return folder


def git_out(folder, *args):
    return subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True).stdout


def test_start_commit_switch_and_merge_as_the_github_account(project, tmp_path):
    git = Git("tok", tmp_path / "ignore")

    async def main():
        assert (await git.run(project, {"action": "start"})).startswith("Started")
        (project / "index.html").write_text("<h1>Harbor Bakery</h1>")
        said = await git.run(project, {"action": "commit", "message": "Add the site"})
        assert said.startswith("Committed") and "Add the site" in said
        author = git_out(project, "log", "-1", "--format=%an <%ae>").strip()
        assert author == "Juan Dela Cruz <42+vincedevs@users.noreply.github.com>"
        assert await git.run(project, {"action": "commit", "message": "Again"}) == (
            "Nothing to commit."
        )
        await git.run(project, {"action": "switch", "branch": "dark-mode", "create": True})
        (project / "style.css").write_text("body{}")
        await git.run(project, {"action": "commit", "message": "Dark mode"})
        await git.run(project, {"action": "switch", "branch": "main"})
        await git.run(project, {"action": "merge", "branch": "dark-mode"})
        assert (project / "style.css").exists()

    asyncio.run(main())


def test_what_the_agent_passes_never_becomes_an_option(project, tmp_path):
    git = Git(None, tmp_path / "ignore")

    async def main():
        await git.run(project, {"action": "start"})
        for bad in ("--upload-pack=touch x", "-c", "two words", ""):
            said = await git.run(project, {"action": "switch", "branch": bad, "create": True})
            assert said.startswith("Failed")
        for url in (
            "file:///etc",
            "ext::sh -c touch% x",
            "https://github.com/a/b;rm",
            "git@github.com:a/b",
        ):
            assert (await git.run(project, {"action": "clone", "url": url})).startswith("Failed")
        assert (await git.run(project, {"action": "rebase"})).startswith("Failed: action")
        assert "GitHub isn't set up" in await git.run(
            project, {"action": "create_repo", "name": "x"}
        )

    asyncio.run(main())


def test_hooks_and_other_transports_never_run(project, tmp_path):
    git = Git(None, tmp_path / "ignore")
    marker = tmp_path / "hook-ran"

    async def main():
        await git.run(project, {"action": "start"})
        hook = project / ".git" / "hooks" / "pre-commit"
        hook.write_text(f"#!/bin/sh\ntouch {marker}\n")
        hook.chmod(0o755)
        (project / "a.txt").write_text("a")
        assert (await git.run(project, {"action": "commit", "message": "A"})).startswith(
            "Committed"
        )
        assert not marker.exists()
        subprocess.run(["git", "init", "-q", "--bare", str(tmp_path / "bare")], check=True)
        code, said = await git._run(project, "git", "push", str(tmp_path / "bare"), "HEAD")
        assert code and "not allowed" in said  # only https
        assert (await git._run(project, "echo", "token tok"))[1] == "token tok"
        assert (await Git("tok", tmp_path / "i")._run(project, "echo", "tok"))[1] == "***"

    asyncio.run(main())


def test_a_site_goes_on_github_pages(project, tmp_path):
    git = Git("tok", tmp_path / "ignore")

    async def main():
        (project / "index.html").write_text("<h1>Harbor Bakery</h1>")
        said = await git.run(project, {"action": "create_repo", "name": "Harbor Bakery"})
        assert said.startswith("Created https://github.com/vincedevs/harbor-bakery (public)")
        remote = git_out(project, "remote", "get-url", "origin").strip()
        assert remote == "https://github.com/vincedevs/harbor-bakery.git"
        await git.run(project, {"action": "commit", "message": "Add the site"})
        said = await git.run(project, {"action": "publish_pages"})
        assert "push first" in said  # GitHub doesn't have it yet
        git_out(project, "update-ref", "refs/remotes/origin/main", "HEAD")  # as if pushed
        said = await git.run(project, {"action": "publish_pages"})
        assert said == "Live at https://vincedevs.github.io/harbor-bakery/"
        again = await git.run(project, {"action": "create_repo", "name": "other"})
        assert "already has a GitHub repository" in again
        theirs = await git.run(project, {"action": "delete_repo", "name": "someone/site"})
        assert "only repositories on your own account" in theirs
        both = {"action": "delete_repo", "names": ["harbor-bakery", "vincedevs/old-site"]}
        said = await git.run(project, both)
        assert said == (
            "Deleted https://github.com/vincedevs/harbor-bakery and "
            "https://github.com/vincedevs/old-site."
        )
        assert git_out(project, "remote").strip() == ""  # gone with it

    asyncio.run(main())
    calls = (tmp_path / "gh.log").read_text()
    assert "repo create vincedevs/harbor-bakery --public" in calls
    assert "api --method POST repos/vincedevs/harbor-bakery/pages --input -" in calls
    assert "repo delete vincedevs/harbor-bakery --yes" in calls
    assert "someone/site" not in calls  # checked before anything is deleted


def test_any_gh_command_runs_and_says_why_it_failed(project, tmp_path):
    git = Git("tok", tmp_path / "ignore")

    async def main():
        assert await git.github(project, {"args": ["pr", "list"]}) == "#3  Add dark mode"
        failed = await git.github(project, {"args": "gh pr merge 3 --squash"})
        assert failed == "Failed: GitHub said: GraphQL: Pull request is not mergeable"
        none = await Git(None, tmp_path / "i").github(project, {"args": ["pr", "list"]})
        assert "ALFRED_GITHUB_TOKEN is missing" in none

    asyncio.run(main())


def test_the_health_check_says_what_the_token_cant_do(project, tmp_path):
    async def main():
        said = await Git("tok", tmp_path / "ignore").check()
        assert said == (
            "the token can't delete repositories: tick delete_repo on GitHub's token page."
        )
        assert await Git(None, tmp_path / "ignore").check() is None

    asyncio.run(main())
