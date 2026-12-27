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
        spending=0.0, taxable=0.0, traditional={}, roth={},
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


# ══ Task 5: the full projection ════════════════════════════════════════
#
# Every household below is made up. Unless a test says so, the first year
# is 2026, growth is zero, and spending is zero, so each number can be
# checked by hand. Years after 2026 use the 2026 table.

from pf import healthcare as H  # noqa: E402
from pf.retirement_plan import project  # noqa: E402

# One IRMAA tier for each filing status: 120 a month per person over it.
JOINT_TIERS = [H.IrmaaTier(200_000, 100.0, 20.0)]
SINGLE_TIERS = [H.IrmaaTier(100_000, 100.0, 20.0)]
ONE_TIER_YEAR = 12 * 120.0

# ACA: poverty line 15_000 for one person, plus 5_000 for each extra person.
# Expected share of income goes from 2% at 100% of the line to 8.5% at 400%.
ACA = H.SubsidyParams(
    fpl_base=15_000, fpl_per_additional=5_000, benchmark_premium_annual=12_000,
    cliff_applies=False, applicable_pct_schedule=((1.0, 0.02), (4.0, 0.085)),
    medicaid_expansion_state=True)


def person(pid: str, birth_year: int, *, retire: int = 80, wages: float = 0.0,
           claim: int = 70, ss: float = 0.0, rmd_age: int = 73,
           topup: float = 0.0, topup_year: int | None = None) -> I.Person:
    return I.Person(id=pid, birth_year=birth_year, retirement_age=retire,
                    wages=wages, claim_age=claim, ss_annual=ss, rmd_age=rmd_age,
                    ss_topup_annual=topup, ss_topup_start_year=topup_year)


def household(*people: I.Person, as_of: int = 2026, spending: float = 0.0,
              taxable: float = 0.0, traditional: dict | None = None,
              roth: dict | None = None, savings: float = 0.0,
              split: tuple = (), growth: float = 0.0, dependents: tuple = (),
              first_death: tuple | None = None, irmaa_joint: list | None = None,
              irmaa_single: list | None = None, aca=None,
              prior: dict | None = None) -> I.Inputs:
    ids = [p.id for p in people]
    return I.Inputs(
        as_of_year=as_of, people=people, married=len(people) == 2,
        dependent_birth_years=dependents, spending=spending,
        taxable=taxable,
        traditional={i: 0.0 for i in ids} | (traditional or {}),
        roth={i: 0.0 for i in ids} | (roth or {}),
        annual_savings=savings, savings_split=split, real_growth=growth,
        inflation=0.0, heirs_rate=0.0, state_rate=0.0, first_death=first_death,
        irmaa_joint=irmaa_joint or [], irmaa_single=irmaa_single or [],
        aca=aca, prior_irmaa_magi=prior or {})


def years(proj) -> list[int]:
    return [r.income.year for r in proj.rows]


# ── REQ-002: one row a year, to the younger person's 95th year ─────────


def test_horizon_runs_to_younger_persons_95th_year():
    inp = household(person("p1", 1960), person("p2", 1962))
    proj = project(inp, "none")
    assert proj.plan == "none"
    assert years(proj) == list(range(2026, 1962 + 95 + 1))
    assert proj.rows[0].income.ages == {"p1": 66, "p2": 64}
    assert proj.rows[-1].income.ages == {"p1": 97, "p2": 95}
    # Every year after 2026 uses the 2026 table, so the flag is set.
    assert proj.projected_tables is True


def test_far_apart_couple_horizon_follows_survivor():
    # p1 is 20 years older and dies at 80, in 2035.
    inp = household(person("p1", 1955), person("p2", 1975),
                    first_death=("p1", 80))
    proj = project(inp, "none")
    assert years(proj) == list(range(2026, 2070 + 1))
    by_year = {r.income.year: r for r in proj.rows}
    assert by_year[2035].income.ages == {"p1": 80, "p2": 60}
    assert by_year[2036].income.ages == {"p2": 61}
    assert proj.rows[-1].income.ages == {"p2": 95}


