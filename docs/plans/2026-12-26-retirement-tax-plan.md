# Retirement Tax Plan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use 10x-engineer:subagent-driven-development or 10x-engineer:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the `retirement-tax-plan` skill, which compares four Roth conversion plans year by
year and ranks them by money left to heirs after tax.

**Architecture:** A pure engine in `lib/pf/retirement_plan.py` works out each year of each plan,
reusing the bracket, Social Security, IRMAA, and ACA code that already exists. A separate
`lib/pf/retirement_plan_inputs.py` turns the facts file into a typed `Inputs` value and lists
missing conditional fields. A cited RMD table lives in `lib/pf/rmd.py`. The skill's `run.py`
renders the report through the shared runner.

**Tech Stack:** Python ≥3.10, PyYAML, pytest, `uv run` with PEP 723 script headers. Git (not
Sapling).

**Spec:** `docs/specs/2026-12-26-retirement-tax-plan-design.md` (spec ID
`personal-finance-skills-retirement-tax-plan`, approved 2026-12-26). Read it before each task.

## Global Constraints

- Follow `CONTRIBUTING.md` and `AGENTS.md`. Plain, simple English in docs, comments, and report text.
- Modules return dataclasses with findings, never formatted report strings. No module reads the
  system clock; the year comes from `meta.as_of`.
- Import, never restate: reuse `federal_return.table_for`, `regular_tax`,
  `taxable_social_security`; `healthcare.params_from_assumptions`, `subsidy_at`,
  `irmaa_position`, `IRMAA_LOOKBACK_YEARS`, `MEDICARE_AGE`; `limits.retirement_ages`;
  `retirement.benefit_multiplier`, `retirement.REAL_RETURN_SCENARIOS`. Never call
  `federal_return.compute`.
- An unknown cost is never counted as zero. `null` means nobody looked.
- All money is in today's dollars (`T.BASIS_REAL`).
- Plans, in this order: `none`, `fill_12`, `fill_22`, `fill_24`.
- No real household numbers anywhere. Fixtures are made up.
- Test command: `uv run --with pytest --with pyyaml pytest <path> -q`. Full suite:
  `uv run --with pytest --with pyyaml pytest -q`.
- Golden regeneration: `PF_UPDATE_GOLDEN=1 uv run --with pytest --with pyyaml pytest tests/test_skill_golden.py -q`,
  then read every diff before committing.
- Commits: `git add <files>` then `git commit -m "..."` naming only the task's files. The
  gitleaks hook treats the word for a household person followed directly by a number as an
  account number; write "person aged 65" instead.

## Review Focus

1. **A single filer (no `spouse` member).** Expect single brackets, single IRMAA tiers, no
   first-death logic, and no spouse fields required. Test in Task 3 and Task 5.
2. **Money runs out.** Spending larger than all accounts must never drive a balance below zero
   or crash. Expect balances floored at 0, the unpaid amount recorded, and a flag naming the
   first year money runs out. Test in Task 5.
3. **A person already past RMD age at `meta.as_of`** (born 1951–1955). Expect an RMD in the
   first row, using the current balance as the prior year-end. Test in Task 5.
4. **Years after the latest tax table.** Expect `table_for`'s projected flag to reach the report
   as one note, not one note per year. Test in Task 7.
5. **A claim age that is not a key in `social_security.retirement_monthly`** (for example 65).
   Expect the FRA figure scaled by `benefit_multiplier`, not a stop and not a guess. Test in
   Task 3.

## Requirements Trace

