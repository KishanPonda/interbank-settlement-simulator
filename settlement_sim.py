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