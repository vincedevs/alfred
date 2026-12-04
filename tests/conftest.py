"""Shared by every test."""

import pytest

from alfred import library


@pytest.fixture(autouse=True)
def any_free_space(monkeypatch):
    """The tests' files go to the system's temporary folder, which may be small (a 4 GB
    RAM disk on a Pi): the library's free-space margin is for Alfred's real card, so the
    tests don't depend on the machine they run on. test_caps_and_space_are_kept sets it."""
    monkeypatch.setattr(library, "KEEP_FREE_GB", 0)