| ID | Owning task(s) | Proposed evidence |
|---|---|---|
| REQ-001 | 6, 7 | `test_compare_returns_four_plans_in_order`; golden reports (example and older couple) |
| REQ-002 | 5, 7 | `test_horizon_runs_to_younger_persons_95th_year`; `test_structured_output_has_every_row` |
| REQ-003 | 4 | `test_fill_*` cases in `tests/test_retirement_plan.py` |
| REQ-004 | 5 | `test_irmaa_uses_magi_from_two_years_earlier`; `test_bigger_conversion_loses_subsidy`; source check of imports |
| REQ-005 | 6 | `test_heirs_tax_is_traditional_times_rate` |
| REQ-006 | 6 | `test_flags_list_crossing_years`; `test_no_flags_when_never_crossing` |
| REQ-007 | 3, 7 | `tests/test_retirement_plan_inputs.py` conditional-field tests; contract suite |
| REQ-008 | 7, 8 | full suite; reviewed golden diffs |
| REQ-009 | 7 | golden report text |
| REQ-010 | 5 | `test_survivor_files_joint_in_death_year_then_single`; `test_qss_with_dependent_child` |
| REQ-011 | 1 | `tests/test_rmd.py`; provenance checklist entry |
| REQ-012 | 5 | `test_irmaa_is_per_person`; `test_single_tiers_after_lookback_reaches_single_year` |
| REQ-013 | 5 | `test_early_irmaa_unknown_without_prior_magi` |
| REQ-014 | 4 | `test_ss_base_amounts_shrink_with_inflation` |
| REQ-015 | 4 | `test_conversion_cut_before_59_and_a_half`; `test_spending_withdrawal_before_59_and_a_half_pays_penalty` |
| REQ-016 | 6 | `test_rank_by_after_tax_money_not_summed_tax` |
| REQ-017 | 6, 7 | `test_key_years_older_couple`; golden report |
| REQ-018 | 6, 7 | `test_sensitivity_reports_six_cases`; golden report |

---

### Task 1: Cited RMD table

**Requirements:** REQ-011

**Files:**
- Create: `lib/pf/rmd.py`
- Modify: `lib/pf/provenance.py` (register the table in `registry()`, following the `AID_TABLES` block)
- Test: `tests/test_rmd.py`

**Interfaces:**
- Produces: `UNIFORM_LIFETIME: dict[int, float]` (ages 72–120), `RMD_SOURCE: str`,
  `RMD_VERIFIED: str`, `divisor(age: int) -> float` (age ≥ 120 uses the 120 factor; age < 72
  raises `ValueError`), `rmd(prior_year_end_balance: float, age: int) -> float`.

- [ ] **Step 1: Write the failing tests**

```python
def test_divisor_spot_values():
    assert rmd.divisor(72) == 27.4
    assert rmd.divisor(75) == 24.6
    assert rmd.divisor(90) == 12.2
    assert rmd.divisor(120) == 2.0
    assert rmd.divisor(125) == 2.0

def test_divisor_below_table_raises():
    with pytest.raises(ValueError):
        rmd.divisor(71)

def test_rmd_is_prior_balance_over_divisor():
    assert rmd.rmd(246_000, 75) == pytest.approx(10_000)

def test_table_is_registered_with_provenance():
    names = [t.name for t in provenance.registry()]
    assert any("Uniform Lifetime" in n for n in names)
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run --with pytest --with pyyaml pytest tests/test_rmd.py -q`
Expected: FAIL (`ModuleNotFoundError: pf.rmd`).

- [ ] **Step 3: Write `lib/pf/rmd.py`**

Fetch the table from 26 CFR §1.401(a)(9)-9(c) on eCFR (public) and transcribe it. Do not type
it from memory. Set `RMD_SOURCE` to that citation and IRS Pub. 590-B Appendix B Table III. Set
`RMD_VERIFIED` to the repo's unverified marker (see `provenance.UNVERIFIED_MARKERS`), because no
person has checked the transcription. If a spot value in Step 1 differs from the source, the
source wins: fix the test. Module docstring explains, in plain words, that the RMD uses the
prior year-end balance.

- [ ] **Step 4: Register in `provenance.registry()`**

One `Table` with one `Entry` whose `values` is `{str(age): factor}`.

- [ ] **Step 5: Run the tests and the provenance suite**

Run: `uv run --with pytest --with pyyaml pytest tests/test_rmd.py tests/test_provenance.py -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add lib/pf/rmd.py tests/test_rmd.py lib/pf/provenance.py
git commit -m "Add cited IRS Uniform Lifetime Table for RMDs"
```

### Task 2: Shared helpers for the senior deduction and IRMAA tiers

**Requirements:** (supports REQ-004, REQ-012; Global Constraint "import, never restate")

**Files:**
- Modify: `lib/pf/federal_return.py`, `lib/pf/healthcare.py`,
  `skills/medicare-enrollment-timing/run.py`, `lib/pf/review.py`