# ── RMDs ───────────────────────────────────────────────────────────────


def test_rmd_starts_at_rmd_age_using_prior_year_end():
    # Born 1954: aged 72 in 2026 (no RMD), 73 in 2027 (divisor 26.5).
    inp = household(person("p1", 1954), traditional={"p1": 265_000},
                    growth=0.10)
    rows = project(inp, "none").rows
    assert rows[0].income.rmd == 0
    assert rows[0].traditional_end["p1"] == pytest.approx(291_500)
    # 2027 RMD: last year's end balance 291_500 / 26.5 = 11_000.
    assert rows[1].income.rmd == pytest.approx(11_000)
    assert rows[1].traditional_end["p1"] == pytest.approx((291_500 - 11_000) * 1.1)
    # No tax: 11_000 is under the single deduction for a person aged 73.
    # The RMD cash goes to taxable money and grows 10%.
    assert rows[1].tax.federal_tax == 0
    assert rows[1].taxable_end == pytest.approx(12_100, abs=1)


def test_person_already_past_rmd_age_gets_rmd_in_first_row():
    # Born 1953: aged 73 in 2026. The first row uses today's balance.
    inp = household(person("p1", 1953), traditional={"p1": 265_000})
    rows = project(inp, "none").rows
    assert rows[0].income.rmd == pytest.approx(10_000)
    assert rows[0].traditional_end["p1"] == pytest.approx(255_000)
    # 2027: aged 74, divisor 25.5.
    assert rows[1].income.rmd == pytest.approx(255_000 / 25.5)


def test_conversion_moves_each_owners_share_to_own_roth():
    # Both aged 62, still working (no gap year) with no wages. fill_12
    # converts 100_800 + 32_200 = 133_000, split 3 to 1 by balance.
    inp = household(person("p1", 1964), person("p2", 1964), taxable=100_000,
                    traditional={"p1": 300_000, "p2": 100_000})
    r = project(inp, "fill_12").rows[0]
    assert r.tax.conversion == pytest.approx(133_000, abs=1)
    assert r.traditional_end["p1"] == pytest.approx(300_000 - 99_750, abs=1)
    assert r.traditional_end["p2"] == pytest.approx(100_000 - 33_250, abs=1)
    assert r.roth_end["p1"] == pytest.approx(99_750, abs=1)
    assert r.roth_end["p2"] == pytest.approx(33_250, abs=1)
    # Tax 11_600 is paid from taxable money.
    assert r.taxable_end == pytest.approx(100_000 - 11_600, abs=1)


# ── REQ-004, REQ-012, REQ-013: IRMAA ───────────────────────────────────


def test_irmaa_uses_magi_from_two_years_earlier():
    # Aged 64 in 2026 with wages 150_000 that year only (retires at 65).
    # MAGI is over the 100_000 single tier in 2026 and zero after.
    inp = household(person("p1", 1962, retire=65, wages=150_000),
                    irmaa_single=SINGLE_TIERS, prior={2025: 0})
    rows = project(inp, "none").rows
    assert rows[0].tax.irmaa_magi == pytest.approx(150_000)
    assert rows[0].irmaa == 0          # 2026: nobody aged 65 yet
    assert rows[1].irmaa == 0          # 2027: looks back to 2025, MAGI 0
    assert rows[2].irmaa == pytest.approx(ONE_TIER_YEAR)  # 2028 <- 2026
    assert rows[3].irmaa == 0          # 2029 <- 2027
    # 2026 moved from below the tier (2025) to over it, and its MAGI sets
    # IRMAA in 2028, so the year is flagged. 2027 is not.
    assert "irmaa_tier_crossed" in rows[0].flags
    assert "irmaa_tier_crossed" not in rows[1].flags


def test_irmaa_is_per_person():
    # One person aged 65, one aged 62. 2024 MAGI was over the joint tier.
    inp = household(person("p1", 1961), person("p2", 1964),
                    irmaa_joint=JOINT_TIERS, prior={2024: 300_000})
    rows = project(inp, "none").rows
    assert rows[0].irmaa == pytest.approx(ONE_TIER_YEAR)


