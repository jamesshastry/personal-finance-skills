"""One year of one retirement plan: conversion, withdrawals, and tax together.

All inputs are made up. Unless a test says so, the year is 2026 and the
filing status is married filing jointly, so the 2026 mfj table applies:
standard deduction 32,200; 10% to 24,800; 12% to 100,800; 22% to 211,400.
"""

import sys
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from pf import retirement_plan as P  # noqa: E402
from pf import retirement_plan_inputs as I  # noqa: E402
from pf.retirement_plan import YearIncome, solve_year  # noqa: E402


def make_inputs(*, inflation: float = 0.0, state_rate: float = 0.0) -> I.Inputs:
    """A small made-up household. Only the fields solve_year reads matter."""
    people = (
        I.Person(id="p1", birth_year=1964, retirement_age=62, wages=0.0,
                 claim_age=67, ss_annual=0.0, rmd_age=75),
        I.Person(id="p2", birth_year=1964, retirement_age=62, wages=0.0,
                 claim_age=67, ss_annual=0.0, rmd_age=75),
    )
    return I.Inputs(
        as_of_year=2026, people=people, married=True, dependent_birth_years=(),
        household_size=2, spending=0.0, taxable=0.0, traditional={}, roth={},
        annual_savings=0.0, savings_split=(), real_growth=0.0,
        inflation=inflation, heirs_rate=0.0, state_rate=state_rate,
        first_death=None, irmaa_joint=[], irmaa_single=[], aca=None,
        prior_irmaa_magi={})


INP = make_inputs()
INP_INFL = make_inputs(inflation=0.03)
INP_STATE_5PCT = make_inputs(state_rate=0.05)


def income(*, year: int = 2026, filing: str = "mfj", ages: dict | None = None,
           wages: float = 0.0, social_security: float = 0.0, rmd: float = 0.0,
           taxable_available: float = 1_000_000.0) -> YearIncome:
    return YearIncome(year=year, filing=filing,
                      ages={"p1": 62, "p2": 62} if ages is None else ages,
                      wages=wages, social_security=social_security, rmd=rmd,
                      taxable_available=taxable_available)


# ── REQ-003: fill to the bracket top and no further ─────────────────────


def test_fill_with_room_lands_on_bracket_top():
    # wages 60_000, no SS: taxable income ends at the 12% top (100_800) within $1
    t = solve_year(income(wages=60_000), "fill_12", spending=40_000,
                   traditional_available=500_000, roth_available=0, inp=INP)
    assert abs(t.taxable_income - 100_800) <= 1
    # 60_000 + conversion - 32_200 = 100_800
    assert t.conversion == pytest.approx(73_000, abs=1)


def test_fill_when_income_already_above_target_is_zero():
    t = solve_year(income(wages=200_000), "fill_12", 40_000, 500_000, 0, INP)
    assert t.conversion == 0


def test_fill_limited_by_traditional_balance():
    t = solve_year(income(wages=0), "fill_22", 40_000, 10_000, 0, INP)
    assert t.conversion == 10_000


def test_fill_when_spending_withdrawal_uses_room():
    t = solve_year(income(wages=0, taxable_available=0), "fill_12", 50_000, 900_000, 0, INP)
    assert t.traditional_withdrawal > 0
    assert abs(t.taxable_income - 100_800) <= 1
    # Hand check: tax at 100_800 is 10% of 24_800 + 12% of 76_000 = 11_600.
    assert t.federal_tax == pytest.approx(11_600, abs=0.5)
    # The withdrawal pays spending and all the tax: 50_000 + 11_600.
    assert t.traditional_withdrawal == pytest.approx(61_600, abs=0.5)
    # Conversion uses the rest of the room: 133_000 of income less 61_600.
    assert t.conversion == pytest.approx(71_400, abs=1)
    assert t.shortfall == 0