- Test: `tests/test_federal_return.py`, `tests/test_healthcare.py`

**Interfaces:**
- Produces: `federal_return.senior_deduction(*, year: int, status: str, magi: float, seniors: int) -> float`
  (0 for `mfs` and for years outside `SENIOR_DEDUCTION_YEARS`);
  `healthcare.irmaa_tiers_from(raw: list[dict] | None) -> list[IrmaaTier]` (`None` → `[]`).

- [ ] **Step 1: Write the failing tests**

```python
def test_senior_deduction_outside_years_is_zero():
    assert fr.senior_deduction(year=2029, status="mfj", magi=50_000, seniors=2) == 0

def test_senior_deduction_mfs_is_zero():
    assert fr.senior_deduction(year=2026, status="mfs", magi=50_000, seniors=1) == 0

def test_senior_deduction_two_seniors_below_threshold():
    assert fr.senior_deduction(year=2026, status="mfj", magi=50_000, seniors=2) == 2 * fr.SENIOR_DEDUCTION_AMOUNT

def test_irmaa_tiers_from_parses_example_rows():
    tiers = hc.irmaa_tiers_from([{"magi_threshold": 218000, "part_b_monthly": 74.0, "part_d_monthly": 13.7}])
    assert tiers == [hc.IrmaaTier(218000, 74.0, 13.7)]
    assert hc.irmaa_tiers_from(None) == []
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run --with pytest --with pyyaml pytest tests/test_federal_return.py tests/test_healthcare.py -q -k "senior_deduction or irmaa_tiers_from"`
Expected: FAIL (`AttributeError`).

- [ ] **Step 3: Pull the senior-deduction math out of `_compute`** (lines ~1784–1795) into
  `senior_deduction`. `_compute` keeps its `mfs` finding and `Schedule 1-A` form, and calls the
  helper for the number.
- [ ] **Step 4: Add `irmaa_tiers_from`**, and replace the inline tier building in
  `skills/medicare-enrollment-timing/run.py` and `lib/pf/review.py` with it.
- [ ] **Step 5: Run the full suite; no golden may change**

Run: `uv run --with pytest --with pyyaml pytest -q`
Expected: PASS, with no golden diffs.

- [ ] **Step 6: Commit**

```bash
git add lib/pf/federal_return.py lib/pf/healthcare.py skills/medicare-enrollment-timing/run.py lib/pf/review.py tests/test_federal_return.py tests/test_healthcare.py
git commit -m "Share the senior deduction and IRMAA tier parsing"
```

### Task 3: Facts to inputs

**Requirements:** REQ-007

**Files:**
- Create: `lib/pf/retirement_plan_inputs.py`
- Create: `tests/fixtures/retirement-older-couple.yml` (made-up couple, ids `p1` born 1958 and
  `p2` born 1962, `meta.as_of: 2026-12-31`, both retired; traditional, Roth, and taxable rows with
  `owner`; IRMAA joint and single tiers; ACA inputs, because `p2` is retired and under 65;
  `first_death: { member: p1, age: 82 }`; no dependent children; `prior_irmaa_magi` for 2024 and
  2025)
- Test: `tests/test_retirement_plan_inputs.py`

**Interfaces:**
- Consumes: `healthcare.irmaa_tiers_from`, `healthcare.params_from_assumptions`,
  `limits.retirement_ages`, `retirement.benefit_multiplier`.
- Produces, in `retirement_plan_inputs.py`:

```python
@dataclass(frozen=True)
class Person:
    id: str
    birth_year: int
    retirement_age: int
    wages: float              # today's dollars per year, until retirement
    claim_age: int
    ss_annual: float          # today's dollars per year from claim_age
    rmd_age: int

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
    dependent_birth_years: tuple[int, ...]
    household_size: int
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
    first_death: tuple[str, int] | None # (person id, age) or None for not_modelled
    irmaa_joint: list[IrmaaTier]
    irmaa_single: list[IrmaaTier]       # [] when not needed
    aca: SubsidyParams | None           # None when no gap year
    prior_irmaa_magi: dict[int, float]

def from_facts(data: dict) -> Inputs | list[str]:
    """Inputs, or the dotted paths of conditional fields that are needed and missing."""
```

