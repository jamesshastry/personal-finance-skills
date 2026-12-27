"""Turn a facts file into typed inputs for the retirement tax plan.

`from_facts` returns `Inputs`, or a list of dotted paths for fields that are
needed and missing or not valid. It never guesses a missing fact. Empty is not
zero.

Filing status comes only from whether a `spouse` member exists. Married filing
separately is not supported.

A full retirement age may be a fraction of a year, such as 66.5 or 66 and
8 months (66.6667). It is never looked up here by hand: it comes from the
facts file or from `limits.retirement_ages`.

No clock is read. The first year is the year of `meta.as_of`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from . import facts as _facts
from . import healthcare as _hc
from . import limits as _limits
from . import retirement as _ret
from . import ssa as _ssa

ACCOUNT_TYPES = ("tax_deferred", "roth", "taxable")
NOT_MODELLED = "not_modelled"
SHARE_TOLERANCE = 1e-6
MEDICARE_AGE = 65
FIRST_RMD_BIRTH_YEAR = 1951   # earlier birth years have a different RMD age
DEPENDENT_ROLES = ("dependent",)
#: A dependent counts as a child (for the surviving-spouse status and the ACA
#: household) only while younger than this at the end of the year. The rule
#: for full-time students is left out.
CHILD_AGE_LIMIT = 19
# Cash is not an account type. Cash rows are `taxable` rows with
# `asset_class: cash`, so taxable money is every `taxable` row.
TAXABLE_TYPE = "taxable"
# Types the schema allows. `hsa` and `education` are skipped on purpose.
SCHEMA_ACCOUNT_TYPES = ("taxable", "tax_deferred", "roth", "hsa", "education")
SKIPPED_TYPES = ("hsa", "education")


@dataclass(frozen=True)
class Person:
    id: str
    birth_year: int
    retirement_age: int
    wages: float              # today's dollars per year, until retirement
    claim_age: int
    ss_annual: float          # today's dollars per year from claim_age
    rmd_age: int
    #: The spousal top-up, in today's dollars per year: the spousal amount
    #: less the spouse's own benefit. It is paid from `ss_topup_start_year`,
    #: the later of the spouse's and the worker's claim years. 0 when there
    #: is none.
    ss_topup_annual: float = 0.0
    ss_topup_start_year: int | None = None


@dataclass(frozen=True)
class SavingsShare:
    owner: str
    account_type: str         # "tax_deferred" | "roth" | "taxable"
    share: float


@dataclass(frozen=True)
class Inputs:
    as_of_year: int
    people: tuple[Person, ...]          # primary first
    married: bool
    dependent_birth_years: tuple[int, ...]   # each counts while under 19
    spending: float
    taxable: float                      # taxable + cash rows
    traditional: dict[str, float]       # owner id -> balance
    roth: dict[str, float]
    annual_savings: float
    savings_split: tuple[SavingsShare, ...]
    real_growth: float
    inflation: float
    heirs_rate: float
    state_rate: float
    first_death: tuple[str, int] | None  # (person id, age) or None
    irmaa_joint: list[_hc.IrmaaTier]
    irmaa_single: list[_hc.IrmaaTier]   # [] when not needed
    aca: _hc.SubsidyParams | None       # None when no gap year
    prior_irmaa_magi: dict[int, float]
    #: How the spouse's benefit was set: "own", "spousal" (half the worker's
    #: PIA, reduced for an early claim, is larger), or "own_unchecked" (the
    #: worker's PIA is not on file). None for a single filer.
    spouse_benefit_basis: str | None = None


def _num(value: Any) -> float | None:
    """A number, or None for a missing or non-number value."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _int(value: Any) -> int | None:
    n = _num(value)
    if n is None or n != int(n):
        return None
    return int(n)


def _section(data: dict, name: str) -> dict:
    value = data.get(name)
    return value if isinstance(value, dict) else {}


def _key_int(key: Any) -> int | None:
    try:
        return int(str(key).strip())
    except ValueError:
        return None


def _key_num(key: Any) -> float | None:
    """A statement age key as a number. 66.5 and "66.5" both work."""
    if isinstance(key, bool):
        return None
    try:
        return float(str(key).strip())
    except ValueError:
        return None


def _is_property_row(row: dict) -> bool:
    """True for a row that is property, not an account.

    SCHEMA.md says `tier: illiquid` means property, private investments and
    lockups, and `tier: age_restricted` means retirement accounts. A row with
    no `account_type` is skipped only when its tier is `illiquid` and it is not
    marked `retirement_eligible: true`. Any other row could hold a retirement
    balance, so it must be named.
    """
    return row.get("tier") == "illiquid" and row.get("retirement_eligible") is not True


