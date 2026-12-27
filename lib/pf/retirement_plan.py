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
clock and no files. `solve_year` works out one year. `project` runs every
year of one plan, from the `meta.as_of` year to the year the younger person
turns 95, and carries the balances from one year to the next.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from . import federal_return as _fr
from . import healthcare as _hc
from . import rmd as _rmd
from .retirement_plan_inputs import CHILD_AGE_LIMIT, Inputs, Person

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


#: The last row is the year the younger person reaches this age.
HORIZON_AGE = 95
#: After the first death, the survivor files as a qualifying surviving
#: spouse for this many years while a dependent child under 19 is in the
#: household.
QSS_YEARS = 2

FLAG_IRMAA = "irmaa_tier_crossed"
FLAG_ACA = "aca_limit_crossed"
FLAG_MONEY = "money_ran_out"


@dataclass(frozen=True)
class YearIncome:          # what the year brings before conversion and withdrawals
    year: int
    filing: str            # "mfj" | "single" | "qss"
    ages: dict[str, int]   # living people; in the death year, the deceased too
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


# ══ The full projection ════════════════════════════════════════════════


@dataclass(frozen=True)
class YearRow:
    """One year of one plan.

    `irmaa` is 0.0 when nobody is aged 65 or older. It is None only when it
    is unknown: the MAGI from two years before, or the tier list it needs,
    is missing. `aca_subsidy` is None outside gap years. In a gap year it
    is also None when income is under the poverty line, because
    `subsidy_at` gives no figure there (Medicaid or the coverage gap).
    `income.wages` is wages after tax-deferred savings. Known IRMAA and
    any lost ACA subsidy are already paid out of the end balances.
    `aca_gap` is True in a gap year: a living person is retired and under
    65.
    """
    income: YearIncome
    tax: YearTax
    irmaa: float | None          # None = unknown (REQ-013)
    aca_subsidy: float | None    # None = not a gap year
    taxable_end: float
    traditional_end: dict[str, float]
    roth_end: dict[str, float]
    flags: tuple[str, ...]       # "irmaa_tier_crossed", "aca_limit_crossed", "money_ran_out"
    aca_gap: bool = False


@dataclass(frozen=True)
class Projection:
    plan: str
    rows: tuple[YearRow, ...]
    projected_tables: bool       # any year used table_for's projected flag


@dataclass(frozen=True)
class _Death:
    deceased: Person
    survivor: Person
    year: int                    # the deceased is alive for all of this year


def _first_death(inp: Inputs) -> _Death | None:
    if inp.first_death is None:
        return None
    pid, age = inp.first_death
    deceased = [p for p in inp.people if p.id == pid]
    others = [p for p in inp.people if p.id != pid]
    if len(deceased) != 1 or len(others) != 1:
        raise ValueError(f"first death names {pid!r}, which is not one of "
                         "the two adults")
    year = deceased[0].birth_year + age
    if year < inp.as_of_year:
        raise ValueError(f"first death of {pid!r} at age {age} is in {year}, "
                         f"before the first year {inp.as_of_year}")
    return _Death(deceased[0], others[0], year)


def _alive(p: Person, year: int, death: _Death | None) -> bool:
    return death is None or p.id != death.deceased.id or year <= death.year


def _children(inp: Inputs, year: int) -> int:
    """Dependents who are under 19 at the end of the year.

    The rule for full-time students is left out.
    """
    return sum(1 for by in inp.dependent_birth_years
               if year - by < CHILD_AGE_LIMIT)


def _filing(inp: Inputs, year: int, death: _Death | None) -> str:
    """Joint while both live and in the death year. Then qualifying
    surviving spouse for two years while there is a dependent child under
    19, else single."""
    if not inp.married:
        return "single"
    if death is None or year <= death.year:
        return "mfj"
    if _children(inp, year) and year <= death.year + QSS_YEARS:
        return "qss"
    return "single"


def _social_security(inp: Inputs, year: int, death: _Death | None) -> float:
    """Each living person's benefit from their claim age.

    A spouse's own benefit is paid from their claim age. The spousal top-up
    is added from its own start year, once both have filed.

    After the first death, the survivor gets the larger of the two benefits
    that are being paid. The deceased's benefit counts as being paid from the
    year they reached, or would have reached, their claim age. The cut for a
    survivor under full retirement age is left out.
    """
    def paid(p: Person) -> float:
        own = p.ss_annual if year - p.birth_year >= p.claim_age else 0.0
        topup = (p.ss_topup_annual if p.ss_topup_start_year is not None
                 and year >= p.ss_topup_start_year else 0.0)
        return own + topup

    if death is None or year <= death.year:
        return sum(paid(p) for p in inp.people)
    return max(paid(death.survivor), paid(death.deceased))


