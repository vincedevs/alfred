"""Check a workbook before handing it over: formulas Excel can read, no cells that come out
as errors, and nothing lost from the original.

    python3 check_workbook.py made.xlsx [--original the-users-file.xlsx]

1. Functions newer than Excel 2007 are saved as _xlfn.NAME, or Excel shows #NAME?. Python
   libraries (openpyxl) save a formula as written, so the prefix is added here, in place.
   Dynamic-array functions (FILTER, SORT, UNIQUE…) can't be saved this way at all: listed.
2. LibreOffice recalculates a copy, and every cell that comes out as an error is listed.
3. With --original: sheets, sizes and formula counts that differ are listed, to account for.

Standard library only. Exit status 1 if anything is still wrong.
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

NEWER = [
    "AGGREGATE",
    "IFS",
    "IFNA",
    "MAXIFS",
    "MINIFS",
    "SWITCH",
    "XOR",
    "CONCAT",
    "TEXTJOIN",
    "XLOOKUP",
    "XMATCH",
    "DAYS",
    "ISOWEEKNUM",
    "STDEV.S",
    "STDEV.P",
    "VAR.S",
    "VAR.P",
    "RANK.EQ",
    "RANK.AVG",
    "PERCENTILE.INC",
    "PERCENTILE.EXC",
    "QUARTILE.INC",
    "QUARTILE.EXC",
    "MODE.SNGL",
    "MODE.MULT",
    "CEILING.MATH",
    "FLOOR.MATH",
    "NETWORKDAYS.INTL",
    "WORKDAY.INTL",
    "FORECAST.LINEAR",
    "NORM.DIST",
    "NORM.INV",
    "T.TEST",
    "COVARIANCE.S",
]  # fmt: skip — functions newer than Excel 2007
SPILLING = ["FILTER", "SORT", "SORTBY", "UNIQUE", "SEQUENCE", "RANDARRAY", "LET", "LAMBDA"]
FORMULA = re.compile(r"(<f\b[^>]*>)(.*?)(</f>)", re.S)
ERRORS = re.compile(
    r'<c r="([A-Z]+\d+)"[^>]*t="e"[^>]*>(?:<f[^>]*>.*?</f>|<f[^>]*/>)?<v>([^<]*)</v>', re.S
)


def call(names: list[str]) -> re.Pattern:
    """NAME( not already after a dot or a letter (so never _xlfn.NAME twice)."""
    return re.compile(r"(?<![\w.])(" + "|".join(map(re.escape, names)) + r")\(", re.I)


def sheets(book: zipfile.ZipFile) -> dict[str, str]:
    """Sheet name → its XML file, in the workbook's order."""

    def attrs(tag: str) -> dict[str, str]:
        return dict(re.findall(r'([\w:]+)="([^"]*)"', tag))

    found = [attrs(t) for t in re.findall(r"<sheet\b[^>]*>", read(book, "xl/workbook.xml"))]
    rels = [
        attrs(t)
        for t in re.findall(r"<Relationship\b[^>]*>", read(book, "xl/_rels/workbook.xml.rels"))
    ]
    targets = {r["Id"]: r["Target"] for r in rels}
    return {s["name"]: "xl/" + targets[s["r:id"]].lstrip("/").removeprefix("xl/") for s in found}


def read(book: zipfile.ZipFile, name: str) -> str:
    return book.read(name).decode("utf-8")


def prefix(path: Path) -> tuple[int, list[str]]:
    """Adds _xlfn. where Excel needs it; returns how many, and the spilling ones found."""
    newer, spilling, added, found = call(NEWER), call(SPILLING), 0, []
    with zipfile.ZipFile(path) as book:
        items = [(info, book.read(info)) for info in book.infolist()]
        targets = set(sheets(book).values())

    def fix(match: re.Match) -> str:
        nonlocal added
        formula, count = newer.subn(lambda m: f"_xlfn.{m.group(1).upper()}(", match.group(2))
        added += count
        found.extend(m.group(1).upper() for m in spilling.finditer(formula))
        return match.group(1) + formula + match.group(3)

    for i, (info, data) in enumerate(items):
        if info.filename in targets:
            items[i] = (info, FORMULA.sub(fix, data.decode("utf-8")).encode("utf-8"))
    if added:
        out = Path(tempfile.mkstemp(dir=path.parent, suffix=".xlsx")[1])
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as book:
            for info, data in items:
                book.writestr(info, data)
        shutil.move(out, path)
    return added, found


def errors(path: Path) -> list[str] | None:
    """Cells that are errors once LibreOffice has worked the formulas out; None without it."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        return None
    with tempfile.TemporaryDirectory() as folder:
        profile = f"-env:UserInstallation={Path(folder, 'profile').as_uri()}"
        subprocess.run(
            [office, "--headless", profile, "--convert-to", "xlsx", "--outdir", folder, str(path)],
            capture_output=True,
            timeout=300,
            check=False,
        )
        made = Path(folder, path.stem + ".xlsx")
        if not made.exists():
            return ["LibreOffice couldn't open the file: it may be damaged."]
        with zipfile.ZipFile(made) as book:
            return [
                f"{name}!{cell}: {value}"
                for name, file in sheets(book).items()
                for cell, value in ERRORS.findall(read(book, file))
            ]


def shape(path: Path) -> dict[str, tuple[int, int, int]]:
    """Sheet → (rows, columns, formulas): the last row and column holding anything."""

    def column(letters: str) -> int:
        return sum((ord(c) - 64) * 26**i for i, c in enumerate(reversed(letters)))

    with zipfile.ZipFile(path) as book:
        out = {}
        for name, file in sheets(book).items():
            text = read(book, file)
            filled = [
                (column(c), int(r))
                for c, r, body in re.findall(
                    r'<c r="([A-Z]+)(\d+)"[^>]*?(?:/>|>(.*?)</c>)', text, re.S
                )
                if re.search(r"<(v|f|is)\b", body or "")
            ]
            out[name] = (
                max((r for _, r in filled), default=0),
                max((c for c, _ in filled), default=0),
                len(re.findall(r"<f\b", text)),
            )
        return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--original", type=Path, help="the user's file it was made from")
    args = parser.parse_args()
    wrong = False

    added, spilling = prefix(args.workbook)
    print(f"Excel names: {added} newer function call(s) given their _xlfn. prefix.")
    if spilling:
        wrong = True
        print("Dynamic-array functions Excel won't read from this file; use classic ones:")
        print("\n".join(f"  {s}" for s in sorted(set(spilling))))

    found = errors(args.workbook)
    if found is None:
        print("Errors: not checked (LibreOffice isn't installed).")
    elif found:
        wrong = True
        print(f"Errors: {len(found)} cell(s) come out as errors:")
        print("\n".join(f"  {e}" for e in found[:50]) + ("\n  …" if len(found) > 50 else ""))
    else:
        print("Errors: none, recalculated by LibreOffice.")

    if args.original:
        before, after = shape(args.original), shape(args.workbook)
        changes = [
            f"  {name}: {before.get(name)} → {after.get(name)}"
            for name in dict.fromkeys([*before, *after])
            if before.get(name) != after.get(name)
        ]
        print(
            "Against the original (sheet: rows, columns, formulas):"
            if changes
            else "Against the original: same sheets, sizes and formula counts."
        )
        print("\n".join(changes)) if changes else None
        if any(name not in after for name in before):
            wrong = True
            print("A sheet of the original is missing.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
