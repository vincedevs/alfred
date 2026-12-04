<p align="center"><img src="alfred/static/alfred-logo.svg" width="120" alt="Alfred's logo: a bow tie in a circle"></p>

<h1 align="center">Alfred</h1>

A general-purpose voice agent with the manner of an English butler, built for coding. Say
**"Hey Alfred"**, hear a chime, and talk. You can interrupt him at any time.

Alfred has no built-in features. He does what an agent can do: read, write and run code,
use git and GitHub, research the web, make files and pages. He **remembers** what you tell
him, and **learns skills**: when he works out how to do something, or you teach him, he
saves it (after asking) and uses it next time.

- "Open the portfolio project and add a dark mode." Each project keeps its own lasting
  session: "now make the toggle remember my choice" carries on from there.
- "Push it." He asks first, then pushes; "yes, and don't ask again" lets him push in that
  project for the rest of the day, and `ALFRED_TRUST` for good. "Open a pull request
  instead."
- "Build a one-page site from my files and put it on GitHub Pages." He ends with its
  address.
- "What's new in Pipecat this month?" "Write a script that renames my photos by date."
- "Remember that I always want tests before a commit." "What do you know about me?"
- "This is how we deploy: … Learn it." "What skills do you have?"
- "Set a timer for ten minutes." "Wake me at seven." "Remind me to call the bank at three."
  "Every weekday at 8:45, remind me about stand-up."
- "Make a snake game I can play on my phone." He builds it, starts it and says where to
  open it. "What's running?" "Stop the game."
- Drop files, a folder or a zip at the library address on his start card
  (`http://<pi>:8080/library?code=…`; the code keeps others on the Wi-Fi out), then:
  "What's the notice period in my lease?" "What were total sales in March?" He answers with the page, and puts the full answer,
  with quotes, on the apps page. Every quote is checked against the file first.
- "Research which solar batteries suit a house in Davao." "Double-check that against my
  quotes." Deep research: helpers look into each part at once, in your files and on the
  web, a fact-checker tests the claims, and the report, every quote checked, is on the
  apps page. He starts one himself when a question needs it; it takes a few minutes.
- "Play some lo-fi." "Skip this." "Louder." "What's playing?" (Spotify, once connected)
- "What's on my calendar tomorrow?" "Any new email from Maria?" "Read it to me." (Google,
  once connected; he only reads)
- "Are you OK?" He checks OpenAI, Claude and your accounts, and says what's wrong.
- "How's it going?" "Stop that." "Go to sleep."

How it works: [docs/architecture.md](docs/architecture.md).

## What it sounds like

| Sound | Meaning |
|---|---|
| Wake chime | He heard "Hey Alfred" and is listening |
| Soft chime | A task finished |
| Single soft tone | He stops listening in 5 seconds unless you speak |
| Low two-note sound | He has stopped listening |
| Two short low beeps | He couldn't connect: check the internet and the keys |

## Staying in control

- **Free:** anything inside the project he's working in, the web, and local git.
- **Asks you out loud first:** anything public or hard to undo: pushing, opening or merging
  pull requests, publishing, deleting, installing system software, sending data out, and
  saving a skill. Anything but a clear yes is a no; "always" means yes to that kind of
  action in that project until midnight. `ALFRED_TRUST` lists kinds he never asks about
  (`push,github,pages` say); discarding changes and deleting on GitHub are always asked,
  and he never force-pushes.
- **Never:** secrets outside the project (keys, SSH, his own settings), admin rights.
- Shell commands run in the operating system's sandbox: writes stay in the project, and
  the network reaches only package sites and GitHub. Git and GitHub go through his git
  and github tools, outside it: hooks, your git config, `gh`'s logins, keys and
  extensions never run, deleting or making a repository public is always asked, and the
  shell never sees the GitHub token.
- Every action is in `~/.alfred/audit.jsonl`. Skills are a git repository in
  `~/.alfred/skills`: every change is a commit you can read and undo.

## Setup

You need an OpenAI API key (`gpt-live-1.1`, `gpt-6-luna`) and a Claude sign-in (your Claude
plan via `claude setup-token`, or an API key); for GitHub, a fine-grained token. Then, on
the Raspberry Pi or a Mac:

```bash
./setup.sh
```

