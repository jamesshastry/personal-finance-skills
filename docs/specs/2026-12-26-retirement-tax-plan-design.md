# Retirement tax plan: Roth conversions across time

**Invariant format:** tenx/v1

**Spec ID:** personal-finance-skills-retirement-tax-plan

Status: all open questions answered by the household (2026-12-26). Waiting for final approval
of this document. The household approved the approach, added the first-death input, and said yes
to the four review proposals.

## Why

The household wants to plan Roth conversions year by year, from now to late life. Today the
repo answers each part alone. `roth-conversion-window` finds the years and says "fill a
bracket," but it names the side effects and stops. `aca-subsidy-optimization`,
`medicare-enrollment-timing`, `social-security-timing`, and `withdrawal-sequencing` each own one
piece. `conflict-check` warns that they clash, but nothing puts a dollar figure on the trade.
`ROADMAP.md` lists this "retirement transition plan" as the strongest candidate for a new skill.
No existing code projects tax year by year across several plans: `scenario.py` is a monthly cash
engine that does not work out tax, and `tax_planning.py` looks at one year only.

The new skill owns one result no other skill owns: for a few conversion plans, what each one
does year by year and over a lifetime, with the side effects counted.

## Goals

- Compare four plans side by side: no conversions, and fill to the top of the 12%, 22%, and 24%
  federal brackets.
- Work out every year from the `meta.as_of` year to the year the younger member turns 95.
- Print a summary and the key years. Save the full yearly table as structured output on request.
- Count federal tax, a flat state tax, IRMAA, lost ACA subsidy, and the tax on RMDs in each year.
- Total each plan over a lifetime, including the tax heirs would pay on what is left.
- Flag the years a plan crosses an IRMAA tier or the ACA subsidy limit.
- Rank the plans by money left to heirs after tax, with spending the same in every plan.
- Check whether the winner changes at other growth rates and heirs' tax rates.
- For a married couple, model the first death and the survivor's single filing.

## Non-goals

- No optimizer. The skill does not search for the best amount each year.
- No Monte Carlo, market data, or random returns. Growth is a fixed input.
- No change to the facts file, no trades, no filing.
- No state other than a flat rate.
- No new Social Security benefit math. Each member's benefit at their claim age is read from the
  facts file.

## Anti-goals

- A single "best plan" verdict that hides the side effects. The table must show them.
- Guessed inputs. A missing required field stops the skill. An unknown cost is never counted as
  zero.
- Copying tax or IRMAA math. The skill must reuse the existing modules.

## Approaches considered

1. **Compare fixed plans (picked).** Four plans, each a simple rule. Easy to read and check.
   It fits the repo's habit of open math. The trade-off: the true best path may sit between two
   plans.
2. **Optimizer.** Search for the best amount each year. It finds a better number, but it is hard
   to explain, hard to test, and goes against the repo's "no hidden model" choice.
3. **Wrap an outside tool.** `ROADMAP.md` raised this. It adds a dependency and an install step,
   and its inputs would not match the facts file. The bracket, Social Security, IRMAA, and ACA
   math already exists in this repo, so building on it is smaller.

The household approved approach 1.

## Design

### Files

Following `CONTRIBUTING.md`:

```
lib/pf/retirement_plan.py           year-by-year engine and plan rules
lib/pf/rmd.py                       IRS Uniform Lifetime Table, cited, registered with provenance
skills/retirement-tax-plan/SKILL.md
skills/retirement-tax-plan/run.py
tests/test_retirement_plan.py
tests/test_rmd.py
```

Reuse, not copy: `federal_return.table_for`, `regular_tax` (ordinary income only),
`taxable_social_security`, and `FederalYear.standard_deduction` and its age-65 additions;
`healthcare.params_from_assumptions`, `subsidy_at`, `irmaa_position`, `IRMAA_LOOKBACK_YEARS`,
and `MEDICARE_AGE`; `limits.retirement_ages`; `retirement.benefit_multiplier` for a claim age
between the statement's ages. Do not call `federal_return.compute`, which needs a full return.
The senior deduction is worked out inline in `federal_return._compute`; pull it into a small
public helper there, and call it from both places. The IRMAA tier parsing now copied in `skills/medicare-enrollment-timing/run.py` and
`lib/pf/review.py` moves into one helper in `healthcare.py`, used by all three.

### Facts inputs

