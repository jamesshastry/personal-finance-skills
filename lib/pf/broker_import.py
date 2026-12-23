"""Broker snapshot -> proposed facts-file changes, checked before anything is written.

The one idea: **a live broker reading is only safe to copy into the facts file
after it has been reconciled, matched to the right row, and compared with what
was there before.** Brokers now expose read-only connections (MCP servers) that
an agent can query. The agent saves what it read as a small snapshot file. This
module turns that snapshot into a proposal: which balance-sheet rows change,
by how much, and whether each change is safe to accept as-is.

Every account gets one verdict:

- ``accept`` — reconciled, mapped, newer than the recorded value, and a normal
  size of move. The proposed patch can be pasted.
- ``review`` — nothing is provably wrong, but a person should look first: a
  large move, an unknown record date, or holdings that cannot be classified.
- ``refuse`` — something is provably wrong: the positions do not add up, the
  wrapper does not match, the snapshot is older than the recorded value, or
  the mapping points at a row that does not exist.

Two account-level gaps are reported apart from the verdicts: a broker account
with no mapping (money the facts file does not know about), and a mapped
account absent from every snapshot (closed, or not shared at sign-in).

What it refuses to do:

- **Write the facts file.** Skills read facts; they never change them. The
  output is a patch for a person (or agent, with the person's approval) to
  apply, then log.
- **Infer an asset class.** Classes are carried from the snapshot. A position
  without one is named, and the holdings split is withheld rather than guessed.
- **Treat a missing cost basis as zero.** One unknown lot makes the account's
  total basis unknown.
- **Accept a full account number.** References longer than
  ``ACCOUNT_REF_MAX_CHARS`` are refused, so a snapshot file never becomes the
  place a full number leaks from.

Basis: nominal, in ``meta.currency``, as of the snapshot's ``as_of`` date.
Never reads the clock.
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import facts as F

#: Snapshot files carry their own version so a format change fails loudly
#: instead of being half-read.
SNAPSHOT_SCHEMA_VERSION = 1

#: Absolute floor for "the positions add up". Brokers round each position to
#: the cent and some round the account total to the dollar.
RECONCILE_TOLERANCE_ABS = 1.0

#: Relative allowance on top of the floor. Covers per-position rounding on a
#: large account without hiding a missing position: the smallest real holding
#: is almost always far above 0.1% of the account.
RECONCILE_TOLERANCE_REL = 0.001

#: A move larger than this fraction of the recorded value, in one refresh, is
#: more often a transfer, a wrong mapping, or a missing account than market
#: movement. It is sent to review, not refused: big real moves happen.
REVIEW_CHANGE_FRACTION = 0.10

#: Longest account reference accepted. Four characters is the convention used
#: on statements; anything longer is treated as a full account number.
ACCOUNT_REF_MAX_CHARS = 4

#: Asset classes the rest of the library understands (SCHEMA.md `portfolio`).
#: Anything else is unclassified, not "other".
KNOWN_ASSET_CLASSES = frozenset(
    {"cash", "equity", "bond", "other", "us_equity", "intl_equity", "reit"})

ACCEPT = "accept"
REVIEW = "review"
REFUSE = "refuse"
VERDICT_ORDER = {REFUSE: 0, REVIEW: 1, ACCEPT: 2}


class SnapshotError(Exception):
    """A snapshot file cannot be used at all."""


@dataclass(frozen=True)
class Position:
    ticker: str
    market_value: float
    cost_basis: float | None
    asset_class: str | None


@dataclass(frozen=True)
class SnapshotAccount:
    broker: str
    account_ref: str
    account_type: str | None
    cash: float
    total_value: float
    margin_debt: float
    positions: tuple[Position, ...]

    @property
    def gross_value(self) -> float:
        """Cash plus positions, before margin debt — the basis a balance-sheet
        row's `value` uses, with any margin recorded separately."""
        return self.cash + sum(p.market_value for p in self.positions)
    as_of: _dt.date
    source_file: str


