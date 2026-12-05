# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org/).

## 1.2.0

### Added
- **Editing office files skill:** how to change, fix or make Word, PowerPoint, Excel and PDF
  files so they open cleanly: a copy, never the user's file; only what was asked; the file
  edited, never rebuilt from its text; formulas kept live; PDFs made through LibreOffice,
  whose fonts have ₱ (the basic PDF fonts draw it as a box). Its check, run before he says
  it's done, opens the file with LibreOffice, finds characters drawn as boxes and saves a
  picture of each page to look at; for a spreadsheet it adds the `_xlfn.` prefix Excel needs
  for newer functions (without it Excel shows `#NAME?`), recalculates the file, lists every
  error cell and what changed against the original.
- **Spreadsheets made by scripts are worked out:** a workbook whose formulas have no saved
  results (written by openpyxl or another program that doesn't calculate) is recalculated
  by LibreOffice when it's added, on a copy; the file itself isn't changed. Every formula
  cell now reads as its result with its formula beside it, so a figure can be explained
  and a wrong formula noticed; one that depends on the day says when it was calculated,
  one that reads another workbook says so, and errors (#DIV/0!) are kept. `.xls` goes the
  same way. Without LibreOffice, or if it fails, the formulas are read as before.
- **Spreadsheets read as they're shown:** numbers keep their format (33.6%, 1,234,567.80,
  dates without a midnight time), and charts are read as a table of their figures by
  category ("sheet Sales, chart 1"), from the cells they draw, as calculated.
  Each row carries its row number, to find and cite it by, and a formula repeated down a
  column is shown once, where it starts, so thousands of copies don't crowd out the
  figures (or match every search for a word inside them).
- **Figures a file states about itself are checked:** a dashboard total, a status column
  or a total written beside its own parts is checked against the raw data it comes from,
  and both are given if they disagree. Ties are named, a name that fits several people is never
  narrowed to one, and rows matched across files say which column they matched on. The
  delegate hands sums, counts and totals to the agent.
- **Data analysis and machine learning:** a new starter skill, `analysing-data-and-ml`:
  EDA, then a sound scikit-learn model (a held-out test set, a fixed seed, a baseline,
  cross-validation, preprocessing in a pipeline, no leakage), delivered as code, uv
  dependencies, run instructions and a README with the results. PyTorch only when asked
  or the data needs it. It reaches existing installs once.
- **Haiku for most tasks, Sonnet for hard ones:** the delegate marks a task hard only for
  a big build (an app with tests, a data or machine-learning pipeline, analysis across
  datasets), a retry after a failed or wrong result, or when you ask ("use Sonnet", "take
  your time"); "quick" keeps Haiku. A request within 30 minutes of a failed task in the
  same project goes to Sonnet. Each task keeps its model, after a restart too, and the
  Tasks panel shows it. `ALFRED_HARD_AGENT_MODEL` sets the hard model; existing databases
  gain the column in place.
- **Zips are unpacked** into their files, named by their path inside (Mac names too); zip
  bombs, paths that climb out, damaged entries and clutter are refused or skipped, each
  with the reason. A dropped folder keeps its folder names the same way.
- **Pictures are read:** charts, diagrams and photos in Word and PowerPoint files
  (grouped ones too, each image once), large pictures on PDF pages, and Word's native
  charts from the data inside them. Claude describes charts in full and diagrams as
  outlines or arrows ("Order → Payment"); the agent gets each file and picture to look at
  itself. A file's text is searchable before its pictures are read; pictures beyond the
  daily scan limit are noted on the file.
- **Diagrams are read:** a PowerPoint flowchart's joined shapes and SmartArt come straight
  from the file; loose drawings are shown to Claude as the slide; PDF pages with drawn
  diagrams are shown to Claude as the page (a table drawn with lines or cells isn't taken
  for one, but a page of many short labels, a flowchart's boxes, is). A deck is opened
  once for its text and diagrams, which a large one notices.
- **Markdown is split by its headings,** so a passage is cited by its section.
- **Old Office files** (`.doc`, `.ppt`, `.rtf`, OpenDocument) are converted by LibreOffice
  and cited by their own name.
- **Web facts are checked:** a citation may be a web page (HTML or PDF), read with the new
  `read_web_page`; the quote must be on it. A page on your own network is never fetched,
  even by a redirect or a changed address. The answer page lists them "from the web".
- **No unchecked answer from your files:** a task that read them is held back once to
  call `cite_answer`, unless its answer states nothing from them.
- **Quick answers from your files:** the delegate searches them itself (`search_files`)
  and, when one passage answers, says it once `check_answer_from_files` accepts the quote:
  seconds, not the agent's 10–20. Harder questions go to the agent.
- **A terminal to watch:** the conversation as chat bubbles, each answer's steps and checked
  quotes, a status bar, and the library page's address. `uv run alfred --plain` shows
  the plain log; the full log still goes to `logs/`.
- **Music:** Spotify by voice (play a song, artist, album or playlist; pause, skip,
  volume, what's playing), turned down while he's awake so he hears you.
- **Calendar and email, read-only:** what's on your Google calendars, and finding and
  reading Gmail.
- **Connecting accounts:** `uv run alfred-connect spotify` (or `google`) logs in once, also
  on a Pi with no screen; Alfred renews the login himself.
- **He says what's broken:** OpenAI, Claude and the accounts are checked at start (in the
  background) and on "are you OK?"; a problem shows in the status bar and he says it
  once, in plain words, with the fix ("its sign-in was refused: run claude setup-token").
- **Files arrive faster:** every file's text is read before any pictures (charts and photos
  in Word and PowerPoint follow in a second pass), two files at a time, so a whole zip is
  searchable in seconds. Pictures go to Claude inside the message, several a call
  (`ALFRED_VISION_PER_CALL`, default 8) and several calls at once (`ALFRED_VISION_AT_ONCE`,
  default 4), at the size Claude reads (1568 px): JPEG for photos and scans, PNG for
  drawings, see-through ones on white. Blank pictures are skipped, a picture repeated
  across files is read once, and pictures Claude can't read just now (busy, a rate limit)
  are tried again, then read a few minutes later rather than lost.
- **"The file I just sent":** files are listed newest first, with when each was added, and a
  quick answer can search one file.
- **A line on what each file is,** written by Claude behind the reading (ten files a call),
  so "the lease" finds `scan_0041.pdf`.
- **Room for a big library:** files up to 4 GB (Word and PowerPoint up to 2 GB), zips of
  up to 50,000 files, and Claude reads up to 20,000 scanned pages and pictures a day,
  asking first only past 10,000 in one file.
- **Deep research:** for a question that needs several sources or a careful check (or
  "research…"), the agent splits it into parts, researchers look into each at once in
  your files and on the web (Sonnet 5.5, `ALFRED_RESEARCH_MODEL`), a fact-checker that
  sees only the claims and their sources tests them, and the report goes on the apps page
  with every quote checked. He says the outcome in a few sentences; he starts one himself
  when a question needs it. The `deep-research` skill holds the method.
- **Every occurrence, not just the best matches:** the agent's new `find_in_documents`
  lists every place a word, phrase or pattern appears in your files (scans and slides
  too), with how many: for "every…", "which files…", "how many times…" and exact codes
  like `INV-2025-0042`. A pattern gets 10 seconds at most.
- **Taglish questions search better:** the search is written in English, and your own
  words, names and numbers are searched as you said them too.
- **Re-ranking (optional):** with `ALFRED_RERANK_MODEL=rerank-3-lite` and a Voyage key,
  search results are re-ordered by a re-ranker before they're used; if it's slow or down,
  search carries on without it. Off by default.
- **Clear the library** on the library page. Library actions now need a header only that
  page sends, so another website can't clear, delete or upload.
- **`./setup.sh`** installs everything Alfred needs, on the Pi or a Mac.
- **A git tool:** starting, cloning, committing, branches, merging, pulling and pushing,
  creating a GitHub repository and publishing on GitHub Pages run outside the sandbox
  (which can't write `.git`), with fixed arguments: hooks, your git config and other
  transports never run. Commits carry your GitHub name and private email.
- **A github tool:** any `gh` command (pull requests, issues, releases, workflows and
  runs, gists, labels, search, the API), run outside the sandbox as your account. Reading
  is free; changes are asked unless `github` is trusted; deleting, archiving, making a
  repository public or private, and API writes are always asked. `auth`, `secret`, keys,
  `extension`, `alias`, `config` and `codespace` never run, and files it's given must be
  in the project. A failure says GitHub's own reason.
- **The self-check reads the GitHub token's permissions** and says what it can't do
  ("the token can't delete repositories: tick delete_repo").
- **A live dock in the terminal:** running tasks with how long they've taken and what
  each is doing now; a question waiting for your answer, boxed with the exact action,
  then ✓ approved or ✗ declined; Hearing you, Thinking (a spinner), Speaking; every
  agent step (git, gh, writing files, finding text) labelled with its task; a time on
  each bubble; and a start card with the models and what's done without asking.
- **Developer lines under the status bar:** the last answer (time to the first word and
  to the end, and who answered: GPT-Live alone, the delegate or Claude), how long the
  session took to open, tokens, delegations; CPU and memory (Claude's processes
  included), the event loop's worst delay, branch and commit, re-ranking, warnings and
  errors, and the log file. Each finished task says its turns, tokens and cost.
- **An honest cost:** OpenAI (the voice by the open minute, ticking live, and embeddings)
  and Claude (tasks and the library's reading, marked "on your plan" when your plan
  covers it), instead of one figure that left most of OpenAI out.
- **Websites go live in one request:** the `publishing-a-website` skill creates the
  repository, pushes, turns on GitHub Pages, waits until the site is live and says the
  address.
- **`ALFRED_TRUST`:** kinds of action done without asking (push, github, pages, delete,
  install, publish, send, app, skill). Discarding changes, deleting on GitHub and running
  scripts from the web are always asked.
- **Your profile,** `~/.alfred/profile.md`: facts about you (your name) that every
  conversation and task knows.
- **Names in your files** reach GPT-Live, so it hears them right.

### Changed
- **A picture isn't called a scan:** a picture read by Claude vision is cited "from the
  picture", and a file's note counts scanned pages and pictures apart.
- **Published sites say what they left out** (prices, contact numbers), so you can ask
  for it.
- **The voice is GPT-Live 1.1** (was 1): it hears letters, numbers and mixed languages
  more accurately and keeps one accent, at the same price. `ALFRED_LIVE_MODEL=gpt-live-1`
  switches back.
- Dependencies updated: Pipecat 1.17 (its own resampler instead of soxr and resampy),
  the Claude Agent SDK 0.2.189, OpenAI 3.60, httpx 0.29, loguru 0.8, LiveKit 1.3,
  onnxruntime 1.32 and others. A permission check that fails or times out now blocks
  the action outright (the SDK's new `on_failure="block"`), rather than falling back.
- The agent decides with sensible defaults and says what it picked, asking only when a
  wrong guess would waste the work; it never asks what it can find out (your GitHub
  account). Work it built ends with what and where, not a citation check.
- The delegate searches every file unless you named one, and searches the web for
  anything recent, giving whole lists.
- While you have files, every question of fact goes to them first; GPT-Live is told
  quietly when files arrive mid-conversation.
- Reading is silent: no "your file is ready"; a large scan waits for your yes on the page.
- With files still being read, waiting for your yes, or waiting for tomorrow's scan limit,
  Alfred says which, rather than "it isn't in your documents".
- Memory is told not to keep what your files say (a prompt rule).
- `answering-from-documents` now says where to look, and how to cite the web. Starter
  skills are copied once, so update an existing install's copy by hand:
  `cp skills/answering-from-documents/SKILL.md ~/.alfred/skills/skills/answering-from-documents/`

### Fixed
- **Files Alfred makes show on the apps page:** it listed only web pages and sites, so a
  spreadsheet, document or script he made in a project couldn't be found. A "Files he made"
  section now lists them, newest first, to open or download (never hidden, installed or
  built files), any name opening from its link (spaces and `#` too), and he says the file's
  name when he's done.
- **A name said in part is passed on as said:** the names from your files that help GPT-Live
  hear them are now given as separate words, without titles or initials, so a surname said
  alone isn't completed to whichever person the list held; and when the passages fit a
  question more than one way (two people with the name you gave), the answer gives each.
- **Nothing is lost for sharing a page or a sheet with something else:** search kept one
  passage per location, so a row naming a product lost to another row of the same 500, and
  a second person on a page, in the page's other passage, was never seen. A page or section of up to 3,000 characters now comes whole; a big part (a sheet's
  500 rows) comes passage by passage, each counting on its own. A passage naming what you
  said in full (a pair of your words few passages share) stays on top whatever the
  re-ranker thinks, and a pair printed on every page (a heading) no longer counts as a
  name. The delegate searches the files before the web, before asking what you mean, and
  before saying it isn't there; each re-rank is logged.
- **He no longer falls asleep while his answer is coming:** your question didn't count as
  activity, so a reply that took a few seconds could meet the closing tone and be cut off
  mid-sentence. The quiet now counts from whoever spoke last.
- **Amounts are said right:** GPT-Live read long figures ("1,234,567.89") in pieces, so
  millions could sound like thousands. Every figure with thousands commas in an answer or
  task result now reaches his voice with its words, in its currency when one is written
  (pesos, dollars, euros, pounds, yen, rupees); phone numbers, codes and years are left
  alone.
- **A product, branch or person named in full is found:** in a big table every passage
  shares the header's words, so a product asked for at one store found the same product
  in another store's file instead. Search now also ranks passages with your words side by
  side (rarer pairs first, "500 ml" as "500ml"), counted double.
- **The time is asked, not remembered:** he took the time from when the conversation
  began, so 20 minutes in he was 20 minutes out. A clock tool gives the time now.
- **One yes per command:** a task retrying the same command after your yes isn't asked
  again; a different command still is.
- **Several PDFs at once no longer crash Alfred:** the library's two workers opened PDFs
  with pdfium at the same time, which isn't thread-safe; a zip of PDFs could end the
  process ("double free or corruption"). PDFs now take turns.
- **A file's pictures are read once:** finishing a file could queue another file's
  picture pass while the other worker was already on it, so Claude read them twice (and
  counted them twice against the daily limit), and the two writing the same picture
  could lose it ("Its pictures couldn't be read").
- **Search gives whole passages:** it cut each one to 900 characters, so an answer near
  the end of a passage (a name at the bottom of a page, the last columns of a row) was
  never seen. A table is cut between rows, each piece with the table's header, so a row
  is never read without what its columns are.
- **"Always" never covers what is always asked:** to deleting on GitHub, throwing away
  changes or running a script from the web, "always" is a yes for that one action; the
  next one is asked again.
- **A late copy of your answer can't approve the next question:** after a heard yes or
  no, the delegate passing the same answer on seconds later no longer answers a new
  question the task asked meanwhile.
- **Alfred's Google and Spotify sign-ins and the apps page's code** can't be read by the
  agent's shell, are never committed, and Google tokens are caught by the commit check.
- A commit whose secret check can't run is refused, not let through unchecked; an access
  code with accents or symbols is simply wrong instead of breaking the request; the
  permission check keeps its recent approvals instead of wiping them, and drops a list
  it never used.
- **No near-match answers:** asked for figures the files don't hold (an export that wasn't
  uploaded, a missing year), the agent now says what's missing instead of computing from
  another file, period or filter. A file named in a hand-over that the user never named is
  checked, not trusted; the delegate names only files the user did.
- "Good night, sir." (two words) ends the conversation too: only "Goodnight" did, so he
  said goodbye and stayed awake.
- An answer page is "on the apps page", not its file name read out letter by letter.
- Secrets aren't committed: `.env`, keys and credential files are ignored in every
  project, and a commit holding a token (GitHub, OpenAI, AWS, Google, Slack, a private
  key) is refused, naming the files.
- The apps and library page needs an access code (on the start card, kept in
  `~/.alfred/web-code`): others on the same Wi-Fi can't read answer pages, delete files
  or upload at your cost.
- `remove_git` refuses while the history exists nowhere else (commits not pushed, or no
  GitHub copy left) unless you said to lose it, and the question says so.
- A spoken yes is passed on straight away only when the last thing Alfred said was that
  "May I…?" question, never a yes to something else he asked.
- `gh repo sync --force`, `gh repo rename` and `gh repo deploy-key` are always asked.
- Deleting a GitHub repository says when there's no copy of it here.
- "Forget…" says what would go and waits for your yes.
- The website skill publishes only what you asked for (no figures, contacts or personal
  details unless asked), lists what's on the page, and always says the full address.
- Starter skills you never changed are brought up to date when Alfred updates them.
- A yes is no longer overridden: Claude Code asks its own permission callback after the
  check for some calls anyway (a skill's file, a .git folder), and that callback refused
  everything; it now lets through exactly the calls the check allowed.
- A plain spoken yes or no ("Yes, delete them") to the one question waiting is passed on
  at once, in code, instead of depending on the voice model, which missed quick replies.
- A project's own git history can be removed (the git tool's `remove_git`, asked first);
  the shell's `rm` of `.git` is pointed there, since the sandbox can't write it.
- No more `CanUseToolShadowedWarning` in the terminal on every task (Skill is still
  checked by permissions.py, as every tool is).
- A name or code is looked for across all files first, and the delegate no longer hands
  the agent its guess at the file.
- "Research" and "deep research" always use the deep-research skill.
- "Stop the job" stops it: GPT-Live hands it on instead of only saying so.
- A yes to an approval question is never lost: the delegate must pass exactly yes, always
  or no (a wordy "Yes. The user already said..." was taken as a no), and only what you
  said to that question.
- A "yes" to a task's question no longer stops the task: stop_task won't stop one that's
  waiting for an answer unless you said stop, and answer_task is used at once. Stopping
  or a question with nobody waiting reports exactly that, so Alfred doesn't say it's done.
- Deleting several repositories asks once, naming them all.
- Reading a page with `curl -D` (save the headers) no longer asks to "send data".
- Deleting a GitHub repository works (the git tool's `delete_repo`, your own account
  only). `gh` can't reach GitHub from the sandbox on a Mac (it can't check certificates
  there), so GitHub goes through the git and github tools, and the shell no longer gets
  the GitHub token at all.
- Pipecat's "Idle timeout detected" no longer shows while a task works (it's in the log).
- **Building things works smoothly by voice:** approval questions are plain words ("May I
  delete files, to start a fresh git history?") with the exact command on screen, not a
  command read out symbol by symbol; a "yes" to a task's question always reaches the
  task; something new to build gets its own project, so it's on the apps page; and the
  agent knows what its sandbox can't do, so it gives the address instead of testing
  around it and saving wrong lessons.
- **No "[breath]" in the transcript:** sounds GPT-Live notes are left out.
- Two files finishing together no longer fail saving their meaning vectors.
- Reading a web page to quote it no longer stops to ask your permission.
- **Big uploads no longer slow Alfred's voice:** the library's database work runs beside
  the conversation, not in its way (a 28 MB CSV used to stall it for up to 0.8 s at a time).
- **Big logs and exports (10 MB or more of rows or lines) are searched by keyword only:**
  they aren't sent to OpenAI for meaning search (a 1 GB log was hours of work and about
  $40), and when every file is searched they rank behind documents, so a million log lines
  can't crowd out the page that answers. Asked about one of them, the agent still finds
  every line.
