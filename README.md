# Interbank Settlement & Liquidity Analytics Simulator

A Python and SQL simulation comparing traditional batch interbank settlement
with hypothetical 24/7 tokenized settlement across six synthetic banks.

**Status: in progress.** All data is synthetic. This is a model built from
public descriptions, not any bank's real system.

## Progress
- [x] Step 1: SQLite ledger with six synthetic banks and accounts
- [x] Step 2: transactions table, atomic transfers, reconciliation check
- [x] Step 3: batch settlement clock (5 pm cutoff, business days only)