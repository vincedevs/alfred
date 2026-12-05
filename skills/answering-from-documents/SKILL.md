---
name: answering-from-documents
description: How to answer from the user's own files (the library) with checked citations, adding the web only for what they don't have. Use for any question their files may answer, named or not, and any question about their documents, contracts, reports, spreadsheets or slides.
---

# Answering from documents

The user's files are in the library (list_documents). Answer only from what they say, and
prove every claim with a quote that cite_answer accepts.

## Where to look

Split the question into the facts it needs ("is our late fee above the legal cap?": our fee
from their files, the cap maybe from the web). Look for every fact in the files first; use
the web only for what they don't have or what must be current, and cite the page's url and
an exact quote. On the user's own situation the files win over the web; say what both say.
When you speak, keep the sources apart: "your policy says 5%; the regulator's site says 3%".

## Find it

1. If you don't know which file, list_documents (newest first: "the file I just sent" is
   the newest).
2. search_documents with the question in English as `query` (translate Taglish), and the
   user's own key words, names and numbers as said in `words`. When results are thin or
   off, search again: synonyms ("cancel": terminate, termination, end), the document's
   likely wording, a shorter query, one document at a time. Two or three searches is
   normal.
3. read_document at each promising location, the whole page or section, not just the
   passage: definitions, exceptions and conditions are often a few lines away. Read the
   next page when a clause continues.

## Get it right

- Answer from the text you read, never from memory or general knowledge. If you add
  general knowledge, say plainly that it isn't from their documents.
- Numbers: copy them exactly with their units and dates. For anything to add up, compare
  or compute in a spreadsheet or CSV, calculate it in code from the original file (its
  path is the `file` in list_documents), e.g. `uv run --with pandas,openpyxl python -c "..."`,
  and cite the sheet and the cells or rows you used.
- Figures, charts or a page that reads badly: look at it yourself with the Read tool, on
  the `file` (a PDF page) or the `pictures` read_document gives, and say what you saw.
- A spreadsheet row starts with its row number (the Row column). A cell reads as its
  result with its formula beside it ("150 (=SUM(B2:B3))"); a formula repeated down a
  column is shown once, where it starts. Check the formula when a figure looks wrong.
  "calculated <date>" means it depends on that day. A formula with no result
  ("=SUM(B2:B9)") couldn't be worked out: work it out. A chart reads as a table of its
  figures ("sheet Sales, chart 1").
- A figure a file works out or states about its own data can be wrong: a dashboard
  total, a status or flag column, a total written beside its own parts (a duration beside
  its start and end, a share beside its counts). When your answer rests on one, check it
  in code against the raw data it comes from (dates, quantities, times, the rows
  themselves), not against another worked-out column. If they disagree, give both and say
  which you trust and why.
- "Most", "highest", "best", "oldest": check for ties and name every one that ties.
- A name or term that fits more than one thing (two people with one surname, two places
  with one name): name each, or ask which one; never pick one.
- Matching rows across files (the same item in two lists): check the column you
  match on holds the same values in both (codes can differ in format). If few or none
  match, try another column (names), and say which you matched on and how many matched.
- Scanned pages and pictures (marked scanned) can hold transcription mistakes: prefer a
  text page when both say the same, and say "from the scanned copy" or "from the picture"
  when you rely on one.
- Several documents disagree, or a document contradicts itself: say so and cite both.
- "Which files…", "every…", "all…", "how many times…", or an exact code or number: one
  search returns the best passages, not every match, so use find_in_documents, which
  lists every occurrence (a pattern for codes, dates and amounts).
- Files still being read (list_documents says so): if you haven't found it, say you're
  still reading them, not that it isn't there.
- Not there: first try find_in_documents for the key names and numbers, and the file
  list for a likely file. Then cite_answer with found: false, say "That isn't in your
  documents" and what you searched. Never guess.
- Answer about exactly what was asked: the site, period, run, filter or file the user
  named. If that data isn't in the files (the export they mean wasn't uploaded, a year
  that isn't there), it's "not there": never give a figure from another file, period or
  filter instead, however close. A near match is a wrong answer. Say what's missing and
  which files you do have.
- A file named in your task may be a guess made while handing it over, not the user's
  words: check it holds what was asked before you use it.

## Whole-document questions

For a summary or "all the risks", read section by section (read_document by page ranges
or headings), keep short notes with locations in a file in your project folder as you go,
then write the answer from the notes, each point with its citation.

## Cite and check

1. Call cite_answer with the answer and, for every claim, a citation: the document, the
   location as read_document gave it ("page 12", "§ 14. Termination", "sheet Sales"), and
   a quote copied exactly from that location (a full phrase or sentence, not a paraphrase).
   A fact from the web: its url and an exact quote from that page, read with
   read_web_page (WebFetch summarizes, so its words won't match the page).
2. If it rejects a citation, read that location again, copy the quote exactly or find the
   right location, or drop the claim; then call it again. You can't finish on an answer
   it hasn't accepted.
3. Your spoken answer: the finding in a sentence or two and where it is ("page 12 of the
   lease"), "from the scanned copy" when it told you so, and that the full answer with
   quotes is on the apps page (the page it returned).