def _shares(balances: dict[str, float]) -> dict[str, float]:
    """Each owner's part of the total, or nothing when the total is zero."""
    total = sum(balances.values())
    if total <= 0:
        return {k: 0.0 for k in balances}
    return {k: v / total for k, v in balances.items()}


def _tier(magi: float, tiers: list) -> int:
    """IRMAA tier index, with -1 for below the first tier."""
    idx = _hc.irmaa_position(magi, tiers).tier_index
    return -1 if idx is None else idx


def _savings(inp: Inputs, working: list[Person]
             ) -> tuple[dict[str, float], dict[str, float]]:
    """Tax-deferred and Roth savings this year, by owner.

    Only owners who are working this year save. Taxable shares are left
    out: they come from the cash left over at the end of the year.
    """
    tax_deferred: dict[str, float] = {}
    roth: dict[str, float] = {}
    for p in working:
        td = sum(inp.annual_savings * s.share for s in inp.savings_split
                 if s.owner == p.id and s.account_type == "tax_deferred")
        rc = sum(inp.annual_savings * s.share for s in inp.savings_split
                 if s.owner == p.id and s.account_type == "roth")
        # Pre-tax savings cannot be more than the owner's own wages. When
        # they would be, they are cut to the wages. No finding is made.
        td = min(td, p.wages)
        if td:
            tax_deferred[p.id] = td
        if rc:
            roth[p.id] = rc
    return tax_deferred, roth


