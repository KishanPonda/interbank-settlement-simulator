# Interbank Settlement & Liquidity Analytics Simulator

A Python and SQL simulation comparing traditional batch interbank settlement
with hypothetical 24/7 tokenized settlement across six synthetic banks.

**Status: in progress.** All data is synthetic. This is a model built from
public descriptions, not any bank's real system.

Note: Canada's Real-Time Rail began operating on November 9, 2026. This
simulator is a conceptual model of batch versus instant settlement, not a
model of any specific Canadian system.

## Progress
- [x] Step 1: SQLite ledger with six synthetic banks and accounts
- [x] Step 2: transactions table, atomic transfers, reconciliation check
- [x] Step 3: batch settlement clock (5 pm cutoff, business days only)
- [x] Step 4: pytest tests for the batch clock (8 tests)
- [x] Step 5: pending transfers and a batch run that settles them