@dataclass
class Proposal:
    """One balance-sheet row and the broker account(s) that feed it."""

    broker: str
    account_ref: str
    row_id: str
    verdict: str
    current_value: float | None
    proposed_value: float
    as_of: _dt.date
    recorded_as_of: _dt.date | None
    holdings: dict[str, float] | None
    unclassified: list[str] = field(default_factory=list)
    cost_basis: float | None = None
    positions_value: float = 0.0
    margin_debt: float = 0.0
    row_uses_holdings: bool = False
    date_key: str = "value_as_of"
    reasons: list[str] = field(default_factory=list)

    @property
    def change(self) -> float | None:
        if self.current_value is None:
            return None
        return self.proposed_value - self.current_value

    @property
    def change_fraction(self) -> float | None:
        if not self.current_value:
            return None
        return (self.proposed_value - self.current_value) / self.current_value

    @property
    def unrealized_gain(self) -> float | None:
        """Positions minus their basis. Uses positions, not the reported total,
        so a reconcile gap is never mistaken for gain."""
        if self.cost_basis is None:
            return None
        return round(self.positions_value - self.cost_basis, 2)


@dataclass
class ImportReview:
    proposals: list[Proposal] = field(default_factory=list)
    unmapped: list[SnapshotAccount] = field(default_factory=list)
    missing: list[dict[str, Any]] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)

    def count(self, verdict: str) -> int:
        return sum(1 for p in self.proposals if p.verdict == verdict)


# ── loading ────────────────────────────────────────────────────────────────


def parse_snapshot(raw: Any, *, source: str = "<snapshot>") -> list[SnapshotAccount]:
    """Validate a parsed snapshot mapping. Pure; used directly by tests."""
    snap = raw.get("broker_snapshot") if isinstance(raw, dict) else None
    if not isinstance(snap, dict):
        raise SnapshotError(f"{source}: no top-level `broker_snapshot` mapping.")
    if snap.get("schema_version") != SNAPSHOT_SCHEMA_VERSION:
        raise SnapshotError(
            f"{source}: schema_version {snap.get('schema_version')!r}; "
            f"this library reads {SNAPSHOT_SCHEMA_VERSION}.")
    broker = snap.get("broker")
    as_of = F._as_date(snap.get("as_of"))
    if not broker or as_of is None:
        raise SnapshotError(f"{source}: `broker` and `as_of` are required.")

    out: list[SnapshotAccount] = []
    seen: set[str] = set()
    for acct in snap.get("accounts") or []:
        ref = str(acct.get("account_ref") or "")
        if not ref:
            raise SnapshotError(f"{source}: an account has no `account_ref`.")
        if len(ref) > ACCOUNT_REF_MAX_CHARS:
            raise SnapshotError(
                f"{source}: account_ref {'*' * len(ref)} is longer than "
                f"{ACCOUNT_REF_MAX_CHARS} characters. Store only the last "
                f"{ACCOUNT_REF_MAX_CHARS}; a full account number does not "
                "belong in a snapshot file.")
        if ref in seen:
            raise SnapshotError(f"{source}: account ...{ref} appears twice.")
        seen.add(ref)
        if acct.get("total_value") is None:
            raise SnapshotError(f"{source}: account ...{ref} has no total_value.")
        positions = tuple(
            Position(
                ticker=str(pos.get("ticker") or "?"),
                market_value=float(pos.get("market_value") or 0.0),
                cost_basis=(None if pos.get("cost_basis") is None
                            else float(pos["cost_basis"])),
                asset_class=pos.get("asset_class"),
            )
            for pos in acct.get("positions") or [])
        out.append(SnapshotAccount(
            broker=str(broker), account_ref=ref,
            account_type=acct.get("account_type"),
            cash=float(acct.get("cash") or 0.0),
            total_value=float(acct["total_value"]),
            margin_debt=abs(float(acct.get("margin_debt") or 0.0)),
            positions=positions, as_of=as_of, source_file=source))
    return out


def snapshot_currency(raw: Any) -> str | None:
    snap = raw.get("broker_snapshot") if isinstance(raw, dict) else None
    return snap.get("currency") if isinstance(snap, dict) else None


def load_all(paths: list[str | Path], currency: str | None) -> tuple[list[SnapshotAccount], list[str]]:
    """Load every snapshot. A file that cannot be used is skipped and named.

    A currency mismatch skips the whole file: adding a value in one currency to
    a facts file kept in another is a silent error of exactly the FX rate.
    """
    accounts: list[SnapshotAccount] = []
    notes: list[str] = []
    for path in paths:
        try:
            import yaml  # noqa: PLC0415
            raw = yaml.load(Path(path).read_text(encoding="utf-8"),  # noqa: S506
                            Loader=F._strict_yaml_loader())
            snap_ccy = snapshot_currency(raw)
            if currency and snap_ccy != currency:
                notes.append(f"{path}: skipped — currency {snap_ccy!r} does not "
                             f"match the facts file's {currency!r}.")
                continue
            accounts.extend(parse_snapshot(raw, source=str(path)))
        except (OSError, SnapshotError, yaml.YAMLError) as exc:
            notes.append(f"{path}: skipped — {exc}")
    return accounts, notes