def test_single_tiers_after_lookback_reaches_single_year():
    # Both aged 70. p1 dies at 71, in 2027. p2 earns 150_000 every year:
    # under the joint tier, over the single tier.
    inp = household(person("p1", 1956), person("p2", 1956, wages=150_000),
                    first_death=("p1", 71), irmaa_joint=JOINT_TIERS,
                    irmaa_single=SINGLE_TIERS,
                    prior={2024: 150_000, 2025: 150_000})
    rows = project(inp, "none").rows[:5]
    assert [r.income.filing for r in rows] == [
        "mfj", "mfj", "single", "single", "single"]
    # 2028 and 2029 look back to joint years. 2030 looks back to 2028, the
    # first single year, so single tiers apply, for one person.
    assert [r.irmaa for r in rows] == [0, 0, 0, 0, pytest.approx(ONE_TIER_YEAR)]


def test_early_irmaa_unknown_without_prior_magi():
    inp = household(person("p1", 1960), person("p2", 1960),
                    irmaa_joint=JOINT_TIERS)
    rows = project(inp, "none").rows
    assert rows[0].irmaa is None and rows[1].irmaa is None
    assert rows[2].irmaa == 0          # 2028 looks back to 2026: MAGI 0


def test_irmaa_unknown_when_needed_tiers_are_empty():
    inp = household(person("p1", 1960), prior={2024: 0, 2025: 0})
    assert project(inp, "none").rows[0].irmaa is None


# ── REQ-004: ACA ───────────────────────────────────────────────────────


def test_bigger_conversion_loses_subsidy():
    # Aged 62, retired at 60, Social Security 20_000 from 62: a gap year.
    inp = household(person("p1", 1964, retire=60, claim=62, ss=20_000),
                    taxable=1_000_000, traditional={"p1": 1_000_000}, aca=ACA)
    none = project(inp, "none").rows[0]
    fill_22 = project(inp, "fill_22").rows[0]
    fill_24 = project(inp, "fill_24").rows[0]
    # No conversion: ACA MAGI is the 20_000 benefit, 133.3% of the line.
    # Share = 2% + 6.5% x (0.3333 / 3); subsidy = 12_000 - share x 20_000.
    share = 0.02 + 0.065 * ((20_000 / 15_000 - 1) / 3)
    assert none.tax.aca_magi == pytest.approx(20_000)
    assert none.aca_subsidy == pytest.approx(12_000 - share * 20_000)
    assert fill_22.aca_subsidy < none.aca_subsidy
    # fill_24 pushes income so high the subsidy is zero: flagged.
    assert fill_24.aca_subsidy == 0
    assert "aca_limit_crossed" in fill_24.flags
    assert "aca_limit_crossed" not in none.flags


def test_no_subsidy_figure_outside_gap_years():
    inp = household(person("p1", 1964))   # aged 62 and still working
    assert project(inp, "none").rows[0].aca_subsidy is None


def test_gap_year_without_aca_inputs_is_an_error():
    inp = household(person("p1", 1964, retire=60))
    with pytest.raises(ValueError):
        project(inp, "none")


# ── REQ-010: the first death ───────────────────────────────────────────


def test_survivor_files_joint_in_death_year_then_single():
    # Both aged 70. p1 dies at 71, in 2027. p2 earns 100_000 every year.
    inp = household(person("p1", 1956), person("p2", 1956, wages=100_000),
                    first_death=("p1", 71))
    rows = project(inp, "none").rows
    assert [r.income.filing for r in rows[:4]] == ["mfj", "mfj", "single", "single"]
    # The deceased still counts in the death year.
    assert rows[1].income.ages == {"p1": 71, "p2": 71}
    # 2026: 100_000 - 32_200 - 2 x 1_650 - 2 x 6_000 = 52_500 taxable.
    # Tax: 2_480 + 12% of 27_700 = 5_804.
    assert rows[0].tax.federal_tax == pytest.approx(5_804)
    assert rows[1].tax.federal_tax == pytest.approx(rows[0].tax.federal_tax)
    # 2028, single: senior deduction 6_000 - 6% x (100_000 - 75_000) = 4_500.
    # 100_000 - 16_100 - 2_050 - 4_500 = 77_350 taxable.
    # Tax: 1_240 + 4_560 + 22% of 26_950 = 11_729.
    assert rows[2].tax.federal_tax == pytest.approx(11_729)


