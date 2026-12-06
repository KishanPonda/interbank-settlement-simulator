
# traffic.py - generate a synthetic week of interbank transfers

import random
from datetime import timedelta

BANKS = ["Bank A", "Bank B", "Bank C", "Bank D", "Bank E", "Bank F"]

# How busy each day is compared with a normal weekday (Mon=0 ... Sun=6).
# These numbers are ASSUMPTIONS, not real bank data.
DAY_WEIGHTS = [1.0, 1.0, 1.0, 1.0, 1.0, 0.35, 0.25]

# How busy each hour of the day is (24 numbers, midnight hour first).
HOUR_WEIGHTS = [0.1, 0.1, 0.1, 0.1, 0.1, 0.1,                        # 12 am - 5 am: very quiet
                0.5, 1.0,                                            # 6 am, 7 am: waking up
                3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0,         # 8 am - 4 pm: busiest
                1.5, 1.0, 0.8, 0.6, 0.4, 0.2, 0.1]                   # 5 pm - 11 pm: winding down


def generate_transfers(week_start, n_transfers, seed=42):
    """Return a list of transfer requests for one week, sorted by time.

    week_start: a datetime at midnight on the first day of the week.
    """
    rng = random.Random(seed)   # our own dice, so the same seed gives the same week

    # Build 168 time slots (one per hour of the week) and a weight for each.
    slots = []
    weights = []
    for day in range(7):
        for hour in range(24):
            slot = week_start + timedelta(days=day, hours=hour)
            slots.append(slot)
            weights.append(DAY_WEIGHTS[slot.weekday()] * HOUR_WEIGHTS[hour])

    # Roll the weighted dice once per transfer to pick its hour.
    chosen_slots = rng.choices(slots, weights=weights, k=n_transfers)

    transfers = []
    for slot in chosen_slots:
        # A random minute and second inside the chosen hour.
        requested_at = slot + timedelta(minutes=rng.randrange(60), seconds=rng.randrange(60))

        # Pick a sender, then a different bank as the receiver.
        from_bank = rng.choice(BANKS)
        to_bank = rng.choice([b for b in BANKS if b != from_bank])

        # Amounts: many small, a few large (log-normal), capped at $100,000, at least $1.
        dollars = min(rng.lognormvariate(8.5, 1.0), 100_000)
        amount_cents = max(100, round(dollars * 100))

        transfers.append({
            "requested_at": requested_at,
            "from_bank": from_bank,
            "to_bank": to_bank,
            "amount_cents": amount_cents,
        })

    transfers.sort(key=lambda t: t["requested_at"])
    return transfers