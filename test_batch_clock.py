
# test_batch_clock.py - automated tests for the batch clock

from datetime import datetime, timedelta
from batch_clock import next_batch_time


def test_weekday_morning_settles_same_day():
    created = datetime(2026, 11, 17, 10, 0)            # Tuesday 10:00 am
    assert next_batch_time(created) == datetime(2026, 11, 17, 17, 0)


def test_after_cutoff_settles_next_business_day():
    created = datetime(2026, 11, 17, 18, 0)            # Tuesday 6:00 pm
    assert next_batch_time(created) == datetime(2026, 11, 18, 17, 0)


def test_exactly_at_cutoff_misses_the_batch():
    created = datetime(2026, 11, 17, 17, 0)            # Tuesday 5:00 pm sharp
    assert next_batch_time(created) == datetime(2026, 11, 18, 17, 0)


def test_friday_before_cutoff_settles_same_day():
    created = datetime(2026, 11, 20, 10, 0)            # Friday 10:00 am
    assert next_batch_time(created) == datetime(2026, 11, 20, 17, 0)


def test_friday_evening_settles_monday():
    created = datetime(2026, 11, 20, 18, 0)            # Friday 6:00 pm
    assert next_batch_time(created) == datetime(2026, 11, 23, 17, 0)


def test_saturday_settles_monday():
    created = datetime(2026, 11, 21, 12, 0)            # Saturday noon
    assert next_batch_time(created) == datetime(2026, 11, 23, 17, 0)


def test_sunday_settles_monday():
    created = datetime(2026, 11, 22, 9, 0)             # Sunday 9:00 am
    assert next_batch_time(created) == datetime(2026, 11, 23, 17, 0)


def test_every_hour_of_a_week_follows_the_rules():
    # Try every hour from Monday 16 Nov 00:00 for 7 days (168 requests).
    start = datetime(2026, 11, 16, 0, 0)
    for i in range(7 * 24):
        created = start + timedelta(hours=i)
        settles = next_batch_time(created)
        assert settles > created                        # never settles in the past
        assert settles.weekday() < 5                    # never on a weekend
        assert settles.hour == 17                       # always at the 5 pm batch
        assert settles - created <= timedelta(hours=72) # never waits over 3 days