def test_fill_with_social_security_still_stops_at_top():
    t = solve_year(income(wages=0, social_security=40_000), "fill_12", 40_000, 900_000, 0, INP)
    assert abs(t.taxable_income - 100_800) <= 1
    # At this income 85% of benefits is taxable, so the conversion is
    # 100_800 + 32_200 - 34_000.
    assert t.ss_taxable == pytest.approx(34_000)
    assert t.conversion == pytest.approx(99_000, abs=1)


def test_fill_22_and_24_use_their_own_tops():
    t22 = solve_year(income(wages=0), "fill_22", 0, 2_000_000, 0, INP)
    t24 = solve_year(income(wages=0), "fill_24", 0, 2_000_000, 0, INP)
    assert t22.taxable_income == pytest.approx(211_400, abs=1)
    assert t24.taxable_income == pytest.approx(403_550, abs=1)


def test_single_filer_uses_single_bracket_and_deduction():
    t = solve_year(income(filing="single", ages={"p1": 62}), "fill_12", 0,
                   900_000, 0, INP)
    assert t.taxable_income == pytest.approx(50_400, abs=1)
    assert t.conversion == pytest.approx(50_400 + 16_100, abs=1)


def test_qss_uses_joint_bracket_and_deduction():
    t = solve_year(income(filing="qss", ages={"p1": 62}), "fill_12", 0,
                   900_000, 0, INP)
    assert t.taxable_income == pytest.approx(100_800, abs=1)
    assert t.conversion == pytest.approx(133_000, abs=1)


def test_none_plan_never_converts():
    assert solve_year(income(wages=0), "none", 40_000, 900_000, 0, INP).conversion == 0


def test_unknown_plan_or_filing_is_refused():
    with pytest.raises(ValueError):
        solve_year(income(), "fill_10", 0, 0, 0, INP)
    with pytest.raises(ValueError):
        solve_year(income(filing="mfs"), "none", 0, 0, 0, INP)


# ── deductions for people aged 65 or older ─────────────────────────────


def test_age_65_adds_extra_standard_and_senior_deduction():
    # Both people aged 66 in 2026, wages 100_000, no conversion.
    # Deduction: 32_200 + 2 x 1_650 + senior 2 x 6_000 (AGI under 150_000).
    t = solve_year(income(ages={"p1": 66, "p2": 66}, wages=100_000), "none",
                   0, 0, 0, INP)
    assert t.taxable_income == pytest.approx(100_000 - 32_200 - 3_300 - 12_000)


def test_senior_deduction_gone_after_2028():
    t = solve_year(income(year=2029, ages={"p1": 66, "p2": 66}, wages=100_000),
                   "none", 0, 0, 0, INP)
    assert t.taxable_income == pytest.approx(100_000 - 32_200 - 3_300)


def test_single_aged_65_uses_unmarried_extra():
    t = solve_year(income(year=2029, filing="single", ages={"p1": 66},
                          wages=50_000), "none", 0, 0, 0, INP)
    assert t.taxable_income == pytest.approx(50_000 - 16_100 - 2_050)


# ── REQ-014: Social Security base amounts shrink in today's dollars ─────


def test_ss_base_amounts_shrink_with_inflation():
    early = solve_year(income(year=2026, social_security=30_000, wages=20_000), "none", 0, 0, 0, INP_INFL)
    later = solve_year(income(year=2036, social_security=30_000, wages=20_000), "none", 0, 0, 0, INP_INFL)
    assert later.ss_taxable > early.ss_taxable
    # 2026: provisional 35_000, over the 32_000 base by 3_000; half is taxable.
    assert early.ss_taxable == pytest.approx(1_500)
    # 2036: base 32_000 / 1.03**10 and extra 12_000 / 1.03**10.
    scale = 1 / 1.03 ** 10
    over = 35_000 - 32_000 * scale
    extra = 12_000 * scale
    expected = 0.5 * extra + 0.85 * (over - extra)
    assert later.ss_taxable == pytest.approx(expected)


