# BLOCK 1: Create the database, six pretend banks, and their accounts
import sqlite3

# SQLite stores the whole database in one file, created if it doesn't exist.
DB_NAME = "settlement_sim.db"
conn = sqlite3.connect(DB_NAME)

# SQLite ignores foreign-key rules unless we want to switch them ON for each connection.
conn.execute("PRAGMA foreign_keys = ON")
cur = conn.cursor()

# Table 1: the banks (pretend names, so we never imply real bank data).
cur.execute("""
CREATE TABLE IF NOT EXISTS banks (
    bank_id INTEGER PRIMARY KEY,
    name    TEXT NOT NULL UNIQUE
)
""")

# Table 2: one account per bank. Money is stored as whole CENTS (integers).
# The CHECK rule makes the database itself refuse a negative balance.
cur.execute("""
CREATE TABLE IF NOT EXISTS accounts (
    account_id    INTEGER PRIMARY KEY,
    bank_id       INTEGER NOT NULL,
    balance_cents INTEGER NOT NULL CHECK (balance_cents >= 0),
    FOREIGN KEY (bank_id) REFERENCES banks(bank_id)
)
""")

# Insert six banks. OR IGNORE means rerunning won't create duplicates.
for name in ["Bank A", "Bank B", "Bank C", "Bank D", "Bank E", "Bank F"]:
    cur.execute("INSERT OR IGNORE INTO banks (name) VALUES (?)", (name,))

# Give every bank that has no account one, starting at $1,000,000.00.
OPENING_BALANCE_CENTS = 1_000_000 * 100
cur.execute("""
INSERT INTO accounts (bank_id, balance_cents)
SELECT bank_id, ? FROM banks
WHERE bank_id NOT IN (SELECT bank_id FROM accounts)
""", (OPENING_BALANCE_CENTS,))

conn.commit()

# Reading it back to check it worked.
cur.execute("""
SELECT b.name, a.balance_cents / 100.0
FROM accounts a JOIN banks b ON b.bank_id = a.bank_id
""")
for name, balance in cur.fetchall():
    print(f"{name}: ${balance:,.2f}")

conn.close()


# BLOCK 2: Add a transactions table and a safe transfer function

from datetime import datetime

# Open a fresh connection (Block 1 closed its own).
conn = sqlite3.connect(DB_NAME)
conn.execute("PRAGMA foreign_keys = ON")

# Table 3: every transfer between two accounts is logged here.
# created_at = when the transfer was requested.
# settled_at = when the money actually moved (we will use the gap later).

conn.execute("""
CREATE TABLE IF NOT EXISTS transactions (
    txn_id          INTEGER PRIMARY KEY,
    from_account_id INTEGER NOT NULL,
    to_account_id   INTEGER NOT NULL,
    amount_cents    INTEGER NOT NULL CHECK (amount_cents > 0),
    created_at      TEXT NOT NULL,
    settled_at      TEXT,
    status          TEXT NOT NULL CHECK (status IN ('pending', 'settled')),
    CHECK (from_account_id <> to_account_id),
    FOREIGN KEY (from_account_id) REFERENCES accounts(account_id),
    FOREIGN KEY (to_account_id)   REFERENCES accounts(account_id)
)
""")
conn.commit()


def get_account_id(conn, bank_name):
    """Look up a bank's account id from the bank's name."""
    row = conn.execute("""
        SELECT a.account_id FROM accounts a
        JOIN banks b ON b.bank_id = a.bank_id
        WHERE b.name = ?
    """, (bank_name,)).fetchone()
    return row[0]


