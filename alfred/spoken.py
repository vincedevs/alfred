"""Figures as they're said. GPT-Live reads "₱2,727,742.23" in pieces ("2,727 … ,742
pesos 23"), so a listener hears thousands; given the words, it says them right."""

import re

AMOUNT = re.compile(
    r"(?P<peso>₱|PHP\s?|P(?=\d))?(?P<number>\d{1,3}(?:,\d{3})+(?:\.\d+)?)"
    r"(?P<pesos>\s?(?:pesos?|PHP))?",
    re.I,
)  # 2,727,742.23, ₱953,646.02, 74,513 units: with thousands commas, so never a phone
# number, a barcode or a year
ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
).split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
SCALES = ["", " thousand", " million", " billion", " trillion"]


def in_words(number: int) -> str:
    """1234567 → "one million, two hundred thirty-four thousand, five hundred sixty-seven"."""
    if number < 20:
        return ONES[number]
    if number < 100:
        return TENS[number // 10] + (f"-{ONES[number % 10]}" if number % 10 else "")
    if number < 1000:
        rest = number % 100
        return f"{ONES[number // 100]} hundred" + (f" {in_words(rest)}" if rest else "")
    groups = []
    for scale in SCALES:
        number, group = divmod(number, 1000)
        if group:
            groups.append(in_words(group) + scale)
        if not number:
            break
    return ", ".join(reversed(groups))


def said(match: re.Match) -> str:
    whole, _, decimals = match["number"].replace(",", "").partition(".")
    words = in_words(int(whole))
    if match["peso"] or match["pesos"]:
        cents = int((decimals + "00")[:2]) if decimals else 0
        return f"{words} pesos" + (f" and {in_words(cents)} centavos" if cents else "")
    return words + (" point " + " ".join(ONES[int(d)] for d in decimals) if decimals else "")


def amounts_said(text: str) -> str:
    """How to say the big figures in `text`, for whoever speaks it; empty if there are none."""
    found = dict.fromkeys((m[0].strip(), said(m)) for m in AMOUNT.finditer(text or ""))
    if not found:
        return ""
    pairs = "; ".join(f'{written} as "{words}"' for written, words in found)
    return f"Say figures in words, never digit by digit: {pairs}."