- [ ] **Step 1: Write the failing tests**

```python
def test_older_couple_parses(older_couple):
    inp = I.from_facts(older_couple)
    assert isinstance(inp, I.Inputs) and inp.married and len(inp.people) == 2
    assert inp.first_death == ("p1", 82)

def test_missing_owner_on_tax_deferred_row_is_named(older_couple):
    older_couple["household"]["balance_sheet"][0].pop("owner")
    assert "household.balance_sheet[0].owner" in I.from_facts(older_couple)

def test_savings_shares_must_add_to_one(older_couple):
    older_couple["retirement_tax_plan"]["savings_split"][0]["share"] = 0.1
    assert "retirement_tax_plan.savings_split" in I.from_facts(older_couple)

def test_first_death_required_for_married(older_couple):
    older_couple["retirement_tax_plan"].pop("first_death")
    assert "retirement_tax_plan.first_death" in I.from_facts(older_couple)

def test_not_modelled_word_gives_none(older_couple):
    older_couple["retirement_tax_plan"]["first_death"] = "not_modelled"
    assert I.from_facts(older_couple).first_death is None

def test_single_tiers_needed_with_first_death(older_couple):
    older_couple["assumptions"].pop("irmaa_tiers_single")
    assert "assumptions.irmaa_tiers_single" in I.from_facts(older_couple)

def test_aca_inputs_needed_with_a_gap_year(older_couple):
    older_couple["assumptions"].pop("fpl_base")
    assert "assumptions.fpl_base" in I.from_facts(older_couple)   # p2 is 64 and retired

def test_aca_inputs_not_needed_without_a_gap_year(older_couple):
    older_couple["household"]["members"][1]["birth_year"] = 1958     # both 65+ from the start
    older_couple["assumptions"].pop("fpl_base")
    assert I.from_facts(older_couple).aca is None

def test_single_filer_needs_no_spouse_fields(single_filer):
    assert isinstance(I.from_facts(single_filer), I.Inputs)

def test_claim_age_between_statement_keys_scales_fra_figure(older_couple):
    older_couple["retirement"]["ss_claim_age"] = 65
    p = I.from_facts(older_couple).people[0]
    fra = older_couple["social_security"]["full_retirement_age"]
    monthly = older_couple["social_security"]["retirement_monthly"][fra]
    assert p.ss_annual == pytest.approx(12 * monthly * R.benefit_multiplier(65, fra))

def test_born_before_1951_stops(older_couple):
    older_couple["household"]["members"][0]["birth_year"] = 1949
    assert any("birth_year" in m for m in I.from_facts(older_couple))
```

Fixtures `older_couple` and `single_filer` load fresh YAML copies in
`tests/test_retirement_plan_inputs.py` (the single filer is the older couple with the spouse
member and spouse fields removed). Filing status comes only from whether a `spouse` member
exists; the module docstring says married filing separately is not supported.

- [ ] **Step 2: Run them and see them fail**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan_inputs.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement `from_facts`** in `lib/pf/retirement_plan_inputs.py`.

Read existing fields per the spec's "Facts inputs" table; read only new values from
`retirement_tax_plan`. Primary benefit: `retirement_monthly[claim_age]` if that key exists, else
`retirement_monthly[full_retirement_age] × benefit_multiplier(claim_age, full_retirement_age)`.
Spouse benefit: `spouse_own_projected_monthly × benefit_multiplier(spouse_claim_age, spouse FRA)`,
with the spouse FRA from `retirement_ages(spouse birth_year).ss_full` (stop and name
`household.members[<i>].birth_year` if FRA is unknown). Collect every missing path before
returning.