def test_qss_with_dependent_child():
    inp = household(person("p1", 1956), person("p2", 1956, wages=100_000),
                    dependents=(2015,), first_death=("p1", 71))
    rows = project(inp, "none").rows
    assert [r.income.filing for r in rows[:5]] == [
        "mfj", "mfj", "qss", "qss", "single"]


def test_no_qss_when_the_dependent_is_19_or_older():
    # The child is 26 in 2028, so the survivor files single at once.
    inp = household(person("p1", 1956), person("p2", 1956, wages=100_000),
                    dependents=(2002,), first_death=("p1", 71))
    rows = project(inp, "none").rows
    assert [r.income.filing for r in rows[:4]] == [
        "mfj", "mfj", "single", "single"]


def test_qss_stops_the_year_the_child_turns_19():
    # Born 2010: 18 at the end of 2028, 19 at the end of 2029.
    inp = household(person("p1", 1956), person("p2", 1956, wages=100_000),
                    dependents=(2010,), first_death=("p1", 71))
    rows = project(inp, "none").rows
    assert [r.income.filing for r in rows[:4]] == [
        "mfj", "mfj", "qss", "single"]


def test_aca_household_counts_only_dependents_under_19():
    # One adult in a gap year from 2026 to 2028, and a child born 2008:
    # 18 at the end of 2026 (household of 2), 19 in 2027 (household of 1).
    inp = household(person("p1", 1964, retire=60, claim=62, ss=20_000),
                    taxable=1_000_000, dependents=(2008,), aca=ACA)
    rows = project(inp, "none").rows
    for row, size in zip(rows[:3], (2, 1, 1)):
        assert row.aca_gap
        assert row.aca_subsidy == pytest.approx(
            H.subsidy_at(row.tax.aca_magi, size, ACA).subsidy)
    assert not rows[3].aca_gap and rows[3].aca_subsidy is None


def test_spousal_top_up_starts_in_its_own_year():
    # p2 claims 5_000 a year at 62, in 2026. Her top-up of 7_000 starts in
    # 2028, when p1 files.
    inp = household(person("p1", 1958, claim=70, ss=30_000),
                    person("p2", 1964, claim=62, ss=5_000, topup=7_000,
                           topup_year=2028))
    ss = {r.income.year: r.income.social_security
          for r in project(inp, "none").rows}
    assert ss[2026] == 5_000 and ss[2027] == 5_000
    assert ss[2028] == 30_000 + 5_000 + 7_000


def test_survivor_keeps_larger_benefit_and_all_accounts():
    # Both aged 70 and claimed. p1 dies at 71, in 2027.
    inp = household(person("p1", 1956, claim=67, ss=30_000),
                    person("p2", 1956, claim=67, ss=12_000),
                    traditional={"p1": 100_000, "p2": 20_000},
                    roth={"p1": 50_000, "p2": 10_000}, first_death=("p1", 71))
    rows = project(inp, "none").rows
    assert [r.income.social_security for r in rows[:3]] == [42_000, 42_000, 30_000]
    assert rows[1].traditional_end == {"p1": 100_000, "p2": 20_000}
    assert rows[2].traditional_end == {"p1": 0, "p2": 120_000}
    assert rows[2].roth_end == {"p1": 0, "p2": 60_000}


def test_survivor_takes_deceased_benefit_until_own_larger_one_starts():
    # p1 (aged 70, claimed 10_000) dies at 71 in 2027. p2 is aged 62 in
    # 2026 and claims 20_000 at 67, in 2031.
    inp = household(person("p1", 1956, claim=67, ss=10_000),
                    person("p2", 1964, claim=67, ss=20_000),
                    first_death=("p1", 71))
    ss = {r.income.year: r.income.social_security for r in project(inp, "none").rows}
    assert ss[2027] == 10_000
    assert ss[2028] == 10_000 and ss[2030] == 10_000
    assert ss[2031] == 20_000