# ── the review ─────────────────────────────────────────────────────────────


Key = tuple[str, str]


def _latest(accounts: list[SnapshotAccount]) -> tuple[dict[Key, SnapshotAccount], set[Key], list[str]]:
    """Newest reading per (broker, ref). Same date, different totals -> conflict."""
    best: dict[Key, SnapshotAccount] = {}
    conflicted: set[Key] = set()
    conflicts: list[str] = []
    for a in accounts:
        key = (a.broker.lower(), a.account_ref)
        prev = best.get(key)
        if prev is None or a.as_of > prev.as_of:
            best[key] = a
        elif a.as_of == prev.as_of and abs(a.total_value - prev.total_value) > RECONCILE_TOLERANCE_ABS:
            conflicted.add(key)
            conflicts.append(
                f"{a.broker} ...{a.account_ref}: two snapshots dated {a.as_of} "
                f"disagree ({prev.source_file} vs {a.source_file}).")
    return best, conflicted, conflicts


def _reconciles(a: SnapshotAccount) -> tuple[bool, float]:
    gap = a.total_value - (a.gross_value - a.margin_debt)
    allowed = max(RECONCILE_TOLERANCE_ABS, RECONCILE_TOLERANCE_REL * abs(a.total_value))
    return abs(gap) <= allowed, gap


def _holdings(a: SnapshotAccount) -> tuple[dict[str, float] | None, list[str]]:
    unclassified = [p.ticker for p in a.positions
                    if p.asset_class not in KNOWN_ASSET_CLASSES]
    if unclassified:
        return None, unclassified
    split: dict[str, float] = {}
    if a.cash:
        split["cash"] = a.cash
    for p in a.positions:
        split[p.asset_class] = split.get(p.asset_class, 0.0) + p.market_value
    return {k: round(v, 2) for k, v in sorted(split.items())}, []


def _recorded_date(row: dict[str, Any]) -> _dt.date | None:
    """`value_as_of` if present, else the row's general `as_of`."""
    return F._as_date(row.get("value_as_of", row.get("as_of")))


def _date_key(row: dict[str, Any] | None) -> str:
    """Write the date back under the key the row already uses."""
    if row and "value_as_of" not in row and "as_of" in row:
        return "as_of"
    return "value_as_of"


def _cost_basis(a: SnapshotAccount) -> float | None:
    if any(p.cost_basis is None for p in a.positions):
        return None
    return round(sum(p.cost_basis for p in a.positions), 2)


