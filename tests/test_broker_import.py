"""Unit tests for lib/pf/broker_import.py. Synthetic data only."""
from __future__ import annotations

import datetime as dt

import pytest

from pf import broker_import as M


def _snap(accounts, **over):
    base = {"schema_version": 1, "broker": "Meridian", "as_of": "2026-08-28",
            "currency": "USD", "accounts": accounts}
    base.update(over)
    return {"broker_snapshot": base}


def _acct(ref="1111", *, total=1000.0, cash=0.0, positions=None, kind="taxable"):
    if positions is None:
        positions = [{"ticker": "VTI", "market_value": total - cash,
                      "cost_basis": 800.0, "asset_class": "us_equity"}]
    return {"account_ref": ref, "account_type": kind, "cash": cash,
            "total_value": total, "positions": positions}


def _row(rid="r1", *, value=1000.0, as_of="2026-08-01", kind="taxable", **extra):
    row = {"id": rid, "value": value, "account_type": kind}
    if as_of:
        row["value_as_of"] = as_of
    row.update(extra)
    return row


MAP = [{"broker": "Meridian", "account_ref": "1111", "balance_sheet_id": "r1"}]


def _review(accts, rows, mapping=MAP):
    return M.review_import(rows, mapping, M.parse_snapshot(_snap(accts)))


# ── parsing refusals ───────────────────────────────────────────────────────

def test_full_account_number_is_refused():
    with pytest.raises(M.SnapshotError, match="longer than"):
        M.parse_snapshot(_snap([_acct("123456789")]))


def test_full_account_number_is_not_echoed_in_the_error():
    with pytest.raises(M.SnapshotError) as exc:
        M.parse_snapshot(_snap([_acct("123456789")]))
    assert "123456789" not in str(exc.value)


def test_wrong_schema_version_is_refused():
    with pytest.raises(M.SnapshotError, match="schema_version"):
        M.parse_snapshot(_snap([_acct()], schema_version=2))


def test_duplicate_account_in_one_snapshot_is_refused():
    with pytest.raises(M.SnapshotError, match="twice"):
        M.parse_snapshot(_snap([_acct(), _acct()]))


def test_missing_total_is_refused():
    a = _acct()
    del a["total_value"]
    with pytest.raises(M.SnapshotError, match="total_value"):
        M.parse_snapshot(_snap([a]))


# ── verdicts ───────────────────────────────────────────────────────────────

def test_clean_small_move_is_accepted():
    r = _review([_acct(total=1050.0)], [_row()])
    p = r.proposals[0]
    assert p.verdict == M.ACCEPT and p.reasons == []
    assert p.change == pytest.approx(50.0)


def test_positions_short_of_total_is_refused():
    r = _review([_acct(total=1000.0, cash=0.0,
                       positions=[{"ticker": "VTI", "market_value": 900.0,
                                   "cost_basis": 1.0, "asset_class": "us_equity"}])],
                [_row()])
    assert r.proposals[0].verdict == M.REFUSE
    assert "miss the reported total" in r.proposals[0].reasons[0]


def test_rounding_inside_tolerance_reconciles():
    # 0.1% of 1,000,000 is 1,000: a 900 gap is rounding, not a missing position.
    r = _review([_acct(total=1_000_000.0, positions=[
        {"ticker": "VTI", "market_value": 999_100.0, "cost_basis": None,
         "asset_class": "us_equity"}])], [_row(value=990_000.0)])
    assert r.proposals[0].verdict == M.ACCEPT


def test_wrapper_mismatch_is_refused():
    r = _review([_acct(kind="roth")], [_row(kind="taxable")])
    assert r.proposals[0].verdict == M.REFUSE
    assert "mapping is probably wrong" in r.proposals[0].reasons[0]


def test_snapshot_older_than_recorded_value_is_refused():
    r = _review([_acct()], [_row(as_of="2026-08-29")])
    assert r.proposals[0].verdict == M.REFUSE


def test_mapping_to_missing_row_is_refused():
    r = _review([_acct()], [_row(rid="other")])
    assert r.proposals[0].verdict == M.REFUSE


def test_move_just_above_review_line_goes_to_review():
    r = _review([_acct(total=1101.0)], [_row()])
    assert r.proposals[0].verdict == M.REVIEW