# ── savings, money running out, single filer ──────────────────────────


def test_savings_go_to_owner_account_until_owner_retires():
    # p1 aged 65 retires at 67 (saves 2026, 2027). p2 aged 64 retires at 65
    # (saves 2026 only). Each earns 20_000 while working. 10_000 a year:
    # half to p1 tax-deferred, 30% to p2 Roth, 20% to taxable in p1's name.
    split = (I.SavingsShare("p1", "tax_deferred", 0.5),
             I.SavingsShare("p2", "roth", 0.3),
             I.SavingsShare("p1", "taxable", 0.2))
    inp = household(person("p1", 1961, retire=67, wages=20_000),
                    person("p2", 1962, retire=65, wages=20_000),
                    savings=10_000, split=split)
    rows = project(inp, "none").rows[:3]
    assert [r.traditional_end["p1"] for r in rows] == [5_000, 10_000, 10_000]
    assert [r.roth_end["p2"] for r in rows] == [3_000, 3_000, 3_000]
    # Wages after tax-deferred savings: 35_000, then 15_000, then none.
    assert [r.income.wages for r in rows] == [35_000, 15_000, 0]
    # No tax: income is under the deduction each year. Cash left over:
    # 2026: 35_000 - 3_000 Roth = 32_000. 2027: + 15_000. 2028: nothing.
    assert all(r.tax.federal_tax == 0 for r in rows)
    assert [r.taxable_end for r in rows] == pytest.approx([32_000, 47_000, 47_000])


# One worker aged 50, single, wages 100_000, spending 40_000, saving 10_000.
def saver(kind: str, wages: float = 100_000) -> I.Inputs:
    return household(person("p1", 1976, retire=65, wages=wages),
                     spending=40_000, savings=10_000,
                     split=(I.SavingsShare("p1", kind, 1.0),))


def test_taxable_savings_are_not_counted_twice():
    r = project(saver("taxable"), "none").rows[0]
    # 100_000 - 16_100 = 83_900 taxable.
    # Tax: 1_240 + 4_560 + 22% of 33_500 = 13_170.
    assert r.tax.federal_tax == pytest.approx(13_170)
    # W - S - tax, not W - S - tax + 10_000.
    assert r.taxable_end == pytest.approx(100_000 - 40_000 - 13_170)


def test_tax_deferred_savings_lower_agi():
    r = project(saver("tax_deferred"), "none").rows[0]
    assert r.tax.agi == pytest.approx(90_000)
    # 90_000 - 16_100 = 73_900. Tax: 1_240 + 4_560 + 22% of 23_500 = 10_970.
    assert r.tax.federal_tax == pytest.approx(10_970)
    assert r.traditional_end["p1"] == pytest.approx(10_000)
    assert r.taxable_end == pytest.approx(90_000 - 40_000 - 10_970)


def test_roth_savings_are_paid_from_cash_after_tax():
    r = project(saver("roth"), "none").rows[0]
    assert r.tax.agi == pytest.approx(100_000)
    assert r.roth_end["p1"] == pytest.approx(10_000)
    assert r.taxable_end == pytest.approx(100_000 - 40_000 - 10_000 - 13_170)


def test_tax_deferred_savings_cut_to_wages():
    # Wages 4_000 and 10_000 of tax-deferred savings: only 4_000 is saved.
    r = project(saver("tax_deferred", wages=4_000), "none").rows[0]
    assert r.income.wages == 0
    assert r.traditional_end["p1"] == pytest.approx(4_000)


def test_money_runs_out_floors_balances_and_flags_year():
    # Aged 70, spends 50_000 a year with 30_000 taxable and 40_000 Roth.
    inp = household(person("p1", 1956), spending=50_000, taxable=30_000,
                    roth={"p1": 40_000})
    rows = project(inp, "none").rows
    assert rows[0].taxable_end == 0 and rows[0].roth_end["p1"] == pytest.approx(20_000)
    assert "money_ran_out" not in rows[0].flags
    assert rows[1].tax.shortfall == pytest.approx(30_000)
    assert rows[2].tax.shortfall == pytest.approx(50_000)
    assert all("money_ran_out" in r.flags for r in rows[1:])
    for r in rows:
        assert r.taxable_end >= 0
        assert all(v >= 0 for v in r.traditional_end.values())
        assert all(v >= 0 for v in r.roth_end.values())


