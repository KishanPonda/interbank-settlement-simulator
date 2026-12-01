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

# ============================================================
# BLOCK 3: The batch clock - when does a traditional transfer settle?
# ============================================================
from datetime import datetime, timedelta

BATCH_HOUR = 17   # the daily batch runs at 5:00 pm (our assumption)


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