Import, never restate (`CONTRIBUTING.md`). The skill reads existing fields wherever they exist:

| Input | Existing field |
|---|---|
| Primary member's retirement age | `retirement.planned_retirement_age` |
| Primary member's claim age | `retirement.ss_claim_age` |
| Primary member's benefit | `social_security.retirement_monthly`, scaled with `retirement.benefit_multiplier` |
| Spouse's own benefit | `social_security.spouse_own_projected_monthly` |
| Yearly savings while working | `retirement.annual_savings` |
| Joint IRMAA tiers | `assumptions.irmaa_tiers` |
| Spending | `household.annual_spending` |
| State tax rate | `assumptions.state_tax_rate` |

A new `retirement_tax_plan` block holds only values that exist nowhere else:

```yaml
retirement_tax_plan:
  spouse_retirement_age: 62
  spouse_claim_age: 67
  wages_by_member: { a1: 150000, a2: 40000 }   # today's dollars, until each retires
  savings_split:                               # shares of retirement.annual_savings
    - { owner: a1, account_type: tax_deferred, share: 0.7 }
    - { owner: a2, account_type: roth, share: 0.1 }
    - { owner: a1, account_type: taxable, share: 0.2 }
  real_growth_rate: 0.04
  inflation_rate: 0.025
  heirs_tax_rate: 0.24
  first_death: { member: a1, age: 85 }         # or the word not_modelled
  prior_irmaa_magi: { 2024: 0, 2025: 0 }       # optional; see REQ-013
```

Single-filer IRMAA tiers are new: `assumptions.irmaa_tiers_single`, next to the joint tiers.

Each savings share goes to its owner's account of that type, and stops in the year its owner
retires. Shares must add to 1; otherwise the skill stops.

Tax-deferred and Roth rows in `household.balance_sheet` get an `owner` field that names a member
id. RMDs are per owner, by the owner's age.

The example household's `retirement.ss_claim_age` and
`social_security.spouse_own_projected_monthly` are `null` today. They must be filled in, so the
saved reports of the skills that read them (`roth-conversion-window`, `social-security-timing`,
and any others) will change. Each change is reviewed and kept on purpose. Unit tests keep
covering the `null` branch in those skills.

`first_death` uses a word, not `null`, for "not modelled." In this repo `null` means nobody has
looked yet.

### Required fields

The runner stops if any of these is missing: `meta.as_of`, `household.members` (with
`birth_year` and `role`), `household.balance_sheet`, `household.annual_spending`,
`assumptions.state_tax_rate`, `assumptions.irmaa_tiers`, `retirement.planned_retirement_age`,
`retirement.ss_claim_age`, `retirement.annual_savings`, `social_security.retirement_monthly`, and
in `retirement_tax_plan`: `wages_by_member`, `savings_split`, `real_growth_rate`,
`inflation_rate`, and `heirs_tax_rate`.

Married couples also need `retirement_tax_plan.spouse_retirement_age`,
`retirement_tax_plan.spouse_claim_age`, `retirement_tax_plan.first_death`, and
`social_security.spouse_own_projected_monthly`. `assumptions.irmaa_tiers_single` is needed for a
single filer, or when `first_death` is given.

Conditional inputs stop the skill when they are needed and missing. They are never treated as
zero:

- ACA inputs (`assumptions.fpl_base` and the rest read by `params_from_assumptions`) are needed
  when any year has a member who is retired and under 65.
- An `owner` is needed on every tax-deferred and Roth row.
- `prior_irmaa_magi` is optional. Without it, IRMAA in the first two years is shown as unknown.

### Each year, for each plan

Work out these together, repeating until the numbers stop changing (a fixed number of passes
with a small tolerance is fine). Converting more can make more Social Security taxable, and a
withdrawal from the traditional account is itself taxable, so one pass is not enough:

1. Income: wages for each member until their retirement age, Social Security from each claim
   age, and each owner's RMD once they reach RMD age. The RMD uses the prior year-end balance
   and the Uniform Lifetime Table.
2. Conversion: "fill to X%" means the conversion that brings taxable income to exactly the top
   of that bracket, after all other income, including any traditional withdrawal for spending.
   It is never more than the traditional balance and never below zero. The no-conversion plan
   converts zero.
3. Federal tax, with the existing bracket and Social Security code. Add the age-65 standard
   deduction where it applies. The senior deduction applies only in the years the law gives it.