def test_single_filer_projection_uses_single_brackets():
    # Aged 62, working, wages 40_000. Single: 40_000 - 16_100 = 23_900,
    # so fill_12 converts 50_400 - 23_900 = 26_500.
    inp = household(person("p1", 1964, wages=40_000), taxable=100_000,
                    traditional={"p1": 500_000})
    r = project(inp, "fill_12").rows[0]
    assert r.income.filing == "single"
    assert r.income.ages == {"p1": 62}
    assert r.tax.conversion == pytest.approx(26_500, abs=1)
    assert r.tax.taxable_income == pytest.approx(50_400, abs=1)
    assert r.tax.federal_tax == pytest.approx(1_240 + 4_560, abs=0.5)


def test_projection_is_frozen_and_refuses_unknown_plan():
    inp = household(person("p1", 1964))
    proj = project(inp, "none")
    with pytest.raises(FrozenInstanceError):
        proj.rows[0].irmaa = 1  # type: ignore[misc]
    with pytest.raises(ValueError):
        project(inp, "fill_10")


# ── fix round 1: Roth savings in a short year, IRMAA and lost subsidy paid ──


def short_saver(spending: float) -> I.Inputs:
    # Aged 50, single, wages 30_000, Roth saving 10_000, taxable 5_000.
    # Tax: 30_000 - 16_100 = 13_900 taxable; 1_240 + 12% of 1_500 = 1_420.
    return household(person("p1", 1976, retire=65, wages=30_000),
                     spending=spending, taxable=5_000, savings=10_000,
                     split=(I.SavingsShare("p1", "roth", 1.0),))


def test_roth_saving_is_skipped_first_in_a_short_year():
    r = project(short_saver(60_000), "none").rows[0]
    # Needed: 60_000 + 10_000 + 1_420 - 30_000 = 41_420. Taxable pays 5_000.
    # The 10_000 Roth saving is skipped, so 26_420 of spending is unpaid.
    assert r.tax.federal_tax == pytest.approx(1_420)
    assert r.tax.shortfall == pytest.approx(26_420)
    assert r.roth_end["p1"] == 0 and r.taxable_end == 0
    assert "money_ran_out" in r.flags


def test_roth_saving_is_cut_when_only_part_can_be_paid():
    r = project(short_saver(30_000), "none").rows[0]
    # Needed: 30_000 + 10_000 + 1_420 - 30_000 = 11_420. Taxable pays 5_000,
    # so 6_420 of the Roth saving is skipped and spending is all paid.
    assert r.tax.shortfall == 0
    assert r.roth_end["p1"] == pytest.approx(3_580)
    assert "money_ran_out" not in r.flags


def test_known_irmaa_is_paid_from_balances():
    # Aged 70, single, no income. 2024 MAGI was over the single tier, so
    # 2026 IRMAA is 1_440. 2025 is not given, so 2027 IRMAA is unknown.
    def run(tiers):
        return project(household(person("p1", 1956), taxable=100_000,
                                 growth=0.05, irmaa_single=tiers,
                                 prior={2024: 150_000}), "none").rows
    paid, unpriced = run(SINGLE_TIERS), run([])
    assert paid[0].irmaa == pytest.approx(ONE_TIER_YEAR)
    assert unpriced[0].irmaa is None
    gap = unpriced[0].taxable_end - paid[0].taxable_end
    assert gap == pytest.approx(ONE_TIER_YEAR * 1.05)
    # Unknown IRMAA in 2027 is not paid: the gap only grows.
    assert paid[1].irmaa is None
    assert unpriced[1].taxable_end - paid[1].taxable_end == pytest.approx(gap * 1.05)


