"""One year of one Roth conversion plan, worked out as one whole.

The one idea: the conversion, the withdrawals that pay for spending and tax,
and the tax itself depend on each other. A bigger conversion can make more
Social Security taxable. A traditional withdrawal is itself taxable. So they
are solved together, pass after pass, until taxable income stops moving.

"Fill to X%" means the conversion that brings taxable income to the top of
the X% bracket after all other income. It is never more than the traditional
money left after spending, and never below zero.

All money is in today's dollars. Brackets and the standard deduction stay at
the table year in real terms. The Social Security base amounts are fixed in
law, so they shrink each year by the inflation rate.

This module refuses a plan or filing status it does not know. It reads no
clock and no files. Social Security, the RMD, and the balances come from the
caller.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import federal_return as _fr
from .retirement_plan_inputs import Inputs

PLANS: tuple[str, ...] = ("none", "fill_12", "fill_22", "fill_24")
TARGET_RATE: dict[str, float] = {"fill_12": 0.12, "fill_22": 0.22, "fill_24": 0.24}

#: Filing statuses a plan year can use. Married filing separately is not
#: supported (see retirement_plan_inputs).
FILING_STATUSES = ("mfj", "single", "qss")

#: §72(t)(1): 10% additional tax on a traditional withdrawal before 59½.
EARLY_WITHDRAWAL_PENALTY = 0.10
#: Ages are age at the end of the year. A person aged 60 at year end has
#: passed 59½. Someone aged 59 may not have, so 60 is the safe line.
PENALTY_FREE_AGE = 60

#: The most passes of the solve loop. Each pass shrinks the error by about
#: the marginal tax rate, so a few passes are usually enough.
MAX_PASSES = 50
#: The loop stops when taxable income and the traditional withdrawal each
#: move by less than this many dollars in one pass.
TOLERANCE = 0.50
#: Bisection stops when the search range is this narrow, in dollars.
SEARCH_STEP = 0.001
#: Slack in dollars when comparing two tax amounts, so float rounding cannot
#: block a conversion whose extra tax is zero.
_FLOAT_SLACK = 1e-6


@dataclass(frozen=True)
class YearIncome:          # what the year brings before conversion and withdrawals
    year: int
    filing: str            # "mfj" | "single" | "qss"
    ages: dict[str, int]   # living people only
    wages: float
    social_security: float
    rmd: float
    taxable_available: float


@dataclass(frozen=True)
class YearTax:
    conversion: float
    traditional_withdrawal: float  # beyond the RMD, for spending or tax
    taxable_withdrawal: float
    roth_withdrawal: float
    ss_taxable: float
    agi: float
    taxable_income: float
    federal_tax: float
    state_tax: float
    penalty: float
    irmaa_magi: float      # = agi
    aca_magi: float        # = agi + social_security - ss_taxable
    shortfall: float       # spending + tax not covered by any account


@dataclass(frozen=True)
class _Tax:
    """Tax for one choice of conversion and traditional withdrawal."""
    ss_taxable: float
    agi: float
    taxable_income: float
    federal: float
    state: float
    penalty: float

    @property
    def total(self) -> float:
        return self.federal + self.state + self.penalty


@dataclass(frozen=True)
class _Paid:
    taxable: float
    traditional: float
    roth: float
    shortfall: float


def bracket_top(plan: str, filing: str, table: _fr.FederalYear) -> float:
    """Upper bound of the bracket whose rate is the plan's target rate."""
    rate = TARGET_RATE[plan]
    group = _fr._group(filing)
    for r, upper in table.brackets[group]:
        if math.isclose(r, rate) and upper is not None:
            return float(upper)
    raise ValueError(f"no {rate:.0%} bracket with a top in the {table.tax_year} "
                     f"{group} table")


def _largest(fits, hi: float) -> float:
    """The largest x in [0, hi] with fits(x) true. fits(0) must be true and
    fits must turn false only once as x grows."""
    if fits(hi):
        return hi
    lo = 0.0
    while hi - lo > SEARCH_STEP:
        mid = (lo + hi) / 2
        if fits(mid):
            lo = mid
        else:
            hi = mid
    return lo