def test_ss_base_amounts_do_not_shrink_with_zero_inflation():
    a = solve_year(income(year=2026, social_security=30_000, wages=20_000), "none", 0, 0, 0, INP)
    b = solve_year(income(year=2036, social_security=30_000, wages=20_000), "none", 0, 0, 0, INP)
    assert a.ss_taxable == pytest.approx(b.ss_taxable)


def test_single_and_qss_use_single_ss_base_amounts():
    # Provisional income 15_000 + 15_000 = 30_000: over the 25_000 single
    # base by 5_000 but under the 32_000 joint base.
    for filing in ("single", "qss"):
        t = solve_year(income(filing=filing, ages={"p1": 62},
                              social_security=30_000, wages=15_000),
                       "none", 0, 0, 0, INP)
        assert t.ss_taxable == pytest.approx(2_500)
    t = solve_year(income(social_security=30_000, wages=15_000), "none", 0, 0, 0, INP)
    assert t.ss_taxable == 0


# ── REQ-015: before 59 and a half ──────────────────────────────────────


def test_conversion_cut_before_59_and_a_half():
    t = solve_year(income(ages={"p1": 55}, taxable_available=2_000), "fill_22", 0, 900_000, 0, INP)
    assert t.penalty == 0 and t.federal_tax + t.state_tax <= 2_000 + 1
    # Tax of 2_000 is 10% of 20_000 taxable income, so the conversion is
    # 20_000 + 32_200, far less than the 22% fill.
    assert t.conversion == pytest.approx(52_200, abs=1)
    assert t.traditional_withdrawal == 0
    assert t.taxable_withdrawal == pytest.approx(2_000, abs=0.5)


def test_only_tax_free_conversion_before_59_and_a_half_without_taxable_money():
    # No taxable money, so only the part covered by the standard deduction
    # (no tax at all) can be converted.
    t = solve_year(income(ages={"p1": 55}, taxable_available=0), "fill_22", 0,
                   900_000, 0, INP)
    assert t.conversion == pytest.approx(32_200, abs=1)
    assert t.federal_tax == 0 and t.penalty == 0
    assert t.traditional_withdrawal == 0


def test_no_conversion_before_59_and_a_half_when_spending_needs_traditional():
    t = solve_year(income(ages={"p1": 55}, taxable_available=0), "fill_22",
                   30_000, 900_000, 0, INP)
    assert t.conversion == 0
    assert t.penalty == pytest.approx(0.10 * t.traditional_withdrawal)


def test_tax_free_conversion_before_59_and_a_half_beside_small_withdrawal():
    # Spending of 9_000 needs 10_000 from traditional (10% penalty, no tax).
    # The rest of the 32_200 deduction can be converted with no tax.
    t = solve_year(income(ages={"p1": 55}, taxable_available=0), "fill_22",
                   9_000, 900_000, 0, INP)
    assert t.traditional_withdrawal == pytest.approx(10_000, abs=0.5)
    assert t.penalty == pytest.approx(1_000, abs=0.05)
    assert t.federal_tax == pytest.approx(0, abs=0.01)
    assert t.conversion == pytest.approx(22_200, abs=1)


def test_spending_withdrawal_before_59_and_a_half_pays_penalty():
    t = solve_year(income(ages={"p1": 55}, taxable_available=0), "none", 30_000, 900_000, 0, INP)
    assert t.penalty == pytest.approx(0.10 * t.traditional_withdrawal)
    assert t.penalty > 0
    # The withdrawal covers spending, its own tax, and the penalty.
    assert t.traditional_withdrawal == pytest.approx(
        30_000 + t.federal_tax + t.state_tax + t.penalty, abs=0.5)


def test_no_penalty_once_someone_is_aged_60():
    t = solve_year(income(ages={"p1": 60, "p2": 55}, taxable_available=0),
                   "none", 30_000, 900_000, 0, INP)
    assert t.traditional_withdrawal > 0
    assert t.penalty == 0