def test_lost_subsidy_is_paid_in_gap_year():
    inp = household(person("p1", 1964, retire=60, claim=62, ss=20_000),
                    taxable=1_000_000, traditional={"p1": 1_000_000}, aca=ACA)
    none = project(inp, "none").rows[0]
    fill = project(inp, "fill_22").rows[0]
    lost = none.aca_subsidy - fill.aca_subsidy
    assert lost > 0
    # Taxable money pays tax and, for fill_22, the lost subsidy.
    # Social Security 20_000 comes in. Spending is zero.
    def taxes(r):
        return r.tax.federal_tax + r.tax.state_tax
    assert none.taxable_end == pytest.approx(1_000_000 + 20_000 - taxes(none), abs=1)
    assert fill.taxable_end == pytest.approx(
        1_000_000 + 20_000 - taxes(fill) - lost, abs=1)


def test_aca_flag_marks_only_the_crossing_year():
    # Both aged 62 and retired. p2 claims 20_000 at 62; p1 claims 150_000
    # at 63. 2026: ACA MAGI 20_000 (100% of the 20_000 line), subsidy
    # 12_000 - 2% x 20_000 = 11_600. 2027 on: 8.5% of 170_000 is more
    # than the 12_000 benchmark, so the subsidy is 0.
    inp = household(person("p1", 1964, retire=60, claim=63, ss=150_000),
                    person("p2", 1964, retire=60, claim=62, ss=20_000),
                    aca=ACA)
    rows = project(inp, "none").rows[:3]
    assert rows[0].aca_subsidy == pytest.approx(11_600)
    assert rows[1].aca_subsidy == 0 and rows[2].aca_subsidy == 0
    assert ["aca_limit_crossed" in r.flags for r in rows] == [False, True, False]


def test_aca_flag_in_first_gap_year_already_over_limit():
    inp = household(person("p1", 1964, retire=60, claim=62, ss=20_000),
                    taxable=1_000_000, traditional={"p1": 1_000_000}, aca=ACA)
    rows = project(inp, "fill_24").rows[:3]
    assert all(r.aca_subsidy == 0 for r in rows)
    assert ["aca_limit_crossed" in r.flags for r in rows] == [True, False, False]


def test_death_before_first_year_is_refused():
    inp = household(person("p1", 1956), person("p2", 1956),
                    first_death=("p1", 60))
    with pytest.raises(ValueError):
        project(inp, "none")


# ── money in equals money out ─────────────────────────────────────────


@pytest.mark.parametrize("spending", [80_000, 200_000])
def test_money_is_conserved_every_year_in_every_plan(spending):
    """Start + gross wages + Social Security - spending - tax - IRMAA -
    lost subsidy + unpaid shortfall = end / growth, each year, all plans.

    Conversions, RMDs, and withdrawals only move money between accounts.
    Roth saving skipped in a short year is not paid in, which the shortfall
    already nets out.
    """
    import yaml
    from pf import retirement_plan_compare as C
    fixture = Path(__file__).parent / "fixtures" / "retirement-older-couple.yml"
    data = yaml.safe_load(fixture.read_text())
    data["household"]["annual_spending"] = spending   # 200_000 runs out
    inp = I.from_facts(data)
    g = 1 + inp.real_growth
    comp = C.compare(inp)
    for result in comp.results:
        start = (inp.taxable + sum(inp.traditional.values())
                 + sum(inp.roth.values()))
        for row, lost in zip(result.projection.rows, result.aca_lost):
            inc, tax = row.income, row.tax
            gross_wages = sum(p.wages for p in inp.people
                              if p.id in inc.ages
                              and inc.ages[p.id] < p.retirement_age)
            end = (row.taxable_end + sum(row.traditional_end.values())
                   + sum(row.roth_end.values()))
            expected = (start + gross_wages + inc.social_security
                        - inp.spending - tax.federal_tax - tax.state_tax
                        - tax.penalty - (row.irmaa or 0.0) - (lost or 0.0)
                        + tax.shortfall)
            assert end / g == pytest.approx(expected, abs=1), (
                result.projection.plan, inc.year)
            start = end
