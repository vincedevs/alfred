"""Look over a Word, PowerPoint, Excel or PDF file before handing it over: it opens, every
character shows, nothing of the original is lost, and its pages can be looked at.

    uv run --with pypdfium2 python check_file.py "<file>" [--original "<the user's file>"]

1. Word, PowerPoint and Excel files are opened by LibreOffice and turned into a PDF: a file
   it can't open is damaged.
2. The PDF's text is read back: a character drawn as a box (■ □ �) is one its font hasn't
   got, as with ₱ in the basic PDF fonts.
3. Its pages are saved as pictures in .alfred/checks/<file name>/ (hidden from the apps
   page): look at them, for anything cut off, overlapping or out of place.
4. With --original: the number of pages, before and after.
A spreadsheet gets check_workbook.py's checks instead (formulas Excel can read, no errors):
printed, it's pages of rows, not worth looking at.
Exit status 1 if anything is wrong.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

OFFICE = {".docx", ".doc", ".odt", ".rtf", ".pptx", ".ppt", ".odp"}
SPREADSHEETS = {".xlsx", ".xlsm"}
BOXES = "■□▯�"  # what a missing character is drawn as, or read back as
PAGES_SHOWN = 8
WIDTH = 1100  # pixels: a page picture wide enough to read its smallest text


def as_pdf(path: Path, folder: str) -> Path | None:
    """The file itself if it's a PDF, else LibreOffice's PDF of it (None: it couldn't)."""
    if path.suffix.lower() == ".pdf":
        return path
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        sys.exit("LibreOffice isn't installed: it's needed to open the file.")
    profile = f"-env:UserInstallation={Path(folder, 'profile').as_uri()}"
    run = [office, "--headless", profile, "--convert-to", "pdf", "--outdir", folder, str(path)]
    subprocess.run(run, capture_output=True, timeout=300, check=False)
    made = Path(folder, path.stem + ".pdf")
    return made if made.exists() else None


def pages(pdf: Path) -> int:
    import pypdfium2 as pdfium

    return len(pdfium.PdfDocument(pdf))


def look(pdf: Path, name: str) -> tuple[int, list[str], list[Path]]:
    """Its page count, the pages with boxes for characters, and pictures of its pages."""
    import pypdfium2 as pdfium

    document, boxed, shown = pdfium.PdfDocument(pdf), [], []
    out = Path(".alfred", "checks", name)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for number, page in enumerate(document, 1):
        text = page.get_textpage().get_text_range()
        if any(box in text for box in BOXES):
            line = next(line for line in text.splitlines() if any(b in line for b in BOXES))
            boxed.append(f"page {number}: {line.strip()[:100]}")
        if number <= PAGES_SHOWN:
            picture = out / f"page-{number}.png"
            page.render(scale=WIDTH / page.get_width()).to_pil().save(picture)
            shown.append(picture)
    return len(document), boxed, shown


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", type=Path)
    parser.add_argument("--original", type=Path, help="the user's file it was made from")
    args = parser.parse_args()
    wrong = False

    if args.file.suffix.lower() in SPREADSHEETS:
        workbook = [
            sys.executable,
            str(Path(__file__).with_name("check_workbook.py")),
            str(args.file),
        ]
        workbook += ["--original", str(args.original)] if args.original else []
        return subprocess.run(workbook, check=False).returncode
    if args.file.suffix.lower() not in OFFICE | {".pdf"}:
        sys.exit(f"{args.file.suffix} isn't a Word, PowerPoint, Excel or PDF file.")

    with tempfile.TemporaryDirectory() as folder:
        pdf = as_pdf(args.file, folder)
        if pdf is None:
            print("Opens: no. LibreOffice couldn't open it: the file is damaged.")
            return 1
        count, boxed, shown = look(pdf, args.file.name)
        print(f"Opens: yes, {count} page(s).")
        if boxed:
            wrong = True
            print("Missing characters, drawn as boxes (use a font that has them):")
            print("\n".join(f"  {line}" for line in boxed))
        else:
            print("Missing characters: none.")
        if args.original:
            before = pages(as_pdf(args.original, folder) or args.original)
            print(f"Pages: {before} in the original, {count} now.")
    more = f" (the first {PAGES_SHOWN} of {count})" if count > len(shown) else ""
    print(f"Look at the pages{more}, for anything cut off, overlapping or out of place:")
    print("\n".join(f"  {picture}" for picture in shown))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