# ── state tax, MAGI, and payment order ─────────────────────────────────


def test_state_tax_is_flat_rate_on_federal_taxable_income():
    t = solve_year(income(wages=80_000), "none", 0, 0, 0, INP_STATE_5PCT)
    assert t.state_tax == pytest.approx(0.05 * t.taxable_income)


def test_magi_figures():
    t = solve_year(income(social_security=30_000, wages=20_000), "none", 0, 0, 0, INP)
    assert t.irmaa_magi == t.agi
    assert t.aca_magi == pytest.approx(t.agi + 30_000 - t.ss_taxable)


def test_taxable_money_pays_first():
    t = solve_year(income(wages=0, taxable_available=100_000), "none", 40_000,
                   900_000, 900_000, INP)
    assert t.taxable_withdrawal == pytest.approx(40_000)
    assert t.traditional_withdrawal == 0 and t.roth_withdrawal == 0


def test_roth_pays_after_traditional_is_gone():
    t = solve_year(income(wages=0, taxable_available=10_000), "none", 50_000,
                   20_000, 100_000, INP)
    assert t.taxable_withdrawal == pytest.approx(10_000)
    assert t.traditional_withdrawal == pytest.approx(20_000)
    assert t.roth_withdrawal == pytest.approx(20_000, abs=0.5)
    assert t.shortfall == 0


def test_conversion_tax_falls_to_traditional_when_taxable_runs_out():
    # After 59 and a half, conversion tax beyond taxable money comes from
    # the traditional account, and the conversion still fills the bracket.
    t = solve_year(income(wages=0, taxable_available=1_000), "fill_12", 0,
                   900_000, 0, INP)
    assert t.taxable_withdrawal == pytest.approx(1_000)
    assert t.traditional_withdrawal == pytest.approx(11_600 - 1_000, abs=0.5)
    assert t.taxable_income == pytest.approx(100_800, abs=1)


def test_shortfall_when_no_account_can_pay():
    t = solve_year(income(wages=0, taxable_available=5_000), "none", 40_000,
                   10_000, 3_000, INP)
    assert t.taxable_withdrawal == pytest.approx(5_000)
    assert t.traditional_withdrawal == pytest.approx(10_000)
    assert t.roth_withdrawal == pytest.approx(3_000)
    assert t.shortfall == pytest.approx(22_000)


def test_conversion_never_takes_money_needed_for_spending():
    t = solve_year(income(wages=0, taxable_available=0), "fill_22", 30_000,
                   35_000, 0, INP)
    assert t.traditional_withdrawal + t.conversion <= 35_000 + 1e-6
    assert t.traditional_withdrawal >= 30_000


def test_still_returns_when_passes_run_out(monkeypatch):
    # With one pass the loop cannot settle. It must still return the last
    # pass, and no withdrawal may be more than is there.
    monkeypatch.setattr(P, "MAX_PASSES", 1)
    t = solve_year(income(ages={"p1": 55}, taxable_available=0), "none",
                   30_000, 900_000, 0, INP)
    assert 0 < t.traditional_withdrawal <= 900_000
    assert t.taxable_withdrawal == 0


def test_bracket_top_missing_rate_is_an_error(monkeypatch):
    monkeypatch.setitem(P.TARGET_RATE, "fill_12", 0.13)
    with pytest.raises(ValueError):
        solve_year(income(), "fill_12", 0, 900_000, 0, INP)


def test_rmd_counts_as_income_and_pays_spending():
    t = solve_year(income(wages=0, rmd=40_000, taxable_available=0), "none",
                   30_000, 0, 0, INP)
    assert t.agi == pytest.approx(40_000)
    assert t.traditional_withdrawal == 0 and t.shortfall == 0


def test_result_is_frozen():
    t = solve_year(income(), "none", 0, 0, 0, INP)
    with pytest.raises(FrozenInstanceError):
        t.conversion = 1  # type: ignore[misc]