def test_move_exactly_on_review_line_is_accepted():
    r = _review([_acct(total=1100.0)], [_row()])
    assert r.proposals[0].verdict == M.ACCEPT


def test_unknown_record_date_goes_to_review():
    r = _review([_acct()], [_row(as_of=None)])
    assert r.proposals[0].verdict == M.REVIEW


def test_tax_lots_on_row_go_to_review():
    r = _review([_acct()], [_row(tax_lots=[{"ticker": "VTI"}])])
    assert r.proposals[0].verdict == M.REVIEW


def test_unclassified_position_withholds_holdings():
    r = _review([_acct(positions=[{"ticker": "XYZ", "market_value": 1000.0,
                                   "cost_basis": 1.0}])], [_row()])
    p = r.proposals[0]
    assert p.verdict == M.REVIEW and p.holdings is None and p.unclassified == ["XYZ"]


def test_unknown_asset_class_is_not_other():
    r = _review([_acct(positions=[{"ticker": "XYZ", "market_value": 1000.0,
                                   "cost_basis": 1.0, "asset_class": "crypto"}])],
                [_row()])
    assert r.proposals[0].unclassified == ["XYZ"]


# ── unknown is not zero ────────────────────────────────────────────────────

def test_one_missing_basis_makes_total_basis_unknown():
    r = _review([_acct(positions=[
        {"ticker": "A", "market_value": 500.0, "cost_basis": 400.0, "asset_class": "bond"},
        {"ticker": "B", "market_value": 500.0, "cost_basis": None, "asset_class": "bond"},
    ])], [_row()])
    assert r.proposals[0].cost_basis is None
    assert r.proposals[0].unrealized_gain is None


def test_gain_uses_positions_not_reported_total():
    r = _review([_acct(total=1100.0, cash=100.0, positions=[
        {"ticker": "A", "market_value": 1000.0, "cost_basis": 700.0,
         "asset_class": "us_equity"}])], [_row(value=1100.0)])
    assert r.proposals[0].unrealized_gain == pytest.approx(300.0)


# ── gaps and conflicts ─────────────────────────────────────────────────────

def test_unmapped_and_missing_accounts_are_reported():
    mapping = MAP + [{"broker": "Meridian", "account_ref": "2222",
                      "balance_sheet_id": "r2"}]
    r = _review([_acct(), _acct("3333")], [_row()], mapping)
    assert [a.account_ref for a in r.unmapped] == ["3333"]
    assert [m["account_ref"] for m in r.missing] == ["2222"]


def test_broker_name_match_ignores_case():
    mapping = [{"broker": "MERIDIAN", "account_ref": "1111", "balance_sheet_id": "r1"}]
    assert _review([_acct()], [_row()], mapping).proposals


def test_newest_snapshot_wins():
    old = M.parse_snapshot(_snap([_acct(total=900.0)], as_of="2026-08-20"))
    new = M.parse_snapshot(_snap([_acct(total=1000.0)], as_of="2026-08-28"))
    r = M.review_import([_row()], MAP, old + new)
    assert r.proposals[0].proposed_value == 1000.0
    assert r.proposals[0].as_of == dt.date(2026, 8, 28)


def test_same_day_snapshots_that_disagree_are_refused():
    a = M.parse_snapshot(_snap([_acct(total=1000.0)]), source="a.yml")
    b = M.parse_snapshot(_snap([_acct(total=1200.0)]), source="b.yml")
    r = M.review_import([_row()], MAP, a + b)
    assert r.proposals[0].verdict == M.REFUSE
    assert any("disagree" in f for f in r.findings)


def test_currency_mismatch_skips_the_file(tmp_path):
    f = tmp_path / "s.yml"
    f.write_text("broker_snapshot:\n  schema_version: 1\n  broker: M\n"
                 "  as_of: 2026-08-28\n  currency: EUR\n  accounts: []\n")
    accounts, notes = M.load_all([f], "USD")
    assert accounts == [] and "currency" in notes[0]


# ── patch ──────────────────────────────────────────────────────────────────

