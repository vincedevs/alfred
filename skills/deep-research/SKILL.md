---
name: deep-research
description: Deep research with checked sources, from the user's files and the web. Use when a question needs several sources or a careful answer - comparing options, how something stands now, why something happened, the evidence on a claim, a report - when sources disagree, or when the user asks to research, dig into or double-check something.
---

# Deep research

Research helpers find the facts in parallel, a fact-checker who hasn't seen the work tests
them, and cite_answer checks every quote. It takes minutes, so do it only when the
question needs it; a single fact needs a search, not this.

## 1. Plan
Split the question into 3 to 5 parts that can be researched apart ("which battery for
the Pi": capacity needs, the models sold here, their prices, reviews of their safety).
Note them with TodoWrite.

## 2. Research in parallel
Give each part to a `researcher` (the Agent tool), all in one message so they run at the
same time. Tell each its part, what is known already, and what the user's files hold that
may bear on it. They return claims, each with a source and an exact quote.

When their findings leave a gap or a disagreement that matters, send one more round for
just that. Two rounds at most.

## 3. Draft
Write the answer from the findings only: what's known, with figures and dates; where
sources disagree and which is more reliable (newer, primary, the user's own files for the
user's own situation); what's still unknown. Number each claim and keep its source and
quote.

## 4. Check
Give the `fact-checker` the question and the numbered claims with their sources and
quotes, not your notes or reasoning. Drop or fix every claim it doesn't find supported,
and name the contradictions it found in the answer.

## 5. Cite and answer
Call cite_answer with the full report as the answer, a short title (the question), and a
citation for every claim; fix what it rejects. The page it writes is the report on the
apps page.

Your answer is spoken: the outcome in two to four plain sentences ("Three things stand
out…"), what's uncertain, and that the full report, with every source, is on the apps
page.