It installs only what is missing: [uv](https://docs.astral.sh/uv/) and the Python
packages, the agent's sandbox (`bubblewrap`, `socat`; built into macOS), `git` and the
GitHub CLI, PortAudio, and LibreOffice, which reads old Office files and works out the
formulas in spreadsheets made by scripts (`--no-office` skips it). It
makes `.env` from `.env.example` and says which keys are missing. `--service` (Linux)
starts Alfred at boot. On a Mac, allow microphone access for your terminal when asked.

### Music, calendar and email (optional)

Each login is done once, with `uv run alfred-connect spotify` or `google`: open the link it
prints on any device, approve, and paste back the address the browser lands on (that page
won't load; that's expected, so this works on a Pi with no screen). Alfred keeps the login
and renews it himself: there's nothing to run again.

- **Spotify** (needs Premium): create an app at developer.spotify.com, add the redirect URI
  `http://127.0.0.1:8765/callback`, and put its Client ID in `SPOTIFY_CLIENT_ID`. Music
  plays on a Spotify speaker: the Spotify app on a computer or phone, or the Pi itself
  with [Raspotify](https://github.com/dtcooper/raspotify) (name it in `SPOTIFY_SPEAKER`).
  While Alfred is awake the music is turned down, so he hears you.
- **Google** (read-only): in Google Cloud, turn on the Calendar and Gmail APIs, make an
  OAuth client of type "Desktop app", add yourself as a test user, and put its ID and
  secret in `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Then set the app's publishing
  status to "In production" (no review is needed for your own account): while it says
  "Testing", Google ends the login every 7 days.

## Run

```bash
uv run alfred
```

Wait for `Say "Hey Alfred"` in the status bar, then speak. Ctrl+C stops him; unfinished
tasks carry on next time. The terminal shows the conversation, each answer's steps and
checked quotes; `uv run alfred --plain` shows the plain log instead.

To run him as a service on the Pi (starts on boot, restarts on failure), see
[docs/architecture.md](docs/architecture.md#running-as-a-service).

## Where things live

Everything Alfred keeps is in `~/.alfred` (set by `ALFRED_DATA`):

| Path | What |
|---|---|
| `profile.md` | Facts about you that you write (your name), known in every conversation and task |
| `alfred.db` | Facts about you, history, tasks, sessions |
| `projects/` | One folder per project (`general` for the rest); its `.alfred/` holds the app's log and pages he made for you |
| `library/` | Files you uploaded to ask about, and `library.db` (their text and index) |
| `skills/` | His skills, in git |
| `audit.jsonl` | Every action the agent tried, and the decision |

```bash
uv run alfred-memory            # what he knows about you (also: add, forget, export)
uv run alfred-reset             # wipe everything (also: memory, logs)
```

Logs are in `logs/`, one per run, deleted after 14 days.

## Development

```bash
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

Versions follow [Semantic Versioning](https://semver.org/); see [CHANGELOG.md](CHANGELOG.md).
Latency and turn-taking are measured with fd-benchmark: [docs/benchmarking.md](docs/benchmarking.md).

## Costs and privacy

Talking costs about $0.05 a minute (OpenAI). The agent's tasks are billed by Claude: most run on
Haiku; hard ones (a big build, analysis or machine learning, a retry after a failure, or
when you ask) on Sonnet, `ALFRED_HARD_AGENT_MODEL`; deep research uses Sonnet,
`ALFRED_RESEARCH_MODEL`, and many calls: it counts most. Each task's model is on screen and
its cost in the log. Nothing is sent before "Hey Alfred", except when he speaks up
about a task. Scanned pages and images in the library are read by Claude (about 2,000
tokens a page; he asks before a scan of over 10,000 pages, and reads at most 20,000 a
day); text PDFs and Office files are read on the Pi. For meaning search, the text of every file goes
to OpenAI to be embedded (about $1 per 10,000 pages, once; big logs and exports of rows,
10 MB or more, are searched by keyword only and never sent). With re-ranking on
(`ALFRED_RERANK_MODEL`, off by default), each search's question and candidate passages
also go to Voyage (the first 200 million tokens are free, then about $1 a month at 50
questions a day). Your voice goes to OpenAI and the agent's work to Claude; everything
he keeps stays in `~/.alfred`.
