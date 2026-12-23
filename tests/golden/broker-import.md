# Broker Import

**1 ready to accept · 1 to review · 1 refused · 1 unmapped · 1 missing.** Nothing has been written to the facts file.

## Proposed changes

| Row | Account | Verdict | Recorded | Snapshot | Change | % | Snapshot date |
|---|---|---|---|---|---|---|---|
| `cash-main` | Meridian Brokerage ...3315 | **refuse** | $40,000 | $39,000 | $-1,000 | -2.5% | <DATE> |
| `taxable-brokerage` | Meridian Brokerage ...7720 | **review** | $45,000 | $52,900 | $7,900 | +17.6% | <DATE> |
| `retirement-401k` | Meridian Brokerage ...4401 | **accept** | $310,000 | $318,400 | $8,400 | +2.7% | <DATE> |

## Why each account is not a clean accept

**`cash-main` — refuse**
- positions plus cash miss the reported total by 2,000.00; the snapshot is incomplete (paged or truncated) or mis-transcribed
- the row has no `value_as_of` (or `as_of`), so the snapshot cannot be shown to be newer

**`taxable-brokerage` — review**
- the row has no `value_as_of` (or `as_of`), so the snapshot cannot be shown to be newer
- value moves +17.6%, above the 10% review line — check for a transfer or a wrong mapping
- the row carries `tax_lots`, which this skill does not update; they are now older than the value
- no asset class for VXUS; holdings split withheld

## Patch for accepted rows

Paste into the matching row, record the change in your change log, then re-run your checks.

```yaml
# household.balance_sheet row `retirement-401k`  (Meridian Brokerage ...4401)
value: 318400
value_as_of: <DATE>
holdings:
  - { asset_class: bond, value: 61000 }
  - { asset_class: cash, value: 400 }
  - { asset_class: intl_equity, value: 52000 }
  - { asset_class: us_equity, value: 205000 }
```

## Holdings and cost basis (from the snapshot)

| Row | Holdings by class | Unclassified | Cost basis | Unrealized gain |
|---|---|---|---|---|
| `cash-main` | cash $39,000 | — | $0 | $0 |
| `taxable-brokerage` | withheld | VXUS | $45,873 | $6,027 |
| `retirement-401k` | bond $61,000; cash $400; intl_equity $52,000; us_equity $205,000 | — | cannot be determined | cannot be determined |

## Gaps

- **Unmapped:** Meridian Brokerage ...9902 (taxable), $12,500 — add it to `broker_import.account_map` and the balance sheet, or confirm it is deliberately excluded.
- **Missing:** Meridian Brokerage ...5150 → `education-529` is in no snapshot.

**Weakest input:** the asset-class labels. The broker reports tickers and values; the class on each position was assigned by whoever wrote the snapshot. A wrong label moves the allocation, not the total.

---

*Not financial, tax, or legal advice. Thresholds are in `lib/pf/broker_import.py` with their reasons; every figure above is derived, not restated.*