def project(inp: Inputs, plan: str) -> Projection:
    """Every year of one plan, from the as-of year to the year the younger
    person turns 95.

    Each year, in order:
    1. Build the year's income from the balances at the start of the year.
       Each owner's RMD uses their own balance at the end of last year.
    2. Solve the year with `solve_year`.
    3. Take the withdrawals out. Move the conversion from each owner's
       traditional account to that owner's Roth.
    4. Add any cash left after spending, Roth savings, and tax to taxable
       money. Taxable savings show up here, not as a separate step.
    5. Add the tax-deferred and Roth savings. Grow every account by the
       real growth rate.

    Savings are paid out of wages, and `spending` is spending only. While
    an owner is alive and younger than their retirement age, their
    tax-deferred shares come out of wages before tax, so they lower AGI.
    Their Roth shares are paid from cash: `solve_year` is told to fund
    spending plus Roth savings, and takes money out of accounts if it must.
    Taxable shares are not added on their own. They are part of the cash
    left over, which goes to taxable money.

    `solve_year` sees totals. Money taken from the traditional or Roth
    accounts, and the conversion, is split across owners in proportion to
    their balances.

    IRMAA and lost ACA subsidy are paid like spending, so they lower the
    end balances. Known IRMAA is added to the year's outlay; unknown IRMAA
    (None) is not. In a gap year, a plan other than `none` also pays the
    subsidy it loses against the `none` plan in the same year:
    max(0, subsidy under `none` - subsidy under this plan). To find it,
    `project` first runs the `none` plan. The `none` plan loses nothing.

    In a year that runs short, the Roth saving is skipped first. The
    shortfall left is unpaid spending, IRMAA, or lost subsidy.

    After the first death, the deceased's accounts move to the survivor at
    the start of the next year. The survivor's age then sets the RMD. A
    death year before the first year is refused.
    """
    if plan not in PLANS:
        raise ValueError(f"unknown plan {plan!r}; expected one of {PLANS}")
    death = _first_death(inp)
    first = inp.as_of_year
    last = max(first, max(p.birth_year for p in inp.people) + HORIZON_AGE)

    taxable = inp.taxable
    traditional = dict(inp.traditional)
    roth = dict(inp.roth)
    for p in inp.people:
        traditional.setdefault(p.id, 0.0)
        roth.setdefault(p.id, 0.0)

    # The lost subsidy is measured against the no-conversion plan.
    baseline: dict[int, float | None] = {}
    if plan != "none":
        baseline = {r.income.year: r.aca_subsidy
                    for r in project(inp, "none").rows}

    rows: list[YearRow] = []
    projected = False
    last_gap_over: bool | None = None    # None: no gap year yet
    for year in range(first, last + 1):
        projected = projected or _fr.table_for(year)[1]

        # All accounts pass to the survivor the year after the death.
        if death is not None and year > death.year:
            d, s = death.deceased.id, death.survivor.id
            traditional[s] += traditional[d]
            roth[s] += roth[d]
            traditional[d] = roth[d] = 0.0

        living = [p for p in inp.people if _alive(p, year, death)]
        ages = {p.id: year - p.birth_year for p in living}
        filing = _filing(inp, year, death)

        rmds = {p.id: _rmd.rmd(traditional[p.id], ages[p.id])
                for p in living if ages[p.id] >= p.rmd_age}
        working = [p for p in living if ages[p.id] < p.retirement_age]
        gross_wages = sum(p.wages for p in working)
        tax_deferred_savings, roth_savings = _savings(inp, working)
        wages = gross_wages - sum(tax_deferred_savings.values())
        ss = _social_security(inp, year, death)
        inc = YearIncome(year=year, filing=filing, ages=ages, wages=wages,
                         social_security=ss, rmd=sum(rmds.values()),
                         taxable_available=taxable)

        for pid, amount in rmds.items():
            traditional[pid] -= amount

        # IRMAA is set by MAGI from two years ago, so it is known before
        # the year is solved. It is paid like spending. Unknown IRMAA is
        # not paid; the report lists those years.
        irmaa = _irmaa_cost(inp, year, ages, filing, rows)
        roth_saving = sum(roth_savings.values())
        base_outlay = inp.spending + roth_saving + (irmaa or 0.0)

        # Lost ACA subsidy is paid like spending too. Paying it can take
        # more from the traditional account, which raises MAGI and loses
        # more subsidy, so solve again until it stops moving.
        size = _gap_household_size(inp, year, living, ages)
        lost = 0.0
        for _ in range(MAX_PASSES):
            tax = solve_year(inc, plan, base_outlay + lost,
                             sum(traditional.values()), sum(roth.values()), inp)
            point = (None if size is None
                     else _hc.subsidy_at(tax.aca_magi, size, inp.aca))
            want = _lost_subsidy(baseline.get(year), point)
            if abs(want - lost) < TOLERANCE:
                break
            lost = want
        else:
            # Out of passes: solve once more so the payment and the tax
            # agree with each other.
            tax = solve_year(inc, plan, base_outlay + lost,
                             sum(traditional.values()), sum(roth.values()), inp)
            point = (None if size is None
                     else _hc.subsidy_at(tax.aca_magi, size, inp.aca))
        outlay = base_outlay + lost

        # Take money out of each account, owner by owner.
        taxable -= tax.taxable_withdrawal
        trad_share = _shares(traditional)
        roth_share = _shares(roth)
        for pid in traditional:
            out = (tax.traditional_withdrawal + tax.conversion) * trad_share[pid]
            traditional[pid] -= out
        for pid in roth:
            roth[pid] -= tax.roth_withdrawal * roth_share[pid]
        for pid in traditional:
            roth[pid] = roth.get(pid, 0.0) + tax.conversion * trad_share[pid]

        # Cash left after spending, savings, and all tax goes to taxable
        # money. In a short year there is none.
        cash_in = (inc.wages + inc.social_security + inc.rmd
                   + tax.taxable_withdrawal + tax.traditional_withdrawal
                   + tax.roth_withdrawal)
        cash_out = (outlay + tax.federal_tax + tax.state_tax
                    + tax.penalty)
        taxable += max(0.0, cash_in - cash_out)

        # In a short year, the Roth saving is what gets skipped first, so
        # the shortfall left is unpaid spending, IRMAA, or subsidy.
        skipped = min(roth_saving, tax.shortfall)
        if skipped:
            tax = replace(tax, shortfall=tax.shortfall - skipped)
        kept = 1 - skipped / roth_saving if roth_saving else 0.0

        # Tax-deferred and Roth savings go to the owner's account.
        for pid, amount in tax_deferred_savings.items():
            traditional[pid] = traditional.get(pid, 0.0) + amount
        for pid, amount in roth_savings.items():
            roth[pid] = roth.get(pid, 0.0) + amount * kept

        # Grow. Never let a balance go below zero.
        g = 1 + inp.real_growth
        taxable = max(0.0, taxable) * g
        traditional = {k: max(0.0, v) * g for k, v in traditional.items()}
        roth = {k: max(0.0, v) * g for k, v in roth.items()}

        # The ACA flag marks the gap year where income first goes over the
        # limit: the subsidy is 0 now and was not 0 in the last gap year.
        aca_over = point is not None and point.subsidy == 0
        aca_crossed = aca_over and last_gap_over is not True
        if point is not None:
            last_gap_over = aca_over
        flags = tuple(name for name, on in (
            (FLAG_IRMAA, _irmaa_crossed(inp, year, ages, filing, tax, rows)),
            (FLAG_ACA, aca_crossed),
            (FLAG_MONEY, tax.shortfall > 0)) if on)
        rows.append(YearRow(
            income=inc, tax=tax, irmaa=irmaa,
            aca_subsidy=None if point is None else point.subsidy,
            taxable_end=taxable, traditional_end=dict(traditional),
            roth_end=dict(roth), flags=flags, aca_gap=size is not None))

    return Projection(plan=plan, rows=tuple(rows), projected_tables=projected)


