"""Tests for comparing, ranking, key years, and sensitivity.

Every household is made up. Growth is zero unless a test says otherwise.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from pf import healthcare as H  # noqa: E402
from pf import retirement as R  # noqa: E402
from pf import retirement_plan_inputs as I  # noqa: E402
from pf import retirement_plan_compare as C  # noqa: E402
from pf.retirement_plan import PLANS  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "retirement-older-couple.yml"


def person(pid, birth_year, *, retire=80, wages=0.0, claim=70, ss=0.0,
           rmd_age=73):
    return I.Person(id=pid, birth_year=birth_year, retirement_age=retire,
                    wages=wages, claim_age=claim, ss_annual=ss, rmd_age=rmd_age)


def household(*people, as_of=2026, spending=0.0, taxable=0.0, traditional=None,
              roth=None, savings=0.0, split=(), growth=0.0, heirs=0.0,
              first_death=None, irmaa_joint=None, prior=None):
    ids = [p.id for p in people]
    return I.Inputs(
        as_of_year=as_of, people=people, married=len(people) == 2,
        dependent_birth_years=(),
        spending=spending, taxable=taxable,
        traditional={i: 0.0 for i in ids} | (traditional or {}),
        roth={i: 0.0 for i in ids} | (roth or {}),
        annual_savings=savings, savings_split=split, real_growth=growth,
        inflation=0.0, heirs_rate=heirs, state_rate=0.0,
        first_death=first_death, irmaa_joint=irmaa_joint or [],
        irmaa_single=[], aca=None, prior_irmaa_magi=prior or {})


def big_trad(**kw):
    """One retired person aged 70 with a large traditional balance."""
    return household(person("a", 1956, retire=65),
                     traditional={"a": 2_000_000}, taxable=500_000,
                     spending=60_000, **kw)


def by_plan(cmp):
    return {r.projection.plan: r for r in cmp.results}


def test_compare_returns_four_plans_in_order():
    cmp = C.compare(big_trad())
    assert [r.projection.plan for r in cmp.results] == list(PLANS)
    assert sorted(cmp.ranked) == sorted(PLANS)


def test_heirs_tax_is_traditional_times_rate():
    cmp = C.compare(big_trad(heirs=0.3))
    for r in cmp.results:
        last = r.projection.rows[-1]
        trad = sum(last.traditional_end.values())
        assert r.heirs_tax == pytest.approx(trad * 0.3)
        assert r.after_tax_to_heirs == pytest.approx(
            last.taxable_end + sum(last.roth_end.values()) + trad * 0.7)


def test_lifetime_totals_add_up_rows():
    r = by_plan(C.compare(big_trad()))["fill_22"]
    rows = r.projection.rows
    assert r.lifetime_tax == pytest.approx(
        sum(x.tax.federal_tax + x.tax.state_tax + x.tax.penalty for x in rows))
    assert r.lifetime_tax > 0


def test_rank_by_after_tax_money_not_summed_tax():
    # A big traditional balance and a high heirs' rate: converting pays more
    # tax along the way but leaves more after the heirs' tax.
    cmp = C.compare(big_trad(heirs=0.40))
    res = by_plan(cmp)
    assert res["fill_22"].lifetime_tax > res["none"].lifetime_tax
    assert res["fill_22"].after_tax_to_heirs > res["none"].after_tax_to_heirs
    assert cmp.ranked.index("fill_22") < cmp.ranked.index("none")
    assert cmp.ranked[0] != "none"


def test_ties_keep_plan_order():
    assert C._rank(tuple(
        C._result(C.project(household(person("a", 1956)), p),
                  C.project(household(person("a", 1956)), "none"), 0.0)
        for p in PLANS)) == PLANS


def test_spending_is_identical_across_plans():
    # Every plan covers the same spending. Money out of accounts, less the
    # tax paid, is the spending in year one for every plan. (No wages or
    # Social Security here, and taxable money is large, so nothing else
    # moves.)
    inp = big_trad()
    net = []
    for r in C.compare(inp).results:
        row = r.projection.rows[0]
        out = (row.tax.taxable_withdrawal + row.tax.traditional_withdrawal
               + row.tax.roth_withdrawal + row.income.rmd)
        net.append(out - row.tax.federal_tax - row.tax.state_tax
                   - row.tax.penalty)
    assert net == pytest.approx([inp.spending] * 4)


def test_growth_alone_changes_end_balance():
    low = C.compare(replace(big_trad(), real_growth=0.0))
    high = C.compare(replace(big_trad(), real_growth=0.05))
    for a, b in zip(low.results, high.results):
        assert b.after_tax_to_heirs > a.after_tax_to_heirs


def test_flags_list_crossing_years():
    tiers = [H.IrmaaTier(150_000, 100.0, 20.0)]
    inp = household(person("a", 1956, retire=65), person("b", 1956, retire=65),
                    traditional={"a": 1_500_000, "b": 1_500_000},
                    taxable=400_000, spending=50_000, irmaa_joint=tiers,
                    prior={2024: 0.0, 2025: 0.0})
    r = by_plan(C.compare(inp))["fill_24"]
    assert r.flagged_years
    assert list(r.flagged_years) == sorted(set(r.flagged_years))
    for y in r.flagged_years:
        row = next(x for x in r.projection.rows if x.income.year == y)
        assert row.flags


def test_no_flags_when_never_crossing():
    r = by_plan(C.compare(big_trad()))["none"]
    assert r.flagged_years == ()


def test_identical_plans_skip_ranking():
    inp = household(person("a", 1956), roth={"a": 300_000}, taxable=100_000,
                    spending=20_000)
    cmp = C.compare(inp)
    assert cmp.identical
    assert len(cmp.ranked) == 4
    assert any("same" in f for f in cmp.findings)
    assert not C.compare(big_trad()).identical


def test_tax_deferred_savings_make_plans_differ():
    inp = household(person("a", 1990, retire=65, wages=100_000),
                    savings=10_000,
                    split=(I.SavingsShare("a", "tax_deferred", 1.0),),
                    spending=40_000)
    assert not C.compare(inp).identical


def test_findings_name_winner_and_gain_over_none():
    cmp = C.compare(big_trad(heirs=0.40))
    assert cmp.findings[0].startswith(cmp.ranked[0])
    assert "more than none" in cmp.findings[0]


def test_money_ran_out_finding():
    inp = household(person("a", 1956, retire=65), taxable=50_000,
                    spending=60_000)
    cmp = C.compare(inp)
    assert cmp.identical
    assert any("money runs out" in f for f in cmp.findings)


def test_unknown_irmaa_finding():
    # Nobody gave IRMAA tiers, so IRMAA is unknown for years with a person
    # aged 65 or more. It is named, and it is not counted as zero.
    inp = household(person("a", 1956, retire=65), traditional={"a": 100_000},
                    taxable=300_000, spending=20_000)
    r = C.compare(inp)
    assert r.results[0].irmaa_unknown_years[0] == 2026
    assert r.results[0].lifetime_irmaa == 0.0
    assert any("IRMAA is not known" in f for f in r.findings)


# ACA: poverty line 15_000 for one person. Subsidy shrinks as income rises.
ACA = H.SubsidyParams(
    fpl_base=15_000, fpl_per_additional=5_000, benchmark_premium_annual=12_000,
    cliff_applies=False, applicable_pct_schedule=((1.0, 0.02), (4.0, 0.085)),
    medicaid_expansion_state=True)


def gap_household():
    """Aged 62 in 2026, retired at 60: gap years 2026 to 2028."""
    return replace(
        household(person("p1", 1964, retire=60, claim=62, ss=20_000),
                  taxable=1_000_000, traditional={"p1": 1_000_000}),
        aca=ACA)


def test_aca_lost_is_zero_for_none_plan():
    r = C.compare(gap_household()).results[0]
    assert r.projection.plan == "none"
    assert [a for a in r.aca_lost[:3]] == [0.0, 0.0, 0.0]
    assert all(a is None for a in r.aca_lost[3:])
    assert r.lifetime_aca_lost == 0.0


def test_aca_lost_is_none_outside_gap_years():
    for r in C.compare(gap_household()).results:
        assert all(a is None for a in r.aca_lost[3:])
        assert all(a is not None for a in r.aca_lost[:3])


def test_aca_lost_is_none_subsidy_minus_this_subsidy():
    cmp = C.compare(gap_household())
    base = by_plan(cmp)["none"].projection.rows
    r = by_plan(cmp)["fill_22"]
    for i in range(3):
        row = r.projection.rows[i]
        want = max(0.0, (base[i].aca_subsidy or 0.0) - (row.aca_subsidy or 0.0))
        assert r.aca_lost[i] == pytest.approx(want)
    assert r.aca_lost[0] > 0
    assert r.lifetime_aca_lost == pytest.approx(
        sum(a for a in r.aca_lost if a is not None))
    assert r.lifetime_aca_lost > 0


def test_aca_lost_matches_what_project_charged():
    # `project` pays the lost subsidy out of balances. Each year's figure
    # must be the one `project` used for its own charge.
    from pf.retirement_plan import _lost_subsidy
    from pf import healthcare as HC
    cmp = C.compare(gap_household())
    base = by_plan(cmp)["none"].projection.rows
    for plan in ("fill_22", "fill_24"):
        r = by_plan(cmp)[plan]
        for i in range(3):
            row = r.projection.rows[i]
            point = HC.subsidy_at(row.tax.aca_magi, 1, ACA)
            assert r.aca_lost[i] == pytest.approx(
                _lost_subsidy(base[i].aca_subsidy, point))


@pytest.fixture
def older_inputs():
    inp = I.from_facts(yaml.safe_load(FIXTURE.read_text()))
    assert not isinstance(inp, list), inp
    return inp


def test_key_years_older_couple(older_inputs):
    cmp = C.compare(older_inputs)
    years = C.key_years(older_inputs, cmp.results[0])
    assert list(years) == sorted(set(years))
    assert years[0] == older_inputs.as_of_year
    assert years[-1] == cmp.results[0].projection.rows[-1].income.year
    # first year; p2 turns 65 (2027); p1 first RMD (2031); p2 first RMD
    # (2037); p1 dies at 82 (2040); first single year (2041); last year
    # (p2 turns 95). Retirement, 63rd, and 65th years of p1 are before 2026.
    assert list(years) == [2026, 2027, 2031, 2037, 2040, 2041, 2057]


def test_sensitivity_reports_six_cases():
    inp = big_trad(heirs=0.40)
    out = C.sensitivity(inp, max(0.0, inp.heirs_rate - C.ALT_HEIRS_RATE_GAP))
    assert len(out) == 6
    assert [g for g, _, _ in out] == [g for g in R.REAL_RETURN_SCENARIOS
                                      for _ in (0, 1)]
    assert [h for _, h, _ in out] == [0.40, pytest.approx(0.30)] * 3
    assert all(w in PLANS for _, _, w in out)


def test_sensitivity_matches_compare():
    inp = big_trad(heirs=0.40)
    out = C.sensitivity(inp, 0.30)
    for g, h, w in out:
        assert w == C.compare(
            replace(inp, real_growth=g, heirs_rate=h)).ranked[0]


def test_sensitivity_says_when_winner_changes():
    # A zero heirs' rate favours doing nothing; a high one favours converting.
    inp = big_trad(heirs=0.45)
    out = C.sensitivity(inp, 0.0)
    winners_by_rate = {h: {w for _, hh, w in out if hh == h} for h in (0.45, 0.0)}
    assert winners_by_rate[0.0] != winners_by_rate[0.45]
    assert len({w for _, _, w in out}) > 1


def test_key_years_skip_rmd_year_for_a_person_with_no_traditional_money(
        older_inputs):
    # p2 has no traditional balance and no pre-tax saving, so p2's first
    # RMD year (2037) is not a key year. p1's (2031) still is.
    from dataclasses import replace
    inp = replace(older_inputs,
                  traditional={"p1": older_inputs.traditional["p1"], "p2": 0.0},
                  savings_split=tuple(s for s in older_inputs.savings_split
                                      if s.owner != "p2"
                                      or s.account_type != "tax_deferred"))
    cmp = C.compare(inp)
    years = C.key_years(inp, cmp.results[0])
    assert 2031 in years and 2037 not in years


def test_key_years_keep_rmd_year_for_a_pre_tax_saver(older_inputs):
    from dataclasses import replace
    inp = replace(older_inputs,
                  traditional={"p1": older_inputs.traditional["p1"], "p2": 0.0},
                  savings_split=(I.SavingsShare("p2", "tax_deferred", 1.0),))
    years = C.key_years(inp, C.compare(inp).results[0])
    assert 2037 in years


# ── money running out comes before money left to heirs ─────────────────


def _fake(plan, heirs, unpaid):
    from types import SimpleNamespace
    return SimpleNamespace(projection=SimpleNamespace(plan=plan),
                           after_tax_to_heirs=heirs, unpaid_spending=unpaid)


def test_rank_puts_least_unpaid_spending_first():
    # fill_12 leaves more to heirs but leaves spending unpaid.
    results = (_fake("none", 100.0, 0.0), _fake("fill_12", 500.0, 2_000.0),
               _fake("fill_22", 50.0, 0.0), _fake("fill_24", 900.0, 9_000.0))
    assert C._rank(results) == ("none", "fill_22", "fill_12", "fill_24")


def test_unpaid_spending_and_first_shortfall_year():
    # Aged 70, spends 60_000 a year from 100_000 of taxable money and a
    # traditional IRA of 100_000. Money runs out in every plan.
    inp = household(person("a", 1956, retire=65), taxable=100_000,
                    traditional={"a": 100_000}, spending=60_000)
    cmp = C.compare(inp)
    for r in cmp.results:
        rows = r.projection.rows
        assert r.unpaid_spending == pytest.approx(
            sum(row.tax.shortfall for row in rows))
        assert r.unpaid_spending > 0
        assert r.first_shortfall_year == next(
            row.income.year for row in rows if row.tax.shortfall > 0)
    unpaid = [by_plan(cmp)[p].unpaid_spending for p in cmp.ranked]
    assert [round(u) for u in unpaid] == sorted(round(u) for u in unpaid)
    assert cmp.findings[0].startswith("Money runs out in every plan.")


def test_no_shortfall_gives_zero_unpaid_and_no_year():
    r = C.compare(big_trad()).results[0]
    assert r.unpaid_spending == 0 and r.first_shortfall_year is None


def test_sensitivity_uses_the_same_ranking():
    inp = household(person("a", 1956, retire=65), taxable=100_000,
                    traditional={"a": 100_000}, spending=60_000)
    for growth, heirs, winner in C.sensitivity(inp, 0.0):
        case = replace(inp, real_growth=growth, heirs_rate=heirs)
        results = C.compare(case).results
        least = min(round(r.unpaid_spending) for r in results)
        assert round(by_plan(C.compare(case))[winner].unpaid_spending) == least


# ── Medicaid in an expansion state ────────────────────────────────────


def medicaid_household(expansion: bool):
    """Aged 62, retired at 60, no income in the no-conversion plan."""
    return replace(
        household(person("p1", 1964, retire=60, claim=70),
                  taxable=1_000_000, traditional={"p1": 1_000_000}),
        aca=replace(ACA, medicaid_expansion_state=expansion))


def test_medicaid_years_in_an_expansion_state():
    for r in C.compare(medicaid_household(True)).results:
        assert r.medicaid_years == (2026, 2027, 2028)


def test_no_medicaid_years_outside_an_expansion_state():
    for r in C.compare(medicaid_household(False)).results:
        assert r.medicaid_years == ()


def test_a_shortfall_of_a_few_cents_is_not_money_running_out(older_inputs):
    from dataclasses import replace as dc_replace
    from pf.retirement_plan import project
    base = project(older_inputs, "none")
    first = base.rows[0]
    tiny = dc_replace(first, tax=dc_replace(first.tax, shortfall=0.3))
    proj = dc_replace(base, rows=(tiny, *base.rows[1:]))
    result = C._result(proj, base, older_inputs.heirs_rate)
    assert result.unpaid_spending == 0
    assert result.first_shortfall_year is None