- [ ] **Step 4: Run the tests**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan_inputs.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add lib/pf/retirement_plan_inputs.py tests/test_retirement_plan_inputs.py tests/fixtures/retirement-older-couple.yml
git commit -m "Parse retirement-tax-plan inputs from the facts file"
```

### Task 4: One year of one plan

**Requirements:** REQ-003, REQ-014, REQ-015

**Files:**
- Create: `lib/pf/retirement_plan.py`
- Modify: `lib/pf/federal_return.py` (only if `taxable_social_security` needs the `base_scale` keyword; see Step 3)
- Test: `tests/test_retirement_plan.py` (and `tests/test_federal_return.py` if `base_scale` is added)

**Interfaces:**
- Consumes: `Inputs`, `Person` (Task 3); `federal_return.table_for`, `regular_tax`,
  `taxable_social_security`, `senior_deduction` (Task 2), `SS_BASE_AMOUNT`,
  `SS_BASE_AMOUNT_DEFAULT`, `SS_ADJUSTED_BASE_EXTRA`, `SS_ADJUSTED_BASE_EXTRA_DEFAULT`.
- Produces:

```python
PLANS: tuple[str, ...] = ("none", "fill_12", "fill_22", "fill_24")
TARGET_RATE: dict[str, float] = {"fill_12": 0.12, "fill_22": 0.22, "fill_24": 0.24}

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

def solve_year(inc: YearIncome, plan: str, spending: float,
               traditional_available: float, roth_available: float,
               inp: Inputs) -> YearTax
```

- [ ] **Step 1: Write the failing tests** (all with the 2026 `mfj` table unless named)

```python
def test_fill_with_room_lands_on_bracket_top():
    # wages 60_000, no SS: taxable income ends at the 12% top (100_800) within $1
    t = solve_year(income(wages=60_000), "fill_12", spending=40_000, traditional_available=500_000, roth_available=0, inp=INP)
    assert abs(t.taxable_income - 100_800) <= 1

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

def test_fill_with_social_security_still_stops_at_top():
    t = solve_year(income(wages=0, social_security=40_000), "fill_12", 40_000, 900_000, 0, INP)
    assert abs(t.taxable_income - 100_800) <= 1

def test_none_plan_never_converts():
    assert solve_year(income(wages=0), "none", 40_000, 900_000, 0, INP).conversion == 0

def test_ss_base_amounts_shrink_with_inflation():
    early = solve_year(income(year=2026, social_security=30_000, wages=20_000), "none", 0, 0, 0, INP_INFL)
    later = solve_year(income(year=2036, social_security=30_000, wages=20_000), "none", 0, 0, 0, INP_INFL)
    assert later.ss_taxable > early.ss_taxable

def test_conversion_cut_before_59_and_a_half():
    t = solve_year(income(ages={"p1": 55}, taxable_available=2_000), "fill_22", 0, 900_000, 0, INP)
    assert t.penalty == 0 and t.federal_tax + t.state_tax <= 2_000 + 1

def test_spending_withdrawal_before_59_and_a_half_pays_penalty():
    t = solve_year(income(ages={"p1": 55}, taxable_available=0), "none", 30_000, 900_000, 0, INP)
    assert t.penalty == pytest.approx(0.10 * t.traditional_withdrawal)

def test_state_tax_is_flat_rate_on_federal_taxable_income():
    t = solve_year(income(wages=80_000), "none", 0, 0, 0, INP_STATE_5PCT)
    assert t.state_tax == pytest.approx(0.05 * t.taxable_income)
```

Helpers `income(...)` and the `INP*` constants build `YearIncome` and `Inputs` with made-up
values at the top of the test file.

- [ ] **Step 2: Run them and see them fail**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement `solve_year`.**

Solve conversion, withdrawals, and tax together. Fixed-point loop, at most 50 passes, stop when
taxable income moves by under $0.50:

```
conversion = 0; withdrawals = 0
repeat:
    ss_taxable   = taxable_social_security(... base amounts ÷ (1+inflation)^(year-as_of_year) ...)
    agi          = wages + rmd + conversion + trad_withdrawal + ss_taxable
    deduction    = standard (+ age-65 extras) + senior_deduction(...)
    taxable_inc  = max(0, agi - deduction)
    tax          = regular_tax(taxable_inc, 0, filing, table) + state_rate * taxable_inc + penalty
    cash_need    = spending + tax - wages - social_security - rmd
    pay cash_need from taxable, then traditional (grossed up next pass), then Roth
    if plan targets a bracket: conversion = clamp(bracket_top - (taxable_inc - conversion), 0, traditional left)
    before 59½: shrink conversion until its tax fits in taxable money left
