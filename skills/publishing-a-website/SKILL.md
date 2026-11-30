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

## Steps

1. The site is a static one: index.html at the project's top (or in docs/), with its CSS,
   scripts and pictures beside it, linked by relative paths (`style.css`, not
   `/style.css`, which breaks under github.io/<repository>/).
2. git tool, action start (if it isn't a repository yet), then commit.
3. create_repo, with the name and a one-line description (not if the project has one).
4. push.
5. publish_pages, path / (or /docs). It waits until the site is live and gives the
   address.

Say the address. If publish_pages says it's still building, say it will be live there in
a few minutes. Changes later: commit and push; GitHub Pages rebuilds by itself.
