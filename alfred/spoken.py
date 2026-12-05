"""Figures as they're said. GPT-Live reads a long figure ("1,234,567.89") in pieces, so a
listener can hear thousands where there are millions; given the words, it says them right."""

import re

# Each currency: how it's written before or after a figure, and its units in words
CURRENCIES = [
    (r"₱|PHP|pesos?", "pesos", "centavos"),
    (r"\$|USD|dollars?", "dollars", "cents"),
    (r"€|EUR|euros?", "euros", "cents"),
    (r"£|GBP|pounds?", "pounds", "pence"),
    (r"¥|JPY|yen", "yen", ""),
    (r"₹|INR|rupees?", "rupees", "paise"),
]
MONEY = "|".join(f"(?:{written})" for written, _, _ in CURRENCIES)
AMOUNT = re.compile(
    rf"(?P<before>(?:{MONEY})\s?)?(?P<number>\d{{1,3}}(?:,\d{{3}})+(?:\.\d+)?)"
    rf"(?P<after>\s?(?:{MONEY})\b)?",
    re.I,
)  # figures with thousands commas only, so never a phone number, a code or a year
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


def currency(written: str) -> tuple[str, str] | None:
    """A currency as written ("₱", "USD", "dollars") as its units in words."""
    for pattern, units, cents in CURRENCIES:
        if written and re.fullmatch(pattern, written.strip(), re.I):
            return units, cents
    return None


def said(match: re.Match) -> str:
    whole, _, decimals = match["number"].replace(",", "").partition(".")
    words = in_words(int(whole))
    money = currency(match["before"] or "") or currency(match["after"] or "")
    if money:
        units, cents_name = money
        cents = int((decimals + "00")[:2]) if decimals else 0
        return f"{words} {units}" + (
            f" and {in_words(cents)} {cents_name}" if cents and cents_name else ""
        )
    return words + (" point " + " ".join(ONES[int(d)] for d in decimals) if decimals else "")


def amounts_said(text: str) -> str:
    """How to say the long figures in `text`, for whoever speaks it; empty if there are none."""
    found = dict.fromkeys((m[0].strip(), said(m)) for m in AMOUNT.finditer(text or ""))
    if not found:
        return ""
    pairs = "; ".join(f'{written} as "{words}"' for written, words in found)
    return f"Say figures in words, never digit by digit: {pairs}."