4. State tax: the flat rate times federal taxable income.
5. Two MAGI figures. IRMAA MAGI is AGI. ACA MAGI is AGI plus the untaxed part of Social Security.
6. IRMAA: for each person aged 65 or older this year, the tier set by IRMAA MAGI from two years
   earlier, using the tiers for that earlier year's filing status.
7. ACA: in years when a member is retired and under 65, the subsidy for the household size. The
   household is the living adults plus the dependents under 19 that year.
   "Lost subsidy" is this plan's subsidy compared with the no-conversion plan in the same year.
8. Pay spending and all taxes. Use taxable money first, then traditional, then Roth. The
   conversion tax is paid from taxable money. Before 59½, a conversion is cut so its tax fits in
   the taxable money left. If spending alone forces a traditional withdrawal before 59½, the 10%
   penalty is counted.
9. Add each savings share to its owner's account until that owner retires, then grow each
   account at the real growth rate.

### Dollars and thresholds

All figures are in today's dollars. Indexed thresholds (brackets, standard deduction, IRMAA
tiers, ACA poverty line) stay at the latest table year in real terms. Two thresholds are fixed
in law and not indexed: the Social Security taxation base amounts and the Additional Medicare
and NIIT thresholds. These shrink each year in today's dollars by `inflation_rate`.

### First death

If `first_death` is given, the survivor files jointly in the year of death. From the next year,
the survivor files as single, or as a qualifying surviving spouse for up to two more years while a
dependent in `household.members` is under 19 at the end of the year (the student rule is left
out). The survivor keeps the larger of the two Social
Security benefits being paid; the report says this ignores the cut for a survivor under full
retirement age. All accounts pass to the survivor. Without the input, the report says it
assumes both live to the end.

### The report

1. **Summary.** One table ranks the four plans by money left to heirs after tax: taxable + Roth
   + traditional × (1 − `heirs_tax_rate`), at the end of the last year. Spending is the same in
   every plan. Columns for lifetime tax, IRMAA, lost subsidy, and heirs' tax explain the result.
   The report says which plan leaves the most, and by how much more than the no-conversion plan.
2. **Does the winner hold?** The four plans are rerun at each growth rate in
   `retirement.REAL_RETURN_SCENARIOS` and at two heirs' tax rates: the given rate and a second
   one the builder picks and states (for example 10 points lower). A small table shows the
   winner in each case and says plainly whether it changes. Growth stays fixed in each run; this
   is not Monte Carlo.
3. **Key years.** For each plan, one row for each key year: the first year, each member's
   retirement, each member's 63rd and 65th years, each owner's first RMD year, the first death,
   the first single-filing year, and the last year. Columns: age, income, conversion, federal
   tax, state tax, IRMAA, ACA subsidy lost, RMD, and traditional, Roth, and taxable balances at
   year end. A year that is key for more than one reason appears once.