def _magi_and_filing(inp: Inputs, y: int, rows: list[YearRow],
                     filing_now: str) -> tuple[float | None, str]:
    """IRMAA MAGI and filing status for an earlier year `y`.

    A year in the projection uses its row. A year before the first row
    uses `prior_irmaa_magi` and the first row's filing status.
    """
    if y >= inp.as_of_year:
        row = rows[y - inp.as_of_year]
        return row.tax.irmaa_magi, row.income.filing
    first_filing = rows[0].income.filing if rows else filing_now
    return inp.prior_irmaa_magi.get(y), first_filing


def _tiers_for(inp: Inputs, status: str) -> list:
    """Joint tiers for "mfj", single tiers for "single" and "qss"."""
    return inp.irmaa_joint if status == "mfj" else inp.irmaa_single


def _irmaa_cost(inp: Inputs, year: int, ages: dict[str, int], filing: str,
                rows: list[YearRow]) -> float | None:
    """This year's IRMAA for the household.

    IRMAA is charged for each person aged 65 or older. It uses the MAGI from
    two years before and the tiers for that year's filing status. A missing
    MAGI or an empty tier list gives None: unknown, not zero. With nobody
    aged 65 or older it is 0.
    """
    seniors = sum(1 for a in ages.values() if a >= _hc.MEDICARE_AGE)
    if not seniors:
        return 0.0
    magi, status = _magi_and_filing(
        inp, year - _hc.IRMAA_LOOKBACK_YEARS, rows, filing)
    tiers = _tiers_for(inp, status)
    if magi is None or not tiers:
        return None
    per_person = _hc.irmaa_position(magi, tiers).surcharge_monthly_per_person
    return 12 * per_person * seniors


def _irmaa_crossed(inp: Inputs, year: int, ages: dict[str, int], filing: str,
                   tax: YearTax, rows: list[YearRow]) -> bool:
    """Whether this year's MAGI crossed into a higher IRMAA tier.

    True when this year's MAGI is in a higher tier than last year's, both
    read with this year's tiers, and this year's MAGI will set IRMAA for
    someone, that is, someone alive now will be 65 or older two years from
    now. A crossing that never sets anyone's IRMAA is not flagged.
    """
    tiers = _tiers_for(inp, filing)
    counts_later = any(a + _hc.IRMAA_LOOKBACK_YEARS >= _hc.MEDICARE_AGE
                       for a in ages.values())
    last_magi, _ = _magi_and_filing(inp, year - 1, rows, filing)
    if not tiers or not counts_later or last_magi is None:
        return False
    return _tier(tax.irmaa_magi, tiers) > _tier(last_magi, tiers)


def _gap_household_size(inp: Inputs, year: int, living: list[Person],
                        ages: dict[str, int]) -> int | None:
    """Household size for the ACA in a gap year, or None if it is not one.

    A gap year is a year when a living person is retired and under 65. The
    household is the living adults plus the dependents under 19 that year.
    """
    gap = any(p.retirement_age <= ages[p.id] < _hc.MEDICARE_AGE for p in living)
    if not gap:
        return None
    if inp.aca is None:
        raise ValueError(f"{year} is a gap year but there are no ACA inputs")
    return len(living) + _children(inp, year)


def _lost_subsidy(baseline: float | None, point: _hc.SubsidyPoint | None) -> float:
    """Subsidy this plan loses against the `none` plan in a gap year.

    A None subsidy (income under the poverty line) counts as 0 on both
    sides. Medicaid is not modelled.
    """
    if point is None:
        return 0.0
    return max(0.0, (baseline or 0.0) - (point.subsidy or 0.0))
