
# test_traffic.py - automated tests for the transfer generator

from datetime import datetime, timedelta
from traffic import generate_transfers, BANKS

WEEK_START = datetime(2026, 11, 23)   # a Monday


def test_generates_requested_number_of_transfers():
    assert len(generate_transfers(WEEK_START, 200)) == 200


def test_transfers_are_sorted_by_time():
    times = [t["requested_at"] for t in generate_transfers(WEEK_START, 200)]
    assert times == sorted(times)


def test_sender_and_receiver_differ_and_are_real_banks():
    for t in generate_transfers(WEEK_START, 500):
        assert t["from_bank"] != t["to_bank"]
        assert t["from_bank"] in BANKS
        assert t["to_bank"] in BANKS


def test_amounts_are_whole_cents_within_limits():
    for t in generate_transfers(WEEK_START, 500):
        assert isinstance(t["amount_cents"], int)
        assert 100 <= t["amount_cents"] <= 10_000_000     # $1 to $100,000


def test_all_transfers_fall_inside_the_week():
    end = WEEK_START + timedelta(days=7)
    for t in generate_transfers(WEEK_START, 500):
        assert WEEK_START <= t["requested_at"] < end


def test_same_seed_gives_same_transfers():
    a = generate_transfers(WEEK_START, 100, seed=7)
    b = generate_transfers(WEEK_START, 100, seed=7)
    assert a == b


def test_different_seeds_give_different_transfers():
    a = generate_transfers(WEEK_START, 100, seed=1)
    b = generate_transfers(WEEK_START, 100, seed=2)
    assert a != b


def test_weekends_are_quieter_than_weekdays():
    transfers = generate_transfers(WEEK_START, 5000)
    weekend = sum(1 for t in transfers if t["requested_at"].weekday() >= 5)
    assert 0.03 < weekend / len(transfers) < 0.20