def review_import(
    balance_sheet: list[dict[str, Any]],
    account_map: list[dict[str, Any]],
    accounts: list[SnapshotAccount],
    *,
    conflicts: list[str] | None = None,
) -> ImportReview:
    """Compare snapshot accounts with the balance sheet through the mapping."""
    r = ImportReview()
    latest, conflicted, dup_conflicts = _latest(accounts)
    conflict_notes = list(conflicts or []) + dup_conflicts
    rows: dict[str, dict[str, Any]] = {}
    for row in balance_sheet:
        key = row.get("id") or row.get("name")
        if key:
            rows[str(key)] = row

    # Several broker accounts may feed one row (real facts files often keep
    # one line per broker). Group the mapping by row and judge each row once.
    mapped_keys: set[Key] = set()
    by_row: dict[str, list[tuple[Key, dict[str, Any]]]] = {}
    for m in account_map:
        key = (str(m.get("broker", "")).lower(), str(m.get("account_ref", "")))
        mapped_keys.add(key)
        by_row.setdefault(str(m.get("balance_sheet_id") or ""), []).append((key, m))

    for row_id, entries in by_row.items():
        snaps = [latest[k] for k, _ in entries if k in latest]
        absent = [m for k, m in entries if k not in latest]
        r.missing.extend(absent)
        if not snaps:
            continue
        row = rows.get(row_id)
        parts = [_holdings(a) for a in snaps]
        unclassified = sorted({t for _, u in parts for t in u})
        holdings: dict[str, float] | None = None
        if all(h is not None for h, _ in parts):
            holdings = {}
            for h, _ in parts:
                for cls, val in h.items():
                    holdings[cls] = round(holdings.get(cls, 0.0) + val, 2)
            holdings = dict(sorted(holdings.items()))
        bases = [_cost_basis(a) for a in snaps]
        brokers = sorted({a.broker for a in snaps})
        p = Proposal(
            broker=" + ".join(brokers),
            account_ref=" + ...".join(a.account_ref for a in snaps),
            row_id=row_id, verdict=ACCEPT,
            current_value=None if row is None else row.get("value"),
            proposed_value=round(sum(a.gross_value for a in snaps), 2),
            #: The oldest reading dates the sum: a total is only as fresh as
            #: its stalest part.
            as_of=min(a.as_of for a in snaps),
            recorded_as_of=None if row is None else _recorded_date(row),
            holdings=holdings, unclassified=unclassified,
            cost_basis=None if any(b is None for b in bases) else round(sum(bases), 2),
            positions_value=sum(x.market_value for a in snaps for x in a.positions),
            margin_debt=sum(a.margin_debt for a in snaps),
            date_key=_date_key(row),
            row_uses_holdings=bool(row and row.get("holdings")))

        refuse: list[str] = []
        review: list[str] = []
        if row is None:
            refuse.append(f"mapping points at balance-sheet row `{row_id}`, "
                          "which does not exist")
        if absent:
            refuse.append(f"only {len(snaps)} of the {len(entries)} accounts that "
                          "feed this row are in a snapshot; a partial total "
                          "would understate it")
        for a in snaps:
            tag = f"...{a.account_ref}: " if len(snaps) > 1 else ""
            if (a.broker.lower(), a.account_ref) in conflicted:
                refuse.append(f"{tag}two snapshots with the same date disagree")
            ok, gap = _reconciles(a)
            if not ok:
                refuse.append(f"{tag}positions plus cash miss the reported total "
                              f"by {gap:,.2f}; the snapshot is incomplete (paged "
                              "or truncated) or mis-transcribed")
            wrapper = None if row is None else row.get("account_type")
            if a.account_type and wrapper and a.account_type != wrapper:
                refuse.append(f"{tag}broker says `{a.account_type}`, the row says "
                              f"`{wrapper}` — the mapping is probably wrong")
        if row is not None:
            if p.recorded_as_of and p.as_of < p.recorded_as_of:
                refuse.append(f"snapshot ({p.as_of}) is older than the "
                              f"recorded value ({p.recorded_as_of})")
            if p.recorded_as_of is None:
                review.append("the row has no `value_as_of` (or `as_of`), so "
                              "the snapshot cannot be shown to be newer")
            frac = p.change_fraction
            if frac is not None and abs(frac) > REVIEW_CHANGE_FRACTION:
                review.append(f"value moves {frac:+.1%}, above the "
                              f"{REVIEW_CHANGE_FRACTION:.0%} review line — check "
                              "for a transfer or a wrong mapping")
            if p.current_value is None:
                review.append("the row has no recorded value to compare with")
            if p.margin_debt and row.get("margin_debt") is None:
                review.append(f"broker reports {p.margin_debt:,.0f} of margin "
                              "debt; the row has no `margin_debt` field")
            if row.get("tax_lots"):
                review.append("the row carries `tax_lots`, which this skill "
                              "does not update; they are now older than the value")
        if unclassified:
            review.append("no asset class for " + ", ".join(unclassified)
                          + "; holdings split withheld")
        if p.row_uses_holdings and holdings is None:
            review.append("the row's existing `holdings` cannot be refreshed")

        if refuse:
            p.verdict, p.reasons = REFUSE, refuse + review
        elif review:
            p.verdict, p.reasons = REVIEW, review
        r.proposals.append(p)

    r.unmapped = sorted((a for k, a in latest.items() if k not in mapped_keys),
                        key=lambda a: (a.broker, a.account_ref))
    r.proposals.sort(key=lambda p: (VERDICT_ORDER[p.verdict], p.row_id))

    r.findings.extend(conflict_notes)
    return r


def patch_lines(p: Proposal) -> list[str]:
    """YAML lines a person can paste into the matching balance-sheet row."""
    out = [f"# household.balance_sheet row `{p.row_id}`  ({p.broker} ...{p.account_ref})",
           f"value: {p.proposed_value:.0f}",
           f"{p.date_key}: {p.as_of.isoformat()}"]
    if p.margin_debt:
        out.append(f"margin_debt: {p.margin_debt:.0f}")
    if p.row_uses_holdings and p.holdings:
        out.append("holdings:")
        for cls, val in p.holdings.items():
            out.append(f"  - {{ asset_class: {cls}, value: {val:.0f} }}")
    return out
