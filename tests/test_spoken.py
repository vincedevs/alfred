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


def test_big_amounts_come_with_their_words():
    said = amounts_said("Mighty Mart leads by ₱953,646.02: ₱3,681,388.25 vs 2,727,742.23 pesos.")
    assert (
        '"nine hundred fifty-three thousand, six hundred forty-six pesos and two centavos"' in said
    )
    assert (
        '"two million, seven hundred twenty-seven thousand, seven hundred forty-two pesos and '
        in said
    )
    assert '"seventy-four thousand, five hundred thirteen"' in amounts_said("74,513 units")
    assert "point five" in amounts_said("12,000.5 litres")


def test_phone_numbers_codes_years_and_small_prices_are_left_alone():
    assert amounts_said("+63 966 895 2118, barcode 48057680271921, in 2026, at ₱94.06") == ""


def task(result: str) -> Task:
    return Task(7, "general", "the stock value", "done", result, 0.0, 0.0, False)


def test_task_results_carry_the_words_to_the_voice():
    found = task("Total stock value is ₱2,727,742.23.")
    assert "two million" in describe(found)["say"]
    assert "two million" in finished_note(found)
    assert "say" not in describe(task("Done."))
