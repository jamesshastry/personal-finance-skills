#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Render proposed balance-sheet changes from broker snapshots, with verdicts."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from pf import cli, facts as F, broker_import as M  # noqa: E402

REQUIRED = [
    "meta.currency",
    "household.balance_sheet",
    "broker_import.snapshot_files",
    "broker_import.account_map",
]
m = cli.money


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x:+.1%}"


def build(data: dict, w: cli.Writer) -> None:
    paths = F._dig(data, "broker_import.snapshot_files") or []
    accounts, notes = M.load_all(paths, F._dig(data, "meta.currency"))
    r = M.review_import(
        F._dig(data, "household.balance_sheet") or [],
        F._dig(data, "broker_import.account_map") or [],
        accounts, conflicts=notes)

    w(f"**{r.count(M.ACCEPT)} ready to accept · {r.count(M.REVIEW)} to review · "
      f"{r.count(M.REFUSE)} refused · {len(r.unmapped)} unmapped · "
      f"{len(r.missing)} missing.** Nothing has been written to the facts file.")
    w()

    w("## Proposed changes")
    w()
    if r.proposals:
        w.table(
            ["Row", "Account", "Verdict", "Recorded", "Snapshot", "Change", "%",
             "Snapshot date"],
            [[f"`{p.row_id}`", f"{p.broker} ...{p.account_ref}",
              f"**{p.verdict}**", m(p.current_value), m(p.proposed_value),
              m(p.change), _pct(p.change_fraction), p.as_of.isoformat()]
             for p in r.proposals])
    else:
        w("No mapped account appears in any snapshot.")

    flagged = [p for p in r.proposals if p.reasons]
    if flagged:
        w()
        w("## Why each account is not a clean accept")
        for p in flagged:
            w()
            w(f"**`{p.row_id}` — {p.verdict}**")
            for reason in p.reasons:
                w(f"- {reason}")

    accept = [p for p in r.proposals if p.verdict == M.ACCEPT]
    w()
    w("## Patch for accepted rows")
    w()
    if accept:
        w("Paste into the matching row, record the change in your change log, "
          "then re-run your checks.")
        w()
        w("```yaml")
        for i, p in enumerate(accept):
            if i:
                w()
            for line in M.patch_lines(p):
                w(line)
        w("```")
    else:
        w("None. Resolve the review and refuse items first.")

    w()
    w("## Holdings and cost basis (from the snapshot)")
    w()
    w.table(
        ["Row", "Holdings by class", "Unclassified", "Cost basis",
         "Unrealized gain"],
        [[f"`{p.row_id}`",
          "; ".join(f"{k} {m(v)}" for k, v in p.holdings.items())
          if p.holdings else "withheld",
          ", ".join(sorted(p.unclassified)) or "—",
          m(p.cost_basis) if p.cost_basis is not None else "cannot be determined",
          m(p.unrealized_gain) if p.unrealized_gain is not None
          else "cannot be determined"]
         for p in r.proposals])

    if r.unmapped or r.missing or r.findings:
        w()
        w("## Gaps")
        w()
        for a in r.unmapped:
            w(f"- **Unmapped:** {a.broker} ...{a.account_ref} "
              f"({a.account_type or 'type unknown'}), {m(a.total_value)} — "
              "add it to `broker_import.account_map` and the balance sheet, or "
              "confirm it is deliberately excluded.")
        for miss in r.missing:
            w(f"- **Missing:** {miss.get('broker')} ...{miss.get('account_ref')} "
              f"→ `{miss.get('balance_sheet_id')}` is in no snapshot.")
        for f in r.findings:
            w(f"- {f}")

    w()
    w("**Weakest input:** the asset-class labels. The broker reports tickers and "
      "values; the class on each position was assigned by whoever wrote the "
      "snapshot. A wrong label moves the allocation, not the total.")
    cli.disclaimer(w, "lib/pf/broker_import.py")


if __name__ == "__main__":
    raise SystemExit(cli.run(title="Broker Import", required=REQUIRED, build=build))
