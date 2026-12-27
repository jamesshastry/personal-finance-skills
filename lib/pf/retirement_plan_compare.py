"""Compare the four retirement plans, rank them, and pick the key years.

The one idea: plans are ranked by the money left to heirs after tax, not by
the tax paid along the way. Tax paid in different years is not the same
size of cost, and the plans end with different balances. Every plan tries
to pay the same spending, so the end balances can be compared fairly.

When money runs out, a plan does not pay all of its spending. A plan that
leaves spending unpaid is not better because its heirs get more. So plans
are ranked first by the spending they leave unpaid (least first), then by
the money left to heirs, then in PLANS order.

`compare` runs every plan with `project` and adds up the totals.
`key_years` picks the few years the report prints. `sensitivity` reruns
the comparison at other growth and heirs' tax rates to see if the winner
holds. This module returns data and plain findings. It prints nothing.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from . import retirement as _retire
from .retirement_plan import (FLAG_ACA, FLAG_IRMAA, FLAG_MONEY, PLANS,
                              Projection, project)
from .retirement_plan_inputs import Inputs

# The second heirs' tax rate is the first one minus this gap, never below 0.
# Callers work it out. The report states it.
ALT_HEIRS_RATE_GAP = 0.10

BASE_PLAN = PLANS[0]   # "none": the plan the others are measured against


@dataclass(frozen=True)
class PlanResult:
    projection: Projection
    aca_lost: tuple[float | None, ...]   # per row, vs the none plan; None = no gap year
    lifetime_tax: float                  # federal + state + penalty
    lifetime_irmaa: float                # known years only
    irmaa_unknown_years: tuple[int, ...]
    lifetime_aca_lost: float
    heirs_tax: float                     # traditional_end total x heirs_rate
    after_tax_to_heirs: float            # taxable + roth + traditional x (1 - heirs_rate)
    flagged_years: tuple[int, ...]
    unpaid_spending: float = 0.0         # sum of each year's shortfall
    first_shortfall_year: int | None = None
    #: Gap years where the lost subsidy is not counted: the state expanded
    #: Medicaid and the no-conversion plan is under the poverty line, so it
    #: would be on Medicaid. Empty outside an expansion state.
    medicaid_years: tuple[int, ...] = ()


@dataclass(frozen=True)
class Comparison:
    results: tuple[PlanResult, ...]      # PLANS order
    ranked: tuple[str, ...]              # best first: least unpaid, then most to heirs
    identical: bool                      # no traditional balance and no tax-deferred savings
    findings: list[str]


def _aca_lost(rows, base_rows, is_base: bool) -> tuple[float | None, ...]:
    """Subsidy lost against the `none` plan, year by year.

    None when neither plan has a subsidy figure (not a gap year, or income
    under the poverty line). The `none` plan loses nothing.
    """
    out: list[float | None] = []
    for row, base in zip(rows, base_rows):
        if row.aca_subsidy is None and base.aca_subsidy is None:
            out.append(None)
        elif is_base:
            out.append(0.0)
        else:
            # Same rule as `project`: a missing figure counts as 0 on both
            # sides, so the loss is the whole `none` subsidy if this plan
            # has none.
            out.append(max(0.0, (base.aca_subsidy or 0.0)
                           - (row.aca_subsidy or 0.0)))
    return tuple(out)


def _medicaid_years(base: Projection, expansion: bool | None) -> tuple[int, ...]:
    """Gap years where the no-conversion plan would be on Medicaid."""
    if expansion is not True:
        return ()
    return tuple(r.income.year for r in base.rows
                 if r.aca_gap and r.aca_subsidy is None)


def _result(proj: Projection, base: Projection, heirs_rate: float,
            expansion: bool | None = None) -> PlanResult:
    rows = proj.rows
    aca = _aca_lost(rows, base.rows, proj.plan == BASE_PLAN)
    last = rows[-1]
    traditional = sum(last.traditional_end.values())
    other = last.taxable_end + sum(last.roth_end.values())
    return PlanResult(
        projection=proj,
        aca_lost=aca,
        lifetime_tax=sum(r.tax.federal_tax + r.tax.state_tax + r.tax.penalty
                         for r in rows),
        lifetime_irmaa=sum(r.irmaa for r in rows if r.irmaa is not None),
        irmaa_unknown_years=tuple(r.income.year for r in rows if r.irmaa is None),
        lifetime_aca_lost=sum(a for a in aca if a is not None),
        heirs_tax=traditional * heirs_rate,
        after_tax_to_heirs=other + traditional * (1 - heirs_rate),
        flagged_years=tuple(r.income.year for r in rows
                            if FLAG_IRMAA in r.flags or FLAG_ACA in r.flags),
        # Whole dollars, so a shortfall of a few cents (float noise from
        # the year solver) never counts as money running out.
        unpaid_spending=float(round(sum(r.tax.shortfall for r in rows))),
        first_shortfall_year=next((r.income.year for r in rows
                                   if r.tax.shortfall >= 0.5), None),
        medicaid_years=_medicaid_years(base, expansion),
    )


def _rank(results: tuple[PlanResult, ...]) -> tuple[str, ...]:
    """Best first: the least unpaid spending, then the most left to heirs
    after tax. A tie keeps the PLANS order. Unpaid spending is already in
    whole dollars, so float noise cannot change the order."""
    order = sorted(range(len(results)),
                   key=lambda i: (results[i].unpaid_spending,
                                  -results[i].after_tax_to_heirs, i))
    return tuple(results[i].projection.plan for i in order)


def _is_identical(inp: Inputs) -> bool:
    no_balance = sum(inp.traditional.values()) == 0
    no_deferred = not any(s.account_type == "tax_deferred" and s.share > 0
                          for s in inp.savings_split)
    return no_balance and (no_deferred or inp.annual_savings == 0)


def _money(x: float) -> str:
    return f"${x:,.0f}"


def compare(inp: Inputs) -> Comparison:
    """Run all four plans and rank them by money left to heirs after tax."""
    projections = [project(inp, plan) for plan in PLANS]
    base = projections[0]
    expansion = inp.aca.medicaid_expansion_state if inp.aca else None
    results = tuple(_result(p, base, inp.heirs_rate, expansion)
                    for p in projections)
    ranked = _rank(results)
    identical = _is_identical(inp)

    findings: list[str] = []
    if identical:
        findings.append("All four plans are the same: there is no traditional "
                        "money and no tax-deferred saving. The ranking is "
                        "skipped.")
    else:
        by_plan = {r.projection.plan: r for r in results}
        win = by_plan[ranked[0]]
        if win.unpaid_spending > 0:
            findings.append(f"Money runs out in every plan. {ranked[0]} "
                            "leaves the least spending unpaid: "
                            f"{_money(win.unpaid_spending)} in all, from "
                            f"{win.first_shortfall_year}.")
        elif ranked[0] == BASE_PLAN:
            findings.append("No conversion plan beats doing nothing. The "
                            "none plan leaves the most to heirs after tax.")
        else:
            more = win.after_tax_to_heirs - by_plan[BASE_PLAN].after_tax_to_heirs
            findings.append(f"{ranked[0]} leaves the most to heirs after tax: "
                            f"{_money(more)} more than none.")
    for r in results:
        plan = r.projection.plan
        for row in r.projection.rows:
            if FLAG_MONEY in row.flags:
                findings.append(f"In the {plan} plan, money runs out in "
                                f"{row.income.year}.")
                break
    unknown = results[0].irmaa_unknown_years
    if unknown:
        findings.append("Medicare IRMAA is not known for "
                        f"{', '.join(str(y) for y in unknown)}. It is left "
                        "out of the totals, not counted as zero.")
    return Comparison(results=results, ranked=ranked, identical=identical,
                      findings=findings)


def key_years(inp: Inputs, result: PlanResult) -> tuple[int, ...]:
    """The years the report prints, sorted, each once.

    These are: the first year; each person's retirement year and years of
    turning 63 and 65; each owner's first RMD year (only for a person with
    traditional money or pre-tax saving at the start); the first-death year;
    the first single-filing year; and the last year. Years outside the
    projection are dropped.
    """
    rows = result.projection.rows
    in_rows = {r.income.year for r in rows}
    first, last = rows[0].income.year, rows[-1].income.year
    death_year = None
    if inp.first_death is not None:
        pid, age = inp.first_death
        death_year = next(p.birth_year for p in inp.people if p.id == pid) + age

    wanted = [first, last]
    for p in inp.people:
        wanted += [p.birth_year + p.retirement_age, p.birth_year + 63,
                   p.birth_year + 65]
        rmd_year = max(first, p.birth_year + p.rmd_age)
        died_before = (death_year is not None and inp.first_death[0] == p.id
                       and death_year < rmd_year)
        # No traditional money at the start and no pre-tax saving: this
        # person never has an RMD of their own, so the year is not key.
        has_traditional = inp.traditional.get(p.id, 0.0) > 0 or any(
            s.owner == p.id and s.account_type == "tax_deferred"
            and s.share > 0 for s in inp.savings_split)
        if has_traditional and not died_before:
            wanted.append(rmd_year)
    if death_year is not None:
        wanted.append(death_year)
    single = next((r.income.year for r in rows if r.income.filing == "single"),
                  None)
    if single is not None:
        wanted.append(single)
    return tuple(sorted({y for y in wanted if y in in_rows}))


def sensitivity(inp: Inputs, alt_heirs_rate: float
                ) -> tuple[tuple[float, float, str], ...]:
    """The winner at each growth rate and each of two heirs' tax rates.

    Returns (growth, heirs_rate, winner), growth in the outer loop.
    """
    out = []
    for growth in _retire.REAL_RETURN_SCENARIOS:
        for heirs in (inp.heirs_rate, alt_heirs_rate):
            case = replace(inp, real_growth=growth, heirs_rate=heirs)
            out.append((growth, heirs, compare(case).ranked[0]))
    return tuple(out)
