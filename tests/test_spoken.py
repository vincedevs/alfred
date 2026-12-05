"""Figures said in words, so GPT-Live doesn't read millions as thousands."""

from alfred.announcer import finished_note
from alfred.db import Task
from alfred.spoken import amounts_said, in_words
from alfred.tools import describe


def test_numbers_in_words():
    assert in_words(0) == "zero" and in_words(105) == "one hundred five"
    assert in_words(74_513) == "seventy-four thousand, five hundred thirteen"
    assert in_words(1_001_001) == "one million, one thousand, one"
    assert in_words(2_727_742) == (
        "two million, seven hundred twenty-seven thousand, seven hundred forty-two"
    )


def test_big_amounts_come_with_their_words_in_their_currency():
    said = amounts_said("Store A leads by ₱953,646.02: ₱3,681,388.25 vs 2,727,741.23 pesos.")
    assert (
        '"nine hundred fifty-three thousand, six hundred forty-six pesos and two centavos"' in said
    )
    assert "two million, seven hundred twenty-seven thousand, seven hundred forty-one pesos" in said
    assert '"one million, two hundred fifty thousand dollars and fifty cents"' in amounts_said(
        "$1,250,000.50"
    )
    assert '"twelve thousand euros"' in amounts_said("12,000 EUR")
    assert '"seventy-four thousand, five hundred thirteen"' in amounts_said("74,513 units")
    assert "point five" in amounts_said("12,000.5 litres")  # no currency: a plain number


def test_phone_numbers_codes_years_and_small_prices_are_left_alone():
    assert amounts_said("+63 917 555 0142, barcode 48012345678901, in 2026, at $94.06") == ""


def task(result: str) -> Task:
    return Task(7, "general", "the stock value", "done", result, 0.0, 0.0, False)


def test_task_results_carry_the_words_to_the_voice():
    found = task("Total stock value is ₱2,727,741.23.")
    assert "two million" in describe(found)["say"]
    assert "two million" in finished_note(found)
    assert "say" not in describe(task("Done."))