- **"Go to sleep" is instant and reliable:** his "Goodnight, sir." now ends the
  conversation as soon as it has played; before, it needed a round trip through the
  delegate, which GPT-Live often skipped, so he stayed awake. The `sleep` tool is gone.
  His instructions follow OpenAI's GPT-Live template, and he speaks at an unhurried pace.
- Text saved by Excel on Windows reads right ("Peñafrancia", not "Pe�afrancia"), so quotes
  from it are accepted; UTF-16 text and a CSV's byte-order mark too.
- A spreadsheet total that is a formula with no saved result showed blank; its formula is
  shown, to work out.
- Files Alfred can't read were "ready" as unreadable characters; they fail with the reason.
- A file deleted while it was read stayed searchable; nothing of it is left now.
- A name that fits several files (`q3.csv` in two folders) no longer picks one at random.
- Large zips: each file is added without reading the whole library again; zips may be as
  large as the library has room for.
- Reading no longer waits for meaning search: embeddings catch up in the background.
- BMP and TIFF images, and large photos, are made PNGs of at most 2,000 pixels for Claude.
- `setup.sh` installs LibreOffice without its optional extras.

## 1.1.0

### Added
- **The library: answers from your own files, with checked citations.** Upload files on
  the apps page (`/library`); they are read in the background, page by page, and are
  searchable as they go. PDF text, Word, PowerPoint, Excel, CSV, EPUB, HTML, Outlook
  messages, text and code; scanned pages and images are read by Claude vision
  (`ALFRED_VISION_MODEL`). Same file twice is skipped; a new version replaces the old.