```

The non-indexed base amounts are passed to `taxable_social_security` through its `group` and
the module constants; if the function cannot take scaled amounts, add an optional keyword
`base_scale: float = 1.0` to it in `federal_return.py` (default keeps every caller unchanged).

- [ ] **Step 4: Run the tests**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add lib/pf/retirement_plan.py tests/test_retirement_plan.py lib/pf/federal_return.py tests/test_federal_return.py
git commit -m "Solve one retirement-plan year: conversion, withdrawals, and tax together"
```

### Task 5: The full projection

**Requirements:** REQ-002, REQ-004, REQ-010, REQ-012, REQ-013

**Files:**
- Modify: `lib/pf/retirement_plan.py`
- Test: `tests/test_retirement_plan.py`

**Interfaces:**
- Consumes: `solve_year` (Task 4), `rmd.rmd` (Task 1), `healthcare.irmaa_position`,
  `healthcare.subsidy_at`, `IRMAA_LOOKBACK_YEARS`, `MEDICARE_AGE`.
- Produces:

```python
@dataclass(frozen=True)
class YearRow:
    income: YearIncome
    tax: YearTax
    irmaa: float | None          # None = unknown (REQ-013)
    aca_subsidy: float | None    # None = not a gap year
    taxable_end: float
    traditional_end: dict[str, float]
    roth_end: dict[str, float]
    flags: tuple[str, ...]       # "irmaa_tier_crossed", "aca_limit_crossed", "money_ran_out"

@dataclass(frozen=True)
class Projection:
    plan: str
    rows: tuple[YearRow, ...]
    projected_tables: bool       # any year used table_for's projected flag

def project(inp: Inputs, plan: str) -> Projection
```

- [ ] **Step 1: Write the failing tests**

```python
def test_horizon_runs_to_younger_persons_95th_year(): ...   # first row as_of_year; last = younger birth_year + 95; no gaps
def test_far_apart_couple_horizon_follows_survivor(): ...   # older dies first; rows continue to younger's 95th
def test_rmd_starts_at_rmd_age_using_prior_year_end(): ...
def test_person_already_past_rmd_age_gets_rmd_in_first_row(): ...   # born 1953
def test_irmaa_uses_magi_from_two_years_earlier(): ...      # MAGI over a tier in year Y → surcharge in Y+2 only
def test_irmaa_is_per_person(): ...                         # one aged 65, one aged 62 → one surcharge
def test_single_tiers_after_lookback_reaches_single_year(): ...
def test_early_irmaa_unknown_without_prior_magi(): ...      # irmaa is None in as_of_year and +1
def test_bigger_conversion_loses_subsidy(): ...             # gap year: fill_22 subsidy < none subsidy
def test_survivor_files_joint_in_death_year_then_single(): ...  # same income: equal tax in death year, more in next
def test_qss_with_dependent_child(): ...                    # filing "qss" for two years after death year
def test_survivor_keeps_larger_benefit_and_all_accounts(): ...
def test_savings_go_to_owner_account_until_owner_retires(): ...
def test_money_runs_out_floors_balances_and_flags_year(): ...
def test_single_filer_projection_uses_single_brackets(): ...
```

Write each with exact numbers from small made-up inputs (two or three years where possible), so
each assertion is checkable by hand.

- [ ] **Step 2: Run them and see them fail**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan.py -q -k "horizon or rmd or irmaa or subsidy or survivor or qss or savings or money or single_filer"`
Expected: FAIL.

- [ ] **Step 3: Implement `project`.** For each year: build `YearIncome` (living people,
  filing status, wages until each retirement age, Social Security from each claim age, RMD per
  owner from the prior year-end balance), call `solve_year`, apply IRMAA from the row two years
  earlier (or `prior_irmaa_magi`, else `None`), apply the ACA subsidy in gap years, add savings
  shares, grow balances by `real_growth`, and handle the first death per the spec.
- [ ] **Step 4: Run the tests**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add lib/pf/retirement_plan.py tests/test_retirement_plan.py
git commit -m "Project each retirement plan year by year with IRMAA, ACA, RMDs, and the first death"
```

### Task 6: Compare, rank, key years, and sensitivity

