# batch_clock.py - when does a traditional (batch) transfer settle?

from datetime import timedelta

BATCH_HOUR = 17   # the daily batch runs at 5:00 pm (my assumption)


def next_batch_time(created_at):
    """Return the moment a transfer requested at `created_at` would settle."""
    # Start with today's batch time (5:00 pm on the day of the request).
    candidate = created_at.replace(hour=BATCH_HOUR, minute=0, second=0, microsecond=0)

    # If the request came at or after the cutoff, it missed today's batch.
    if created_at >= candidate:
        candidate += timedelta(days=1)

    # Batches only run on business days. weekday(): Mon=0 ... Sat=5, Sun=6.
    while candidate.weekday() >= 5:
        candidate += timedelta(days=1)

    return candidate