- Uploads go in 8 MB pieces and resume after a dropped connection; several files or a
  whole folder at once, two at a time; asks before replacing a file of the same name.
  Files up to 500 MB (100 MB for Word, PowerPoint, EPUB and web pages), 64 GB in all, and
  the card always keeps 10 GB free. Spreadsheets and text are read in batches, whatever
  their size; small files are read before large ones.
- Scans under control: a file with more than 200 scanned pages waits for your yes (on the
  page, or by voice), and at most 1,000 scanned pages are read a day; the rest carry on
  the next day.
- **Hybrid search:** keyword search plus meaning search (OpenAI `text-embedding-3-large`,
  1,024 numbers per chunk, embedded with its document and location, in `sqlite-vec`),
  their rankings merged. Offline, keyword search carries on and embeddings catch up later;
  a new embedding model re-embeds the library. Past 40 files, prompts get a summary of the
  library instead of every name.
- The agent searches, reads whole pages and sections,
  calculates spreadsheet figures in code, and checks every citation with `cite_answer`:
  each quote must be at the location it cites, or it isn't spoken. The full answer, with
  quotes and links to the page, goes on the apps page.
- A starter skill, `answering-from-documents`; starter skills added in later versions
  now reach existing installs (once).
- "What's in my library?" by voice; Alfred says when an uploaded file is ready. He knows
  which files the library holds, so a question they may answer goes to them first, even
  when you don't mention a file.
