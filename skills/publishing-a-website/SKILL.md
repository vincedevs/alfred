---
name: publishing-a-website
description: How to put a website on the user's GitHub and publish it with GitHub Pages, ending with its live address. Use when the user asks to publish, deploy, host, push or put online a site, page or portfolio, including one built from their files.
---

# Publishing a website

The user's way, so don't ask about any of it:
- The repository: on their GitHub account, public, named after the site in
  lowercase-with-hyphens ("Harbor Bakery" is harbor-bakery). Private only if they say so;
  GitHub Pages on a private repository needs a paid plan.
- Published with GitHub Pages, from the branch you're on.

## What goes on the page

A published site is public: anyone can read it. From the user's files, put on it only
what they asked for. No figures (revenue, prices, readings), contact details, people's
names, addresses or internal codes unless they asked for them by name; when unsure, leave
it out and say so. Your answer lists what the page shows and what you left out
("no prices or contact numbers"), so they can check it or ask for more.

## Steps

1. The site is a static one: index.html at the project's top (or in docs/), with its CSS,
   scripts and pictures beside it, linked by relative paths (`style.css`, not
   `/style.css`, which breaks under github.io/<repository>/).
2. git tool, action start (if it isn't a repository yet), then commit.
3. create_repo, with the name and a one-line description (not if the project has one).
4. push.
5. publish_pages, path / (or /docs). It waits until the site is live and gives the
   address.

Say the full address (https://…), every time, so the user can open it at once. If
publish_pages says it's still building, say it will be live there in a few minutes.
Changes later: commit and push; GitHub Pages rebuilds by itself.