**Requirements:** REQ-001, REQ-005, REQ-006, REQ-016, REQ-017, REQ-018

**Files:**
- Modify: `lib/pf/retirement_plan.py`
- Test: `tests/test_retirement_plan.py`

**Interfaces:**
- Consumes: `project` (Task 5).
- Produces:

```python
@dataclass(frozen=True)
class PlanResult:
    projection: Projection
    aca_lost: tuple[float | None, ...]   # per row, vs the none plan in the same year
    lifetime_tax: float                  # federal + state + penalty
    lifetime_irmaa: float                # known years only
    irmaa_unknown_years: tuple[int, ...]
    lifetime_aca_lost: float
    heirs_tax: float                     # traditional_end total × heirs_rate
    after_tax_to_heirs: float            # taxable + roth + traditional × (1 − heirs_rate)
    flagged_years: tuple[int, ...]

@dataclass(frozen=True)
class Comparison:
    results: tuple[PlanResult, ...]      # PLANS order
    ranked: tuple[str, ...]              # best first by after_tax_to_heirs
    identical: bool                      # no traditional balance and no tax-deferred savings
    findings: list[str]

def compare(inp: Inputs) -> Comparison
def key_years(inp: Inputs, result: PlanResult) -> tuple[int, ...]
def sensitivity(inp: Inputs, alt_heirs_rate: float) -> tuple[tuple[float, float, str], ...]
    # (growth, heirs_rate, winner) for each growth in REAL_RETURN_SCENARIOS × (inp.heirs_rate, alt_heirs_rate)
ALT_HEIRS_RATE_GAP: float = 0.10   # second heirs' rate = max(0, heirs_rate − 0.10); the report states it
```

- [ ] **Step 1: Write the failing tests**

```python
def test_compare_returns_four_plans_in_order(): ...
def test_heirs_tax_is_traditional_times_rate(): ...
def test_rank_by_after_tax_money_not_summed_tax(): ...      # fill_22 pays more summed tax, ranks first
def test_spending_is_identical_across_plans(): ...
def test_flags_list_crossing_years(): ...
def test_no_flags_when_never_crossing(): ...
def test_identical_plans_skip_ranking(): ...                # no traditional, no tax-deferred savings
def test_key_years_older_couple(): ...                      # exact ordered list, no repeats, includes first single year
def test_sensitivity_reports_six_cases(): ...
def test_sensitivity_says_when_winner_changes(): ...
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan.py -q -k "compare or heirs or rank or spending or flags or identical or key_years or sensitivity"`
Expected: FAIL.

- [ ] **Step 3: Implement `compare`, `key_years`, `sensitivity`.** Key years, in order, each
  once: first year; each person's retirement year, 63rd and 65th years; each owner's first RMD
  year; first-death year; first single-filing year; last year. Years outside the horizon are
  dropped.
- [ ] **Step 4: Run the tests**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add lib/pf/retirement_plan.py tests/test_retirement_plan.py
git commit -m "Rank retirement plans by money left to heirs, with key years and sensitivity"
```

### Task 7: The skill, its report, and the wiring

**Requirements:** REQ-001, REQ-002, REQ-007, REQ-008, REQ-009, REQ-017, REQ-018

**Files:**
- Create: `skills/retirement-tax-plan/SKILL.md`, `skills/retirement-tax-plan/run.py`,
  `tests/golden/retirement-tax-plan.md`
- Modify: `inputs/facts.example.yml` (add `retirement_tax_plan`, `assumptions.irmaa_tiers_single`,
  `owner` on tax-deferred and Roth rows, and fill `retirement.ss_claim_age` and
  `social_security.spouse_own_projected_monthly`), `SCHEMA.md`, `README.md`, `ROADMAP.md`
  (mark the retirement transition plan shipped), `lib/pf/review.py` (adapter), `lib/pf/conflicts.py`
  (add the skill to `conversions-vs-aca` and `conversions-vs-irmaa`), `lib/pf/skill_metrics.py`
  (projection metrics), regenerated goldens of any skill that reads the two filled fields,
  `household-review`, and `conflict-check`.
- Test: `tests/test_retirement_plan_report.py`

**Interfaces:**
- Consumes: `retirement_plan_inputs.from_facts`, `retirement_plan.compare`, `key_years`,
  `sensitivity`, `ALT_HEIRS_RATE_GAP`.
- Produces: `REQUIRED` in `run.py` equal to the spec's "Required fields" always-required list;
  `skill_metrics.retirement_tax_plan(data) -> list[T.MetricObservation]` with one observation per
  plan per year per column, `clock=T.CLOCK_PROJECTION`, `scenario=<plan>`, `basis=T.BASIS_REAL`;
  `review._retirement_tax_plan(data) -> Outcome`.

- [ ] **Step 1: Write the failing report tests**

```python
def test_report_sections_in_order(older_couple_report):
    heads = [l for l in older_couple_report.splitlines() if l.startswith("## ")]
    assert heads == ["## Summary", "## Does the winner hold?", "## Key years",
                     "## Flagged years", "## Basis and limits"]