- The apps page, the library and answer pages share one design, a manor at night
  (midnight and candlelight, with a daylight version in light mode), with Alfred's bow-tie
  logo in the header, as the browser tab's icon and in the README: upload progress per
  file, live status while files are read, type, size and page counts.

### Removed
- The `benchmark/` folder. How to run the voice benchmark (fd-benchmark) is now in
  `docs/benchmarking.md`, with the one file it needs.

## 1.0.0 (2026-11-16)

The first release: Alfred, a general-purpose voice agent with the manner of an English
butler, built for coding, running on a Raspberry Pi 5.

### Voice
- "Hey Alfred" wakes him (a local wake word); a chime, then a GPT-Live conversation you
  can interrupt at any time, with echo cancellation.
- Quick answers and web search straight from the conversation; everything else is handed
  to the agent, and he keeps talking while it works. A chime marks the result.
- He speaks up by himself when a task finishes, asks something, or a reminder is due;
  what happened while he slept opens the next conversation.
- The conversation closes when it goes quiet (after a warning tone) or when you say
  "go to sleep".

### The agent
- A Claude agent (Claude Agent SDK) with one lasting session per project, in real folders
  under `~/.alfred/projects`, with files, a shell, the web, git and GitHub (a fine-grained
  token, `ALFRED_GITHUB_TOKEN`).
