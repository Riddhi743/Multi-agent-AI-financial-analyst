import sqlite3

import pytest

from analyst.safety import with_retries

NO_SLEEP = lambda s: None


def make_flaky(fail_times, error):
    calls = {"n": 0}

    def fn():
        calls["n"] += 1
        if calls["n"] <= fail_times:
            raise error
        return "ok"

    return fn, calls


def test_recovers_after_transient_failures():
    fn, calls = make_flaky(2, sqlite3.OperationalError("database is locked"))
    assert with_retries(fn, sleep=NO_SLEEP) == "ok"
    assert calls["n"] == 3


def test_gives_up_after_three_attempts():
    fn, calls = make_flaky(99, sqlite3.OperationalError("database is locked"))
    with pytest.raises(sqlite3.OperationalError):
        with_retries(fn, sleep=NO_SLEEP)
    assert calls["n"] == 3


def test_cap_cannot_be_raised_above_three():
    fn, calls = make_flaky(99, sqlite3.OperationalError("database is busy"))
    with pytest.raises(sqlite3.OperationalError):
        with_retries(fn, max_attempts=10, sleep=NO_SLEEP)
    assert calls["n"] == 3


def test_non_transient_error_is_not_retried():
    fn, calls = make_flaky(99, ValueError("bad input"))
    with pytest.raises(ValueError):
        with_retries(fn, sleep=NO_SLEEP)
    assert calls["n"] == 1