def test_basis_statements_present(older_couple_report):
    for phrase in ("today's dollars", "latest tax table year", "shrink each year",
                   "fixed growth", "Left out"):
        assert phrase in older_couple_report

def test_projected_table_note_appears_once(older_couple_report):
    assert older_couple_report.count("projected from the latest tax table") == 1

def test_missing_conditional_field_stops_cleanly(tmp_path): ...   # exit 1, field named once, no traceback

def test_structured_output_has_every_row(tmp_path): ...           # one metric per plan per year
```

Use the exact phrases chosen in `run.py` in these tests; change both together.

- [ ] **Step 2: Run them and see them fail**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan_report.py -q`
Expected: FAIL.

- [ ] **Step 3: Write `SKILL.md`** (frontmatter `name`, a 120–1,024 character description with
  "Use when …", `requires` matching `REQUIRED`; body per `CONTRIBUTING.md`: the idea, the decision
  rule, what it will not do, closing) and **`run.py`** (PEP 723 header with `pyyaml`; `cli.run(...,
  skill_id="retirement-tax-plan")`; render the five sections from the spec's "The report";
  `w.add_metrics(SM.emit("retirement-tax-plan", data))`).
- [ ] **Step 4: Update example facts, `SCHEMA.md`, `README.md`, `ROADMAP.md`, the review adapter,
  the conflict entries, and `skill_metrics.ADAPTERS`.**
- [ ] **Step 5: Run the report tests and the contract suite**

Run: `uv run --with pytest --with pyyaml pytest tests/test_retirement_plan_report.py tests/test_skill_contract.py tests/test_review.py tests/test_schema_coverage.py -q`
Expected: PASS.

- [ ] **Step 6: Regenerate goldens and read every diff**

Run: `PF_UPDATE_GOLDEN=1 uv run --with pytest --with pyyaml pytest tests/test_skill_golden.py -q && git diff --stat tests/golden`
Expected: new `retirement-tax-plan.md`; changes only in `household-review.md`,
`conflict-check.md`, and the goldens of skills that read `retirement.ss_claim_age` or
`social_security.spouse_own_projected_monthly`. Any other changed golden is a bug: stop and fix.

- [ ] **Step 7: Commit**

```bash
git add skills/retirement-tax-plan tests/test_retirement_plan_report.py tests/golden inputs/facts.example.yml SCHEMA.md README.md ROADMAP.md lib/pf/review.py lib/pf/conflicts.py lib/pf/skill_metrics.py
git commit -m "Add the retirement-tax-plan skill"
```

### Task 8: Whole-branch check

**Requirements:** REQ-008

**Files:** none new.

- [ ] **Step 1: Run the full suite**

Run: `uv run --with pytest --with pyyaml pytest -q`
Expected: PASS, with more tests than the 3,975 before this branch.

- [ ] **Step 2: Run the skill on the example and check the privacy audit**

Run: `uv run skills/retirement-tax-plan/run.py --facts inputs/facts.example.yml && uv run scripts/privacy_audit.py`
Expected: a report with the five sections; privacy audit exits 0.

- [ ] **Step 3: Check the new provenance entry**

Run: `uv run skills/reference-data-refresh/run.py --checklist | grep -i "uniform lifetime"`
Expected: the RMD table is listed as unverified.