- A project's own `CLAUDE.md` or `AGENTS.md` reaches it; a repository's settings and
  hooks never do.
- Long builds and tests run in the background. It states only figures it read or worked
  out, and where from.

### Apps
- Apps the agent builds keep running so you can try them: it starts a project's server
  with `serve_app`, on a port from 8100–8199, at most three at once, each for up to four
  hours, without Alfred's keys. "What's running?", "stop the game", "restart it".
- The apps page (`ALFRED_WEB_PORT`) lists them, serves each project's static site, and the
  pages the agent made for you (reports, diffs).

### Memory, lessons and skills
- Facts about you, with their source and last use, learned from each conversation or when
  you say "remember"; a searchable history of tasks and conversations. `alfred-memory`
  lists, adds, forgets and exports them.
- Lessons the agent saves from its own work, for one project or everywhere.
- Skills (SKILL.md folders, in git under `~/.alfred/skills`): used when a task matches,
  written or fixed after asking. He starts with one: how to write a skill.

### Reminders, timers and alarms
- Set, listed and cancelled by voice; once, daily, on weekdays, at weekends or weekly.
  Kept in the database, so missed ones are said when he's back. Timers and alarms ring.

### Staying in control
- Three rules in code: free inside the project, asked out loud before anything public or
  hard to undo, never secrets or admin rights. "Always" allows a kind of action in a
  project until midnight; force-pushing is always asked.
- Shell commands run in the operating system's sandbox, reaching only package sites and
  GitHub. Every decision is in `~/.alfred/audit.jsonl`.
- One `.env` for settings and keys; lint and tests on every push; runs as a systemd user
  service.