4. **Flagged years.** The years a plan crosses an IRMAA tier or the ACA limit.
5. **Basis and limits.** The weakest inputs (the heirs' tax rate and the growth rate), the
   basis statements in REQ-009, and what the skill leaves out.

With `--structured-output`, every year of every plan is saved as structured metrics, so the full
table is available without printing it.

### Left out, and said in the report

Capital gains on taxable withdrawals and tax each year on dividends and interest; NIIT; Roth
five-year rules; state rules that exempt Social Security or retirement income; ACA premiums
rising with age; QCDs; heirs' 10-year payout timing; married filing separately (the skill stops).

### Edge cases

- Single filer: filing status comes from whether a `spouse` member exists.
- No traditional balance and no tax-deferred contributions: all four plans are the same. The
  report says so and skips the ranking.
- A member born before 1951: the skill stops. `retirement_ages` does not give the right RMD age
  for those birth years.
- `meta.as_of` after the latest table year: print the "projected" flag from `table_for`.
- The first row is the full `meta.as_of` year. The report says so.
- "Taxable money" means `taxable` and `cash` rows. HSA and education rows are not used.

### Other wiring

- Add the skill to `conflicts.py` entries `conversions-vs-aca` and `conversions-vs-irmaa`, since
  it puts dollar figures on both.
- The example household is 41 and 39, so its saved report will not reach IRMAA, RMDs, or a
  first death soon. A second test fixture of an older couple covers those branches.

## Requirements

### REQ-001: Four plans are compared

**Applies when:** The skill runs with all required fields present and a traditional balance or
tax-deferred contributions exist.

**Obligation:** The report MUST show four plans: no conversions, and fill to the top of the
12%, 22%, and 24% federal brackets.

**Acceptance criteria:** The report has one section per plan and one summary table with
exactly these four plans.

**Verification needs:** A golden report test on the example household, and one on the older
couple fixture.

### REQ-002: Every year to the younger member's 95th year is worked out

**Applies when:** The skill runs with all required fields present.

**Obligation:** The engine MUST work out one row per year for each plan, from the `meta.as_of`
year to the year the younger member turns 95.

**Acceptance criteria:** The first row is the `meta.as_of` year. The last row is the year the
younger member turns 95, even when that member is the survivor after the first death. No year is
skipped. With `--structured-output`, every row of every plan is saved.

**Verification needs:** A unit test on row count and first and last years, including a couple
far apart in age; a test that the structured output holds every row.

### REQ-003: Conversions fill to the bracket top and no further

**Applies when:** A plan with a bracket target is worked out for one year.

**Obligation:** The conversion MUST bring taxable income to the top of the target bracket after
all other income, limited to the traditional balance and never below zero.

**Acceptance criteria:** Unit tests cover five cases: room exists; income is already above the
target bracket (conversion is zero); the traditional balance is smaller than the room
(conversion equals the balance); taxable money is gone, so a traditional withdrawal for spending
uses some of the room; and Social Security becomes more taxable as the conversion grows. In
every case, taxable income ends at the bracket top or below it, within one dollar.

**Verification needs:** Unit tests in `tests/test_retirement_plan.py`.

### REQ-004: Side effects are counted in dollars

**Applies when:** A year has a person aged 65 or older, or a retired person under 65.

**Obligation:** The skill MUST count IRMAA and lost ACA subsidy using the existing
`healthcare.py` code.

**Acceptance criteria:** A test with IRMAA MAGI just over a tier shows the surcharge two years
later, not in the same year. A test in a gap year shows less subsidy under a larger conversion.

**Verification needs:** Unit tests, and source inspection that the code imports `healthcare.py`
instead of copying it.

### REQ-005: Lifetime totals include heirs' tax

**Applies when:** The skill runs with all required fields present.

**Obligation:** Each plan MUST show totals for lifetime tax, IRMAA, lost subsidy, and the tax
heirs would pay on the traditional balance left at the end.

**Acceptance criteria:** The heirs' tax equals the ending traditional balance times
`heirs_tax_rate`. Roth and taxable balances add no heirs' tax.

**Verification needs:** A unit test on the totals.

### REQ-006: Crossing years are flagged

**Applies when:** A plan's IRMAA MAGI crosses a tier, or ACA MAGI crosses the subsidy limit in a
gap year.

**Obligation:** The report MUST list each such year for that plan.

**Acceptance criteria:** A test household that crosses one IRMAA tier in one year shows that
year in the flagged list. A household that never crosses shows no flags.

**Verification needs:** Unit tests on the older couple fixture.

### REQ-007: Missing fields stop the skill

**Applies when:** A field in the Required fields list is missing or null, or a conditional input
is needed and missing.

**Obligation:** The skill MUST stop, name each missing field, and print no plan.

**Acceptance criteria:** Exit code is non-zero, each missing field is listed once, and there is
no traceback. This holds for the always-required fields and for each conditional input.

**Verification needs:** The contract test suite in `tests/skill_harness.py`, plus unit tests for
the conditional inputs.

### REQ-008: The skill fits the repo contract

**Applies when:** The skill is added.

**Obligation:** The skill MUST pass the contract tests. That includes a "Use when" description,
matching required fields, a golden fixture, listing in `README.md` and `ROADMAP.md`, an adapter
in `household-review`, and new fields in `SCHEMA.md` and `inputs/facts.example.yml`.

**Acceptance criteria:** The full test suite passes. The only other saved reports that change
are `household-review` and `conflict-check` (from the new wiring) and those of skills that read
the two example fields filled in above. Each change is reviewed and kept on purpose.

**Verification needs:** `uv run --with pytest --with pyyaml pytest -q`.

### REQ-009: The report states its basis

**Applies when:** The report is printed.

**Obligation:** The report MUST say that figures are in today's dollars, that indexed thresholds
are held at the latest table year, that non-indexed thresholds shrink by the inflation rate,
that growth is fixed, and what the skill leaves out.

**Acceptance criteria:** These statements appear in the golden report.

**Verification needs:** The golden report test.

### REQ-010: The first death switches the survivor's filing status

**Applies when:** The household is married filing jointly and `first_death` names a member and
age.

**Obligation:** The survivor MUST file jointly in the year of death, then as single from the
next year, or as a qualifying surviving spouse for up to two years while a dependent child under
19 is in the household. The survivor MUST keep the larger of the two Social Security benefits and receive all
accounts.

**Acceptance criteria:** A test couple with the same income before and after the death pays the
same federal tax in the year of death and more in the first single year. A test with a dependent
child shows joint brackets for two more years. Account balances carry over in full. With
`first_death: not_modelled`, the report states that it assumes both live to the end.

**Verification needs:** Unit tests in `tests/test_retirement_plan.py`, and the golden report.

### REQ-011: RMDs use a cited table

**Applies when:** An owner has reached RMD age in a year.

**Obligation:** The RMD MUST equal the owner's prior year-end traditional balance divided by the
Uniform Lifetime Table factor for their age, and the table MUST be registered with
`provenance.py` with its source.

**Acceptance criteria:** A unit test checks one RMD against a hand calculation. The provenance
checklist lists the new table. A member born before 1951 stops the skill.

**Verification needs:** Unit tests in `tests/test_rmd.py`, and the `reference-data-refresh`
checklist.

### REQ-012: IRMAA is charged per person and by filing status

**Applies when:** One or more members are 65 or older in a year.

**Obligation:** The IRMAA cost MUST be the surcharge for the tier times the number of members 65
or older, using the tiers for the filing status of the lookback year.

**Acceptance criteria:** A couple where one spouse is 65 and the other is 62 pays one surcharge. After the
first death, single tiers apply from the year whose lookback year was a single-filing year.

**Verification needs:** Unit tests.

### REQ-013: Unknown early IRMAA years are not counted as zero

**Applies when:** A member is 65 or older in the `meta.as_of` year or the next, and
`prior_irmaa_magi` does not give that lookback year.

**Obligation:** The report MUST show IRMAA for that year as unknown and MUST NOT add it to the
totals as zero.

**Acceptance criteria:** A test without `prior_irmaa_magi` shows "unknown" in those years and a
note under the totals.

**Verification needs:** A unit test.

### REQ-014: Non-indexed thresholds shrink in today's dollars

**Applies when:** Social Security taxation is worked out in any year after the `meta.as_of` year.

**Obligation:** The Social Security base amounts MUST be divided by (1 + `inflation_rate`) for
each year after the `meta.as_of` year.

**Acceptance criteria:** A test with the same income in two years shows more taxable Social
Security in the later year when `inflation_rate` is above zero.

**Verification needs:** A unit test.

### REQ-015: Conversion tax before 59½ does not trigger a penalty

**Applies when:** The account owner is under 59½ and taxable money cannot cover the conversion
tax.

**Obligation:** The conversion MUST be cut so its tax fits in the taxable money left. If
spending alone forces a traditional withdrawal before 59½, the 10% penalty MUST be counted.

**Acceptance criteria:** A test with little taxable money shows a smaller conversion and no
penalty from the conversion. A test where spending forces an early withdrawal shows the penalty.

**Verification needs:** Unit tests.

### REQ-016: Plans are ranked by money left to heirs after tax

**Applies when:** The four plans differ (a traditional balance or tax-deferred savings exist).

**Obligation:** The summary MUST rank the plans by taxable + Roth + traditional × (1 −
`heirs_tax_rate`) at the end of the last year, with the same spending in every plan. When money
runs out, a plan that leaves less spending unpaid MUST rank first: the key is unpaid spending
(least first), then money left to heirs, then plan order. The summary then shows the unpaid
spending and the first year money runs out, and the winner check uses the same key.

**Acceptance criteria:** A unit test where the plan with the larger summed tax still leaves more
after tax ranks that plan first. Spending is the same in every plan's every year.

**Verification needs:** Unit tests in `tests/test_retirement_plan.py`.

### REQ-017: The printed report shows key years, not every year

**Applies when:** The report is printed.

**Obligation:** Each plan's printed table MUST show only the key years listed in the report
design, each once.

**Acceptance criteria:** On the older couple fixture, the printed rows are exactly the key years,
in order, with no repeats. The full rows appear only in the structured output.

**Verification needs:** A unit test on the key-year list, and the golden report.

### REQ-018: The report says whether the winner holds

**Applies when:** The four plans differ.

**Obligation:** The skill MUST rerun the plans at each growth rate in
`retirement.REAL_RETURN_SCENARIOS` and at two heirs' tax rates, and state whether the winning
plan changes.

**Acceptance criteria:** The report shows the winner for each of the six cases. A test fixture
where the winner changes says so in words; one where it does not says that too.

**Verification needs:** Unit tests, and the golden report.

## Open questions

None. The household answered all four on 2026-12-26, each with yes:

1. **How to rank the plans.** The approved design ranks by lifetime cost: tax, IRMAA, lost
   subsidy, and heirs' tax added up. The reviewer showed this can pick the wrong plan. It adds
   dollars paid in different years as if they were equal, and it ignores that plans end with
   different balances. The proposed fix: keep spending the same in every plan, and rank by money
   left to heirs after tax (taxable + Roth + traditional × (1 − heirs' tax rate)). The cost totals
   stay as columns that explain the result. Recommended.
2. **How much of the table to print.** Four plans with about 55 rows each is long. The proposed
   fix: print a summary and the key years (retirement, 63, 65, RMD start, first death, last
   year), and save the full yearly table only with `--structured-output`.
3. **Whether to check if the ranking holds.** Rerun the four plans at the three growth rates in
   `retirement.REAL_RETURN_SCENARIOS` and two heirs' tax rates, and say whether the winner
   changes. Growth stays fixed in each run; this is not Monte Carlo.
4. **Where the table ends.** The approved design ends at the older member's 95th year. If the
   older member dies first and the spouse is much younger, the table stops while the survivor is
   still alive. The proposed fix: end at the younger member's 95th year.

These became REQ-016 (ranking), REQ-017 (key years, including the first single-filing year),
REQ-018 (does the winner hold), and a revised REQ-002 (horizon and structured output).

## Changes from design review

Review 1 is in `retirement-tax-plan-design-review-1.md`. These changes stay inside what the
household decided. Each is the author's call:

- Tax, withdrawals, and the conversion are solved together each year (review C2; REQ-003).
- New inputs: per-member retirement age, wages, claim age, and benefit; contributions while
  working; inflation rate; heirs' tax rate; IRMAA tiers by filing status; and an `owner` on
  tax-deferred and Roth rows (C3).
- A cited RMD table, registered with provenance; stop for birth years before 1951 (C3; REQ-011).
- A full list of required fields, and conditional inputs that stop rather than count as zero
  (C4; REQ-007, REQ-013).
- Survivor filing fixed: joint in the year of death, then single or qualifying surviving spouse
  (C5; REQ-010). The horizon change is open question 4, not the author's call.
- Two MAGI figures, per-person IRMAA, non-indexed thresholds, the senior deduction's end, and
  the 59½ rule (C6; REQ-012, REQ-014, REQ-015).
- Named reuse targets, one shared IRMAA tier helper, conflict registry wiring, an older couple
  fixture, edge cases, the weakest input, and a state tax base (review suggestions 2–5, 7–9).

Review 2 is in `retirement-tax-plan-design-review-2.md`. Changes, each the author's call:

- Existing fields are read instead of copied into the new block. The block holds only new
  values (review 2 C1).
- Savings are split by owner and account type, as shares of `retirement.annual_savings`, and
  stop when each owner retires (C2).
- The senior deduction is pulled into a public helper in `federal_return.py` (C3).
- REQ-008 names which other saved reports may change (C4).
- The horizon change moved to Open questions (C5).

Final whole-branch review. Changes, each a controller ruling:

- Ranking puts the least unpaid spending first when money runs out (REQ-016).
- A full retirement age may be a fraction of a year. A new optional field,
  `retirement_tax_plan.spouse_full_retirement_age`, covers a spouse born 1955 to 1959.
- A dependent counts as a child, for the surviving-spouse status and the ACA household, only
  while under 19 (REQ-010).
- The spousal top-up starts only once the worker has filed too.
- In a Medicaid expansion state, lost subsidy is not counted in a gap year where the
  no-conversion plan would be on Medicaid.
