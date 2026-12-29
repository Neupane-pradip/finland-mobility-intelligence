from datetime import date, timezone

import pytest

from fmi import dates
from fmi.dates import resolve_run_date, run_date_from_widgets

# A fixed "today" so the tests give the same answer on any day.
TODAY = date(2026, 12, 15)


def test_empty_means_yesterday():
    assert resolve_run_date("", TODAY) == "2026-12-14"


def test_spaces_are_ignored():
    # The real bug: " 2026-12-14" reached the API and got 400 Bad Request.
    assert resolve_run_date(" 2026-12-14 ", TODAY) == "2026-12-14"


def test_only_spaces_means_yesterday():
    assert resolve_run_date("   ", TODAY) == "2026-12-14"


def test_yesterday_across_new_year():
    assert resolve_run_date("", date(2027, 1, 1)) == "2026-12-31"


def test_bad_date_fails():
    # Better to fail here with a clear error than to get a 400 from the API later.
    with pytest.raises(ValueError):
        resolve_run_date("2026-13-01", TODAY)

def test_days_back_2_means_day_before_yesterday():
    # The lookback run reloads the day before yesterday, once late arrival times are in.
    assert resolve_run_date("", TODAY, days_back=2) == "2026-12-13"


def test_days_back_ignored_when_date_given():
    # An explicit date always wins, so backfill and manual reruns stay exact.
    assert resolve_run_date("2026-12-01", TODAY, days_back=2) == "2026-12-01"


def test_days_back_below_1_fails():
    # 0 would load today, which hasn't finished yet.
    with pytest.raises(ValueError):
        resolve_run_date("", TODAY, days_back=0)


# Stand-in for Databricks widgets: text() sets a default, a job parameter overrides it.
class FakeWidgets:
    def __init__(self, **job_params):
        self.values = job_params

    def text(self, name, default):
        self.values.setdefault(name, default)

    def get(self, name):
        return self.values[name]


class FakeDbutils:
    def __init__(self, **job_params):
        self.widgets = FakeWidgets(**job_params)


def test_widgets_decide_the_run_date(monkeypatch):
    # Windows has no time zone list, so the test swaps in UTC and checks which zone was asked for.
    zones = []
    monkeypatch.setattr(dates, "ZoneInfo", lambda name: zones.append(name) or timezone.utc)

    # A date typed in the widget is used, and "today" is taken from Helsinki.
    assert run_date_from_widgets(FakeDbutils(run_date="2026-12-01")) == "2026-12-01"
    assert zones == ["Europe/Helsinki"]

    # The lookback job's days_back=2 gives the day before the normal run.
    normal = date.fromisoformat(run_date_from_widgets(FakeDbutils()))
    lookback = date.fromisoformat(run_date_from_widgets(FakeDbutils(days_back="2")))
    assert (normal - lookback).days == 1