def instant_transfer(conn, from_bank, to_bank, amount_cents, when):
    """Move money between two banks and log it, all-or-nothing."""
    from_id = get_account_id(conn, from_bank)
    to_id = get_account_id(conn, to_bank)

    # "with conn" makes the three steps below ONE unit of work:
    # if all succeed, it saves; if any fails, it undoes all of them.

    with conn:
        conn.execute(
            "UPDATE accounts SET balance_cents = balance_cents - ? WHERE account_id = ?",
            (amount_cents, from_id))
        conn.execute(
            "UPDATE accounts SET balance_cents = balance_cents + ? WHERE account_id = ?",
            (amount_cents, to_id))
        conn.execute("""
            INSERT INTO transactions
                (from_account_id, to_account_id, amount_cents, created_at, settled_at, status)
            VALUES (?, ?, ?, ?, ?, 'settled')
        """, (from_id, to_id, amount_cents, when, when))


# Trying it out
now = datetime.now().isoformat(timespec="seconds")

# 1) A normal transfer: Bank A sends $2,500.00 to Bank B.
instant_transfer(conn, "Bank A", "Bank B", 250_000, now)
print("Transfer 1 settled: Bank A -> Bank B, $2,500.00")

# 2) A transfer that should FAIL: Bank C tries to send $5,000,000 but only has $1,000,000.
try:
    instant_transfer(conn, "Bank C", "Bank D", 500_000_000, now)
except sqlite3.IntegrityError as err:
    print("Transfer 2 rejected:", err)

# 3) Show every balance, then run a reconciliation check.
rows = conn.execute("""
    SELECT b.name, a.balance_cents
    FROM accounts a JOIN banks b ON b.bank_id = a.bank_id
    ORDER BY b.name
""").fetchall()

total_cents = 0
for name, cents in rows:
    print(f"{name}: ${cents / 100:,.2f}")
    total_cents += cents

print(f"Total across all banks: ${total_cents / 100:,.2f}")
print("Reconciliation OK:", total_cents == 6 * OPENING_BALANCE_CENTS)

txn_count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
print("Transactions recorded:", txn_count)

conn.close()

# BLOCK 3: The batch clock - when does a traditional transfer settle?

from datetime import datetime
from batch_clock import next_batch_time   # the function now lives in batch_clock.py

# --- Try it on four example requests ---
examples = [
    ("Tuesday 10:00 am",  datetime(2026, 11, 17, 10, 0)),
    ("Tuesday 6:00 pm",   datetime(2026, 11, 17, 18, 0)),
    ("Friday 6:00 pm",    datetime(2026, 11, 20, 18, 0)),
    ("Saturday 12:00 pm", datetime(2026, 11, 21, 12, 0)),
]

for label, created in examples:
    settles = next_batch_time(created)
    hours = (settles - created).total_seconds() / 3600
    print(f"{label:<18} -> settles {settles:%a %Y-%m-%d %H:%M}  ({hours:.0f} hours)")



# BLOCK 4: Batch transfers - pending first, settled at the batch

conn = sqlite3.connect(DB_NAME)
conn.execute("PRAGMA foreign_keys = ON")


def batch_transfer(conn, from_bank, to_bank, amount_cents, requested_at):
    """Record a transfer request as PENDING. No money moves yet."""
    from_id = get_account_id(conn, from_bank)
    to_id = get_account_id(conn, to_bank)
    with conn:
        conn.execute("""
            INSERT INTO transactions
                (from_account_id, to_account_id, amount_cents, created_at, settled_at, status)
            VALUES (?, ?, ?, ?, NULL, 'pending')
        """, (from_id, to_id, amount_cents, requested_at.isoformat(timespec="seconds")))


def run_batch(conn, current_time):
    """Settle every pending transfer whose batch time has arrived."""
    pending = conn.execute("""
        SELECT txn_id, from_account_id, to_account_id, amount_cents, created_at
        FROM transactions WHERE status = 'pending'
        ORDER BY txn_id
    """).fetchall()

    settled_count = 0
    for txn_id, from_id, to_id, amount_cents, created_at in pending:
        # Ask the batch clock when this transfer is due to settle.
        scheduled = next_batch_time(datetime.fromisoformat(created_at))
        if scheduled > current_time:
            continue   # its batch hasn't run yet, so it stays pending

        try:
            with conn:   # all-or-nothing, same safety as Block 2
                conn.execute(
                    "UPDATE accounts SET balance_cents = balance_cents - ? WHERE account_id = ?",
                    (amount_cents, from_id))
                conn.execute(
                    "UPDATE accounts SET balance_cents = balance_cents + ? WHERE account_id = ?",
                    (amount_cents, to_id))
                conn.execute(
                    "UPDATE transactions SET status = 'settled', settled_at = ? WHERE txn_id = ?",
                    (scheduled.isoformat(timespec="seconds"), txn_id))
            settled_count += 1
        except sqlite3.IntegrityError as err:
            # For now a failed settlement stays pending; a later step adds a 'failed' status.
            print(f"  Transfer {txn_id} could not settle: {err}")
    return settled_count


