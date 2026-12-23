---
name: broker-import
description: Checks live broker balances before they reach the facts file. An agent reads accounts through a read-only broker connection (such as a broker's MCP server), saves them as a small snapshot file, and this skill compares that snapshot with the balance sheet — accept, review or refuse for each account, plus a paste-ready patch for the accepted rows. Use when refreshing balances from a connected broker, after adding a broker connection, or when you suspect the facts file is missing an account. Never writes the facts file itself.
requires:
  - meta.currency
  - household.balance_sheet
  - broker_import.snapshot_files
  - broker_import.account_map
---

# Broker import

## The idea

Brokers now offer read-only connections that an agent can query. That makes
it easy to pull a fresh balance. It also makes it easy to copy a wrong one: a
paged reply that dropped positions, an account mapped to the wrong row, or an
old reading pasted over a newer one.

So the work is split in two:

1. **The agent reads and saves.** Through the broker connection, it saves what
   it read — untouched — as a snapshot file. Nothing is decided here.
2. **This skill checks and proposes.** A normal, tested script compares the
   snapshot with the facts file and says, per account, whether the new value is
   safe to accept.

The split keeps the rule every other skill follows: same input, same output.
The connection can only be used inside a chat; the check cannot depend on it.

## Step 1 — write the snapshot (agent)

Ask the broker connection for every shared account's positions, cash and total
value. Save the reply in this shape, in a private folder (for example
`inputs/investments/`), named `YYYY-MM-DD-<broker>.yml`:

```yaml
broker_snapshot:
  schema_version: 1
  broker: <broker name, same spelling as in account_map>
  source: mcp                 # mcp | csv | manual
  retrieved_at: 2026-08-29    # when the agent read it
  as_of: 2026-08-28           # the date the values are for (market close)
  currency: USD
  accounts:
    - account_ref: "4401"     # last four characters ONLY
      account_type: tax_deferred   # taxable | tax_deferred | roth | hsa | education
      cash: 400
      margin_debt: 0          # amount owed on margin, as a positive number
      total_value: 318400     # as the broker reports it (net of margin) — do not compute it
      positions:
        - { ticker: FSKAX, market_value: 205000, cost_basis: null, asset_class: us_equity }
```

Rules for the agent:

- **Copy, don't compute.** `total_value` is the broker's number. The skill
  checks that positions plus cash add up to it; computing it yourself hides the
  exact error the check exists to catch.
- **Margin.** Record what is owed as `margin_debt`. The check expects
  `cash + positions - margin_debt = total_value`. The proposed row `value` is
  the gross figure (cash plus positions), with margin proposed separately as
  `margin_debt` — the same basis the balance sheet uses.
- **Every page.** If the reply is paged, fetch all pages before saving.
- **`cost_basis: null`** when the broker does not give it. Never `0`.
- **`asset_class`** from the fund's own description, one of `cash`,
  `us_equity`, `intl_equity`, `bond`, `reit`, `equity`, `other`. Leave it out
  if unsure; the skill names it instead of guessing.
- **Last four characters only** for `account_ref`. Longer references are
  refused.
- Add the file to `broker_import.snapshot_files`, then run the skill.

## Step 2 — run the check

```bash
uv run skills/broker-import/run.py --facts inputs/facts.yml
```

The facts file says which broker account belongs to which balance-sheet row:

```yaml
broker_import:
  snapshot_files: [inputs/investments/2026-08-28-meridian.yml]
  account_map:
    - { broker: Meridian Brokerage, account_ref: "4401", balance_sheet_id: retirement-401k }
```

## The decision rule

| Verdict | When | What to do |
|---|---|---|
| **refuse** | Positions plus cash miss the total (beyond $1 or 0.1%) · wrapper mismatch (`roth` vs `taxable`) · snapshot older than the row's recorded date · mapping points at a missing row · two same-day snapshots disagree | Fix the snapshot or the mapping. Do not paste. |
| **review** | Move above 10% in one refresh · row has no `value_as_of` or `as_of` · broker shows margin the row does not record · a position has no asset class · row carries `tax_lots` this skill does not refresh | Look, then paste by hand if it is right. |
| **accept** | None of the above | Paste the patch, log the change. |

Two gaps sit outside the verdicts:

- **Unmapped** — a broker account no row claims. Either the facts file is
  missing money, or the mapping is incomplete.
- **Missing** — a mapped account in no snapshot. Closed, or not selected when
  the connection was approved.

A 10% move is sent to review, not refused. Big real moves happen; so do
transfers and wrong mappings, and one refresh cannot tell them apart.

## What it will not do

- **Write the facts file.** It prints a patch. Applying it, and recording why,
  stays with the person.
- **Guess an asset class.** Unknown is named; the holdings split is withheld.
- **Treat a missing cost basis as zero.** One unknown lot makes the account's
  basis "cannot be determined".
- **Refresh `tax_lots`.** Lot-level basis needs lot-level data; it flags that
  the lots are now older than the value.
- **Store a full account number.** References over four characters are refused.

## Closing

The weakest input is the asset-class labels: the broker reports tickers and
values, and the class was assigned by whoever wrote the snapshot. A wrong label
moves the allocation, never the total.

*Not financial, tax, or legal advice.*