def solve_year(inc: YearIncome, plan: str, spending: float,
               traditional_available: float, roth_available: float,
               inp: Inputs) -> YearTax:
    """Conversion, withdrawals, and tax for one year of one plan.

    `traditional_available` is traditional money that can still be taken
    this year, after the RMD. `spending` is the year's spending. Money that
    is left after spending and tax is not reported here; the caller adds it
    to taxable money.

    Spending and all tax are paid from taxable money first, then from the
    traditional account, then from Roth. A traditional withdrawal is grossed
    up for its own tax and any penalty. Before 59½, the conversion is cut so
    its tax fits in the taxable money left. Whatever no account can pay is
    the shortfall.
    """
    if plan not in PLANS:
        raise ValueError(f"unknown plan {plan!r}; expected one of {PLANS}")
    if inc.filing not in FILING_STATUSES:
        raise ValueError(f"unknown filing status {inc.filing!r}; "
                         f"expected one of {FILING_STATUSES}")

    table, _projected = _fr.table_for(inc.year)
    group = _fr._group(inc.filing)
    ss_group = "mfj" if inc.filing == "mfj" else "single"
    seniors = sum(1 for a in inc.ages.values() if a >= _fr.SENIOR_AGE)
    extra_each = (table.additional_standard_married if inc.filing in ("mfj", "qss")
                  else table.additional_standard_unmarried)
    base_deduction = table.standard_deduction[group] + seniors * extra_each
    base_scale = 1 / (1 + inp.inflation) ** (inc.year - inp.as_of_year)
    early = not any(a >= PENALTY_FREE_AGE for a in inc.ages.values())
    top = bracket_top(plan, inc.filing, table) if plan in TARGET_RATE else None
    cash_in = inc.wages + inc.social_security + inc.rmd

    def tax_for(conversion: float, withdrawal: float) -> _Tax:
        other = inc.wages + inc.rmd + conversion + withdrawal
        ss_taxable = _fr.taxable_social_security(
            inc.social_security, other, 0.0, 0.0, ss_group, base_scale=base_scale)
        agi = other + ss_taxable
        deduction = base_deduction + _fr.senior_deduction(
            year=inc.year, status=inc.filing, magi=agi, seniors=seniors)
        ti = max(0.0, agi - deduction)
        return _Tax(
            ss_taxable=ss_taxable, agi=agi, taxable_income=ti,
            federal=_fr.regular_tax(ti, 0.0, inc.filing, table),
            state=inp.state_rate * ti,
            penalty=EARLY_WITHDRAWAL_PENALTY * withdrawal if early else 0.0)

    def conversion_for(withdrawal: float) -> float:
        # Spending comes first: the conversion only uses what is left.
        room = max(0.0, traditional_available - withdrawal)
        if top is None or room <= 0:
            return 0.0
        if tax_for(0.0, withdrawal).taxable_income >= top:
            return 0.0
        conversion = _largest(
            lambda c: tax_for(c, withdrawal).taxable_income <= top, room)
        if early:
            # Before 59½ the conversion's own tax must fit in the taxable
            # money left after spending and the other tax.
            base = tax_for(0.0, withdrawal)
            need = max(0.0, spending + base.total - cash_in)
            left = max(0.0, inc.taxable_available - need)
            conversion = _largest(
                lambda c: tax_for(c, withdrawal).total - base.total <= left + _FLOAT_SLACK,
                conversion)
        return conversion

    def pay(total_tax: float) -> _Paid:
        need = max(0.0, spending + total_tax - cash_in)
        from_taxable = min(need, max(0.0, inc.taxable_available))
        left = need - from_taxable
        from_traditional = min(left, max(0.0, traditional_available))
        left -= from_traditional
        from_roth = min(left, max(0.0, roth_available))
        return _Paid(from_taxable, from_traditional, from_roth, left - from_roth)

    withdrawal = 0.0
    previous_ti: float | None = None
    for _ in range(MAX_PASSES):
        conversion = conversion_for(withdrawal)
        tax = tax_for(conversion, withdrawal)
        paid = pay(tax.total)
        settled = (previous_ti is not None
                   and abs(tax.taxable_income - previous_ti) < TOLERANCE
                   and abs(paid.traditional - withdrawal) < TOLERANCE)
        previous_ti = tax.taxable_income
        withdrawal = paid.traditional
        if settled:
            break
    # If the loop ran out of passes without settling, the last pass is still
    # returned. A test runs this path with MAX_PASSES set to 1. Every amount
    # below stays inside what each account holds either way.

    # Report the tax for the last withdrawal, so AGI, tax, and penalty agree
    # with each other. The payments come from the pass before. When the loop
    # settled, cash in and cash out agree to within TOLERANCE.
    conversion = conversion_for(withdrawal)
    tax = tax_for(conversion, withdrawal)
    return YearTax(
        conversion=conversion,
        traditional_withdrawal=withdrawal,
        taxable_withdrawal=paid.taxable,
        roth_withdrawal=paid.roth,
        ss_taxable=tax.ss_taxable,
        agi=tax.agi,
        taxable_income=tax.taxable_income,
        federal_tax=tax.federal,
        state_tax=tax.state,
        penalty=tax.penalty,
        irmaa_magi=tax.agi,
        aca_magi=tax.agi + inc.social_security - tax.ss_taxable,
        shortfall=paid.shortfall,
    )