def test_patch_includes_holdings_only_when_row_uses_them():
    plain = _review([_acct()], [_row()]).proposals[0]
    split = _review([_acct()], [_row(holdings=[{"asset_class": "us_equity",
                                                "value": 1000}])]).proposals[0]
    assert not any(l.startswith("holdings") for l in M.patch_lines(plain))
    assert "holdings:" in M.patch_lines(split)
    assert "value_as_of: 2026-08-28" in M.patch_lines(plain)


# ── real-file shapes: rows keyed by name, dated by as_of, with margin ─────

def test_row_matched_by_name_when_it_has_no_id():
    row = {"name": "r1", "value": 1000.0, "as_of": "2026-08-01",
           "account_type": "taxable"}
    p = _review([_acct()], [row]).proposals[0]
    assert p.verdict == M.ACCEPT


def test_patch_writes_date_under_the_key_the_row_uses():
    row = {"name": "r1", "value": 1000.0, "as_of": "2026-08-01"}
    p = _review([_acct()], [row]).proposals[0]
    assert "as_of: 2026-08-28" in M.patch_lines(p)
    assert not any(l.startswith("value_as_of") for l in M.patch_lines(p))


def test_as_of_older_than_snapshot_check_uses_row_as_of():
    row = {"name": "r1", "value": 1000.0, "as_of": "2026-08-30"}
    assert _review([_acct()], [row]).proposals[0].verdict == M.REFUSE


def test_margin_reconciles_net_and_proposes_gross():
    # Broker total is net of margin; the row's value is gross with margin apart.
    acct = _acct(total=800.0, positions=[{"ticker": "VTI", "market_value": 1000.0,
                                          "cost_basis": 900.0, "asset_class": "us_equity"}])
    acct["margin_debt"] = 200.0
    p = _review([acct], [_row(margin_debt=150.0)]).proposals[0]
    assert p.verdict == M.ACCEPT
    assert p.proposed_value == 1000.0
    assert "margin_debt: 200" in M.patch_lines(p)


def test_margin_without_row_field_goes_to_review():
    acct = _acct(total=800.0, positions=[{"ticker": "VTI", "market_value": 1000.0,
                                          "cost_basis": 900.0, "asset_class": "us_equity"}])
    acct["margin_debt"] = 200.0
    p = _review([acct], [_row()]).proposals[0]
    assert p.verdict == M.REVIEW
    assert any("margin" in r for r in p.reasons)


def test_gross_total_with_margin_does_not_reconcile():
    # Reporting the gross figure as the total while also listing margin is a
    # transcription error: the two disagree by exactly the margin.
    acct = _acct(total=1000.0)
    acct["margin_debt"] = 200.0
    assert _review([acct], [_row(margin_debt=200.0)]).proposals[0].verdict == M.REFUSE


# ── several accounts feeding one row ───────────────────────────────────────

TWO = [{"broker": "Meridian", "account_ref": "1111", "balance_sheet_id": "r1"},
       {"broker": "Meridian", "account_ref": "2222", "balance_sheet_id": "r1"}]


def test_two_accounts_feeding_one_row_are_summed():
    r = _review([_acct(total=600.0), _acct("2222", total=500.0)], [_row()], TWO)
    assert len(r.proposals) == 1
    assert r.proposals[0].proposed_value == 1100.0
    assert r.proposals[0].verdict == M.ACCEPT


def test_one_of_two_feeding_accounts_absent_is_refused():
    r = _review([_acct(total=600.0)], [_row()], TWO)
    p = r.proposals[0]
    assert p.verdict == M.REFUSE and "partial total" in p.reasons[0]
    assert [m["account_ref"] for m in r.missing] == ["2222"]


def test_summed_row_is_dated_by_its_oldest_reading():
    a = M.parse_snapshot(_snap([_acct(total=600.0)], as_of="2026-08-20"))
    b = M.parse_snapshot(_snap([_acct("2222", total=500.0)], as_of="2026-08-28"))
    p = M.review_import([_row(as_of="2026-08-01")], TWO, a + b).proposals[0]
    assert p.as_of == dt.date(2026, 8, 20)


def test_one_unknown_basis_among_feeding_accounts_is_unknown():
    unknown = [{"ticker": "X", "market_value": 500.0, "cost_basis": None,
                "asset_class": "bond"}]
    r = _review([_acct(total=600.0), _acct("2222", total=500.0, positions=unknown)],
                [_row()], TWO)
    assert r.proposals[0].cost_basis is None