def show_status(conn, label):
    """Print the pending count, every balance, and the reconciliation check."""
    print(f"--- {label} ---")
    pending = conn.execute(
        "SELECT COUNT(*) FROM transactions WHERE status = 'pending'").fetchone()[0]
    print("Pending transfers:", pending)
    rows = conn.execute("""
        SELECT b.name, a.balance_cents
        FROM accounts a JOIN banks b ON b.bank_id = a.bank_id
        ORDER BY b.name
    """).fetchall()
    total = 0
    for name, cents in rows:
        print(f"{name}: ${cents / 100:,.2f}")
        total += cents
    print(f"Total: ${total / 100:,.2f} | Reconciliation OK:",
          total == 6 * OPENING_BALANCE_CENTS)


# --- Demo: a weekend of waiting ---
# Two requests: Friday 6:00 pm ($1,000.00) and Saturday noon ($2,000.00).
batch_transfer(conn, "Bank A", "Bank B", 100_000, datetime(2026, 11, 20, 18, 0))
batch_transfer(conn, "Bank C", "Bank D", 200_000, datetime(2026, 11, 21, 12, 0))
show_status(conn, "After two requests (nothing has moved yet)")

# Run the batch on Sunday noon: no business-day batch has happened.
settled = run_batch(conn, datetime(2026, 11, 22, 12, 0))
print(f"Sunday noon batch run: {settled} transfers settled")

# Monday: a third request at 10:00 am ($500.00), then the 5:00 pm batch runs.
batch_transfer(conn, "Bank E", "Bank F", 50_000, datetime(2026, 11, 23, 10, 0))
settled = run_batch(conn, datetime(2026, 11, 23, 17, 0))
print(f"Monday 5:00 pm batch run: {settled} transfers settled")
show_status(conn, "After Monday's batch")

# How long did each batch transfer wait?
print("Delays for batch transfers:")
rows = conn.execute("""
    SELECT created_at, settled_at FROM transactions
    WHERE status = 'settled' AND created_at <> settled_at
    ORDER BY txn_id
""").fetchall()
for created, settled_at in rows:
    hours = (datetime.fromisoformat(settled_at) - datetime.fromisoformat(created)).total_seconds() / 3600
    print(f"{created} -> {settled_at} ({hours:.0f} hours)")

conn.close()


# BLOCK 5: Generate a synthetic week of transfers and summarize it

from collections import Counter
from traffic import generate_transfers

week_start = datetime(2026, 11, 23)   # Monday at midnight
transfers = generate_transfers(week_start, n_transfers=500, seed=42)

print("Transfers generated:", len(transfers))
print("First 3:")
for t in transfers[:3]:
    print(f"  {t['requested_at']:%a %H:%M}  {t['from_bank']} -> {t['to_bank']}  ${t['amount_cents'] / 100:,.2f}")

# How many transfers per day?
by_day = Counter(t["requested_at"].strftime("%a") for t in transfers)
print("By day:", {d: by_day[d] for d in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]})

# What share were requested during business hours (8 am to 5 pm)?
busy = sum(1 for t in transfers if 8 <= t["requested_at"].hour < 17)
print(f"Requested between 8 am and 5 pm: {busy / len(transfers):.0%}")

total = sum(t["amount_cents"] for t in transfers)
print(f"Total value: ${total / 100:,.2f}")