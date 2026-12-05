---
name: editing-office-files
description: How to change, fix or make Word, PowerPoint, Excel and PDF files so they open cleanly in their own app, keep their formulas and formatting, and show every character (₱ included). Use when the user asks to fix, update, correct, convert or create a document, report, spreadsheet, slide deck or PDF, add something to one, or make a changed copy of one.
---

# Editing office files

The test is the file's own app: it opens with no repair prompt, looks like the original
where you didn't change it, shows every character (a ₱ drawn as a box is a broken file),
and in a spreadsheet every number that comes from the workbook is still a live formula.

## Every file

- Never change the user's file. Copy it into the project folder under a name that says
  what changed (`Store Inventory - price comparison.xlsx`) and edit the copy: the apps page
  lists it for the user to open.
- Change only what was asked. Anything else that looks wrong: list it when you're done, or
  ask; never fix it unasked.
- Edit the file itself, never a rebuild from its extracted text: that loses the formatting,
  tables, pictures and, in a spreadsheet, the formulas.
- Python libraries, run with uv: `uv run --with openpyxl` (Excel), `--with python-docx`
  (Word), `--with python-pptx` (PowerPoint).

## Check before you say it's done

```
uv run --with pypdfium2 python <skills folder>/editing-office-files/check_file.py "<the copy>" --original "<the user's file>"
```

For Word, PowerPoint and PDF it opens the file with LibreOffice, finds characters drawn as
boxes, and saves a picture of each page: look at them (Read the pictures) for anything cut
off, overlapping or out of place. For a spreadsheet it adds the prefixes Excel needs for
newer functions, recalculates the file and lists every cell that comes out as an error, and
what changed against the original. Fix and run it again until it's clean and every change
it lists is one you meant (leave out `--original` for a new file). Then tell the user the
file's name, what you changed, and anything you found but left alone.

## Excel (.xlsx)

- Load the copy as it is: never `data_only=True` on a file you save (the formulas are lost),
  and never write it out from pandas (formulas, formats, charts and other sheets are lost).
- What comes from the workbook is a formula (a lookup, a sum, a comparison), filled down
  every row of its table, so it stays right when the data changes. What comes from outside
  (another file, the web) is typed in, with a note of where it came from.
- Formulas as Excel writes them, in English with commas: `=VLOOKUP(A2,Prices!A:B,2,FALSE)`.
- Classic functions where they do the job (SUMIFS, COUNTIFS, INDEX/MATCH, IFERROR). Newer
  ones (XLOOKUP, IFS, AGGREGATE…) need an `_xlfn.` prefix in the file: the check adds it.
  Dynamic-array functions (FILTER, SORT, UNIQUE, SEQUENCE, LET) can't be saved for Excel
  from Python: don't use them. LibreOffice may not know the newest (XLOOKUP): an error on
  one is a reason to use the classic way.
- Keep the sheets, their order and names, charts, named ranges and styles; a new column or
  sheet takes the header style of its neighbours.

## Word (.docx)

- New text takes the document's own styles (`Heading 1`, `Normal`, its table style), never
  fonts and sizes set by hand, so it matches the rest.
- Keep the headers, footers, numbering and pictures. A table of contents or page numbers
  are fields Word fills in when the file is opened: say so if you added one.

## PowerPoint (.pptx)

- New slides use the deck's own layouts, with text in their placeholders, so they match.
- Keep text short enough to fit its box: the page pictures show any that runs over.

## PDF

- A PDF isn't edited: change its source (a Word file, a page) and convert it again, or make
  a new PDF.
- Make it from a Word file or a web page through LibreOffice:
  `soffice --headless --convert-to pdf "<file>"`. It uses the system's fonts, which have ₱.
- Drawing it in code (reportlab, fpdf2): their built-in fonts (Helvetica, Times) have no ₱
  and draw a box, or refuse. Register a font that has every character first;
  `fc-list :charset=20b1` lists those with ₱ (DejaVu Sans usually does).
- A long table goes over several pages with its header row repeated on each.