def _needs_aca(people: list[dict], as_of_year: int) -> bool:
    """True if any person is retired and under 65 in any year from now on."""
    for p in people:
        last_year_under_65 = MEDICARE_AGE - 1
        first_age = max(as_of_year - p["birth_year"], p["retirement_age"])
        if first_age <= last_year_under_65:
            return True
    return False


def from_facts(data: dict) -> Inputs | list[str]:
    """Inputs, or the dotted paths of fields that are needed and missing."""
    problems: list[str] = []

    def need(path: str) -> None:
        if path not in problems:
            problems.append(path)

    def number(section: dict, key: str, path: str) -> float | None:
        value = _num(section.get(key))
        if value is None:
            need(path)
        return value

    meta = _section(data, "meta")
    household = _section(data, "household")
    assumptions = _section(data, "assumptions")
    retirement = _section(data, "retirement")
    ss = _section(data, "social_security")
    plan = _section(data, "retirement_tax_plan")

    # ── year and members ───────────────────────────────────────────────
    as_of = _facts.as_of({"meta": meta})
    if as_of is None:
        need("meta.as_of")
    year = as_of.year if as_of else None

    raw_members = household.get("members")
    members = raw_members if isinstance(raw_members, list) else []
    if not members:
        need("household.members")
    primary_i = spouse_i = None
    member_ids: list[str] = []
    for i, m in enumerate(members):
        m = m if isinstance(m, dict) else {}
        member_ids.append(str(m.get("id")))
        role = m.get("role")
        if role is None:
            need(f"household.members[{i}].role")
        if role == "primary" and primary_i is None:
            primary_i = i
        elif role == "spouse" and spouse_i is None:
            spouse_i = i
    if members and primary_i is None:
        need("household.members")
    married = spouse_i is not None

    def birth_year(i: int) -> int | None:
        by = _int(members[i].get("birth_year"))
        if by is None:
            need(f"household.members[{i}].birth_year")
        elif by < FIRST_RMD_BIRTH_YEAR:
            need(f"household.members[{i}].birth_year")   # born before 1951
            return None
        return by

    dependent_years: list[int] = []
    for i, m in enumerate(members):
        if m.get("role") in DEPENDENT_ROLES:
            by = _int(m.get("birth_year"))
            if by is None and year is not None and _int(m.get("age")) is not None:
                by = year - _int(m.get("age"))
            if by is None:
                need(f"household.members[{i}].birth_year")
            else:
                dependent_years.append(by)

    # ── money fields that are always needed ────────────────────────────
    spending = number(household, "annual_spending", "household.annual_spending")
    state_rate = number(assumptions, "state_tax_rate",
                        "assumptions.state_tax_rate")
    annual_savings = number(retirement, "annual_savings",
                            "retirement.annual_savings")
    real_growth = number(plan, "real_growth_rate",
                         "retirement_tax_plan.real_growth_rate")
    inflation = number(plan, "inflation_rate",
                       "retirement_tax_plan.inflation_rate")
    heirs_rate = number(plan, "heirs_tax_rate",
                        "retirement_tax_plan.heirs_tax_rate")

    irmaa_joint: list[_hc.IrmaaTier] = []
    if assumptions.get("irmaa_tiers"):
        irmaa_joint = _hc.irmaa_tiers_from(assumptions["irmaa_tiers"])
    else:
        need("assumptions.irmaa_tiers")

    # ── people ─────────────────────────────────────────────────────────
    wages_map = plan.get("wages_by_member")
    if not isinstance(wages_map, dict):
        need("retirement_tax_plan.wages_by_member")
        wages_map = {}

    monthly_raw = ss.get("retirement_monthly")
    if not isinstance(monthly_raw, dict) or not monthly_raw:
        need("social_security.retirement_monthly")
        monthly_raw = {}
    # Keys are claim ages. A key may be a fraction, such as a full
    # retirement age of 66.5. 67 and 67.0 are the same key.
    monthly = {_key_num(k): _num(v) for k, v in monthly_raw.items()
               if _key_num(k) is not None}

    claim_age = _int(retirement.get("ss_claim_age"))
    if claim_age is None:
        need("retirement.ss_claim_age")
    retire_age = _int(retirement.get("planned_retirement_age"))
    if retire_age is None:
        need("retirement.planned_retirement_age")

    spouse_retire = spouse_claim = spouse_monthly = spouse_fra_given = None
    if married:
        if plan.get("spouse_full_retirement_age") is not None:
            spouse_fra_given = _num(plan.get("spouse_full_retirement_age"))
            if spouse_fra_given is None:
                need("retirement_tax_plan.spouse_full_retirement_age")
        spouse_retire = _int(plan.get("spouse_retirement_age"))
        if spouse_retire is None:
            need("retirement_tax_plan.spouse_retirement_age")
        spouse_claim = _int(plan.get("spouse_claim_age"))
        if spouse_claim is None:
            need("retirement_tax_plan.spouse_claim_age")
        spouse_monthly = number(ss, "spouse_own_projected_monthly",
                                "social_security.spouse_own_projected_monthly")

    people: list[Person] = []
    gap_people: list[dict] = []

    def build(i: int | None, retirement_age: int | None,
              claim: int | None, annual_ss: float | None,
              topup: float = 0.0, topup_year: int | None = None) -> None:
        if i is None:
            return
        pid = member_ids[i]
        by = birth_year(i)
        wage = _num(wages_map.get(pid))
        if wage is None:
            need(f"retirement_tax_plan.wages_by_member.{pid}")
        ages = _limits.retirement_ages(by)
        if (by is None or retirement_age is None or claim is None
                or annual_ss is None or wage is None or not ages.known):
            return
        people.append(Person(pid, by, retirement_age, wage, claim,
                             annual_ss, ages.rmd_age, topup, topup_year))
        gap_people.append({"birth_year": by, "retirement_age": retirement_age})

    # Primary benefit.
    primary_ss = None
    if primary_i is not None and claim_age is not None:
        direct = monthly.get(claim_age)
        if direct is not None:
            primary_ss = 12 * direct
        else:
            raw_fra = ss.get("full_retirement_age")
            fra = _num(raw_fra)
            if raw_fra is not None and fra is None:
                need("social_security.full_retirement_age")   # not a number
            elif fra is None:
                by = _int(members[primary_i].get("birth_year"))
                fra = _limits.retirement_ages(by).ss_full
                if fra is None:
                    need("social_security.full_retirement_age")
            if fra is not None:
                fra_monthly = monthly.get(fra)
                if fra_monthly is None:
                    need("social_security.retirement_monthly")
                else:
                    primary_ss = 12 * fra_monthly * _ret.benefit_multiplier(
                        claim_age, fra)
    build(primary_i, retire_age, claim_age, primary_ss)

    # Spouse benefit.
    spouse_ss = None
    spouse_basis = None
    topup, topup_year = 0.0, None
    sby = None if spouse_i is None else _int(members[spouse_i].get("birth_year"))
    if spouse_i is not None and spouse_claim is not None \
            and spouse_monthly is not None and sby is not None:
        sfra = (spouse_fra_given if spouse_fra_given is not None
                else _limits.retirement_ages(sby).ss_full)
        if sfra is None:
            if plan.get("spouse_full_retirement_age") is None:
                need("retirement_tax_plan.spouse_full_retirement_age")
        else:
            # The spouse's own benefit is paid from the spouse's claim year.
            # The spousal top-up (the spousal amount less the own benefit)
            # starts only once the worker has filed too. It is cut for the
            # spouse's age in the year it starts. The earnings test is
            # ignored.
            spouse_ss = 12 * spouse_monthly * _ret.benefit_multiplier(
                spouse_claim, sfra)
            pia = _ssa.worker_pia_from_statement(ss)
            pby = (None if primary_i is None
                   else _int(members[primary_i].get("birth_year")))
            if pia is None:
                spouse_basis = "own_unchecked"
            elif pby is not None and claim_age is not None:
                start = max(sby + spouse_claim, pby + claim_age)
                spousal = (12 * _ssa.SPOUSAL_SHARE_OF_PIA * pia
                           * _ssa.spousal_factor(start - sby, sfra))
                if spousal > spouse_ss:
                    topup, topup_year = spousal - spouse_ss, start
                    spouse_basis = "spousal"
                else:
                    spouse_basis = "own"
    build(spouse_i, spouse_retire, spouse_claim, spouse_ss, topup, topup_year)

    # ── balance sheet ──────────────────────────────────────────────────
    rows = household.get("balance_sheet")
    if not isinstance(rows, list) or not rows:
        need("household.balance_sheet")
        rows = []
    taxable = 0.0
    adult_ids = [member_ids[i] for i in (primary_i, spouse_i) if i is not None]
    traditional = {pid: 0.0 for pid in adult_ids}
    roth = {pid: 0.0 for pid in adult_ids}
    for i, row in enumerate(rows):
        row = row if isinstance(row, dict) else {}
        kind = row.get("account_type")
        if kind == TAXABLE_TYPE:
            value = _num(row.get("value"))
            if value is None:
                need(f"household.balance_sheet[{i}].value")
            else:
                taxable += value
        elif kind in ("tax_deferred", "roth"):
            value = _num(row.get("value"))
            if value is None:
                need(f"household.balance_sheet[{i}].value")
            owner = row.get("owner")
            if owner is None or str(owner) not in adult_ids:
                need(f"household.balance_sheet[{i}].owner")
            elif value is not None:
                bucket = traditional if kind == "tax_deferred" else roth
                bucket[str(owner)] += value
        elif kind in SKIPPED_TYPES:
            pass
        elif row.get("value") is not None and (
                kind is not None or not _is_property_row(row)):
            # No type, or a typo: we cannot tell which tax bucket it is in.
            need(f"household.balance_sheet[{i}].account_type")

    # ── savings split ──────────────────────────────────────────────────
    split_raw = plan.get("savings_split")
    shares: list[SavingsShare] = []
    if not isinstance(split_raw, list) or not split_raw:
        need("retirement_tax_plan.savings_split")
    else:
        bad = False
        for j, s in enumerate(split_raw):
            s = s if isinstance(s, dict) else {}
            owner, kind, share = s.get("owner"), s.get("account_type"), _num(
                s.get("share"))
            if owner is None or str(owner) not in member_ids:
                need(f"retirement_tax_plan.savings_split[{j}].owner")
                bad = True
            if kind not in ACCOUNT_TYPES:
                need(f"retirement_tax_plan.savings_split[{j}].account_type")
                bad = True
            if share is None:
                need(f"retirement_tax_plan.savings_split[{j}].share")
                bad = True
            elif share < 0:
                need("retirement_tax_plan.savings_split")   # a negative share
                bad = True
            if not bad:
                shares.append(SavingsShare(str(owner), kind, share))
        if not bad and abs(sum(s.share for s in shares) - 1.0) > SHARE_TOLERANCE:
            need("retirement_tax_plan.savings_split")

    # ── first death ────────────────────────────────────────────────────
    first_death = None
    if married:
        fd = plan.get("first_death")
        if fd == NOT_MODELLED:
            first_death = None
        elif isinstance(fd, dict) and str(fd.get("member")) in [
                member_ids[i] for i in (primary_i, spouse_i) if i is not None] \
                and _int(fd.get("age")) is not None:
            first_death = (str(fd["member"]), _int(fd["age"]))
            # A death year before the first year cannot be modelled.
            fd_by = _int(members[member_ids.index(first_death[0])]
                         .get("birth_year"))
            if year is not None and fd_by is not None \
                    and fd_by + first_death[1] < year:
                need("retirement_tax_plan.first_death")
        else:
            need("retirement_tax_plan.first_death")

    # ── single-filer IRMAA tiers ───────────────────────────────────────
    irmaa_single: list[_hc.IrmaaTier] = []
    if not married or first_death is not None:
        if assumptions.get("irmaa_tiers_single"):
            irmaa_single = _hc.irmaa_tiers_from(
                assumptions["irmaa_tiers_single"])
        else:
            need("assumptions.irmaa_tiers_single")

    # ── ACA ────────────────────────────────────────────────────────────
    aca = None
    if year is not None and _needs_aca(gap_people, year):
        aca = _hc.params_from_assumptions(assumptions)
        for path in aca.missing():
            need(path)

    # ── prior IRMAA MAGI (optional) ────────────────────────────────────
    prior: dict[int, float] = {}
    prior_raw = plan.get("prior_irmaa_magi")
    if prior_raw is not None:
        if not isinstance(prior_raw, dict):
            need("retirement_tax_plan.prior_irmaa_magi")
        else:
            for k, v in prior_raw.items():
                ky, val = _key_int(k), _num(v)
                if ky is None or val is None:
                    need("retirement_tax_plan.prior_irmaa_magi")
                else:
                    prior[ky] = val

    if problems:
        return problems
    return Inputs(
        as_of_year=year,
        people=tuple(people),
        married=married,
        dependent_birth_years=tuple(dependent_years),
        spending=spending,
        taxable=taxable,
        traditional=traditional,
        roth=roth,
        annual_savings=annual_savings,
        savings_split=tuple(shares),
        real_growth=real_growth,
        inflation=inflation,
        heirs_rate=heirs_rate,
        state_rate=state_rate,
        first_death=first_death,
        irmaa_joint=irmaa_joint,
        irmaa_single=irmaa_single,
        aca=aca,
        prior_irmaa_magi=prior,
        spouse_benefit_basis=spouse_basis,
    )
