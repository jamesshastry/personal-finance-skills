VERDICT: NEEDS_REVISION

# Review 1: retirement-tax-plan design

Reviewed: `docs/specs/2026-12-26-retirement-tax-plan-design.md` (2026-12-26).
All checks were made against this repository only.

## Summary Assessment

The approach is right. Fixed plans, a new module, and reuse of `federal_return.py` and `healthcare.py` fit the repo, and nothing in the repo already does this. But the ranking measure is wrong, the yearly steps undercount tax, and several inputs the design depends on do not exist in the facts file or the code. Fix these before anyone writes the plan.

## Critical Issues (must fix)

### C1. "Total cost" will rank the plans wrongly

The design ranks plans by lifetime tax + IRMAA + lost subsidy + heirs' tax. That adds dollars paid in very different years as if they were the same.

- A plan that converts pays tax early. The money used for that tax stops growing. A plain sum leaves out that lost growth.
- Each plan ends with different taxable and Roth balances. The sum ignores them.
- The Goals list "RMDs" as a cost. An RMD is not a cost. Only the tax on it is.

**Fix:** Hold spending the same in every plan. Rank by money left to heirs after tax: taxable + Roth + traditional × (1 − heirs' tax rate), all at the end of the horizon. Keep lifetime tax, IRMAA, and lost subsidy as columns that explain the result. Change REQ-005 and the summary table to match. Add a test where the plan with the bigger tax sum still leaves more after-tax money.

### C2. The yearly steps go in a circle, and as written they undercount tax

- Step 6 takes money from the traditional account to pay for spending and tax once taxable money runs out. That withdrawal is taxable income in the same year. But tax was already worked out in step 3.
- Step 2 sets the conversion from the bracket room left. The step 6 withdrawal then uses up that same room, so the year ends above the target bracket.
- More income also makes more Social Security taxable (`taxable_social_security`). So the room left in the bracket changes as the conversion grows. It cannot be worked out in one pass.

**Fix:** The spec must say that tax, withdrawals, and the conversion are solved together each year. Keep repeating until the numbers stop changing, or use a closed form. Add tests to REQ-003: (a) a year where taxable money is gone and the withdrawal is grossed up for its own tax; (b) a year with Social Security where the conversion makes more of the benefit taxable, and the end result still stops exactly at the bracket top.

### C3. Inputs the design depends on do not exist

The design says most of the math "now exists in this repo." Several key pieces do not.

1. **No RMD divisor table.** `limits.py` only has the RMD start age (`retirement_ages(birth_year).rmd_age`; there is no `rmd_age()` function). Nothing in `lib/` has the IRS Uniform Lifetime Table. This is new statutory data. Per `AGENTS.md` and `CONTRIBUTING.md`, it must come from a cited table, be registered with `provenance.py`, and be added through `reference-data-refresh`, not from memory. The spec must say this. Also, `retirement_ages` returns 73 for anyone born before 1951. That is wrong for people born in 1949–1950 (72) and before July 1949 (70½). It matters when a member is already past RMD age. Either fix it or stop for those birth years. And the RMD uses the balance at the end of the year before, not the current year.
2. **IRMAA tiers have no filing status.** `assumptions.irmaa_tiers` is one list (the example's 218,000 start point is a joint figure). REQ-010 needs single tiers after the first death, and nothing holds them. A new field is needed, for example tiers by filing status. Without single tiers, the first-death input must stop or leave out IRMAA.
3. **Accounts have no owner.** `household.balance_sheet` rows have `titled_to` but no member id. RMDs are per owner, by the owner's age. The first death needs to know whose account passes to whom. The spec must add an owner field or state an assumption and print it.
4. **Social Security data covers one worker.** The `social_security` block is one statement (`retirement_monthly` for the primary member). The spouse's figure is `spouse_own_projected_monthly`, and it is `null` in the example. Spousal benefits are not modelled anywhere. `retirement.ss_claim_age` is one field and is `null` in the example. Also, a claim age between 62, 67, and 70 needs `retirement.benefit_multiplier`, which conflicts with "no new Social Security math" unless the spec says to reuse it. The spec must say where each member's benefit and claim age come from.
5. **Retirement age covers one member.** `retirement.planned_retirement_age` is one number. Wages "until retirement" for two earners need a per-member age, or a stated rule.
6. **Working years are not modelled.** Step 7 only grows the balances. It ignores `retirement.annual_savings`. For the example household (ages 41 and 39, retiring at 60), that leaves out 19 years of contributions. The traditional balance and the RMDs would come out far too low. The spec must say how savings are added and to which account type, or start the projection at retirement and say so. It must also say which spending field is used (`household.annual_spending` exists).

### C4. The required-field list is missing, and "optional" conflicts with "stop"

- REQ-007 says missing required fields stop the skill. But the design never lists them. REQ-007 and REQ-008 (the `requires` must match `REQUIRED`) cannot be checked.
- REQ-004 applies "when the IRMAA or ACA inputs are present." It does not say what happens when they are absent. If the skill counts missing IRMAA as zero, conversions look cheaper than they are. That breaks the repo rule "unknown is not zero" and the design's own anti-goal.
- The contract test requires every path in `REQUIRED` to exist in `inputs/facts.example.yml`. `retirement.ss_claim_age` is `null` there on purpose. Setting it would change the goldens of `roth-conversion-window` and `social-security-timing`.

**Fix:** List every required field. Mark each conditional input (ACA params only when there is a gap year; IRMAA tiers only when someone reaches 63 in the horizon; single tiers only with the first-death input). Say for each one whether it stops the skill or leaves out that cost with a printed note. Name new example fields so other goldens do not change.

### C5. REQ-010 states the survivor tax rule wrongly

- In the year of death, the survivor can still file jointly. Single filing starts the **next** year. "From the year of the first death" is wrong.
- With a dependent child, the survivor can file as qualifying surviving spouse (joint brackets) for two more years. `federal_return.py` already maps `qss` to the joint group.
- "Keeps the larger of the two benefits" is too simple. The survivor benefit is cut if the survivor is under full retirement age, and depends on when the dead spouse claimed. `ssa.survivor_schedule` exists. Reuse it or state the simple rule as an assumption.
- The horizon ends when the older member turns 95. If the older member dies first and the spouse is much younger, the table stops while the survivor is still alive, before the heirs' tax would really apply. Define the horizon as the year the younger living member turns 95, or say why not.

**Fix:** Rewrite REQ-010's obligation and acceptance test to match the rules above.

### C6. Domain rules the spec must handle or name as left out

A retirement tax expert would expect each item below. The spec should take a clear position on each one.

**Must handle (they change the ranking):**

- **MAGI is not one number.** IRMAA MAGI is AGI plus tax-exempt interest. ACA MAGI also adds the untaxed part of Social Security. Step 5 uses one MAGI for both.
- **IRMAA is per person.** Multiply the surcharge by the number of members who are 65 or older that year. Members of very different ages reach Medicare in different years.
- **IRMAA for the first two years** uses MAGI from before `meta.as_of`. Read it from `tax_planning.returns`, or mark those years as unknown. Do not count them as zero.
- **ACA rules.** Use the household size, including dependents. ACA applies only while someone in the household is under 65 and not working. Say what "lost subsidy" is measured against. The likely answer is the no-conversion plan in the same year.
- **Thresholds that are not indexed.** The Social Security base amounts ($25,000/$32,000 in `SS_BASE_AMOUNT`) and NIIT ($250,000) are fixed in law. In today's dollars they shrink every year. The design's line "thresholds stay at the latest table year in real terms, because they are indexed" is false for these. Either shrink them each year by an inflation input, or keep them fixed and print that this flatters later years.
- **Deductions by age and year.** The extra standard deduction at 65 (`additional_standard_*`). The senior deduction only applies in 2025–2028 (`SENIOR_DEDUCTION_YEARS`), so it should not be held "in real terms" past 2028.
- **Paying tax before 59½.** If taxable money runs out before 59½, paying from the traditional account brings a 10% penalty. Either stop converting in that case, shrink the conversion so the tax fits in taxable money, or count the penalty. Say which.

**May leave out, but the report must say so:**

- Capital gains on taxable withdrawals, and tax each year on dividends and interest (the facts have `tax_lots` with cost basis, so this could be added later).
- NIIT on investment income.
- Roth five-year rules.
- State rules that exempt Social Security or retirement income (the flat rate needs a stated base: AGI or taxable income).
- ACA premiums rising with age.
- QCDs, and the heirs' 10-year payout rules.

## Suggestions (nice to have)

1. **Show whether the ranking holds.** `ROADMAP.md` warns that a 40-year projection reported as one number is "a confidence trick." This is not Monte Carlo. Just rerun the four plans at `retirement.REAL_RETURN_SCENARIOS` and at two heirs' tax rates, and say whether the winner changes. The owner settled "fixed growth," so this is optional, but it is cheap.
2. **Name the exact functions to reuse.** Use `federal_return.table_for`, `regular_tax` (with `pref=0` for ordinary income), `taxable_social_security`, and `FederalYear.standard_deduction`. Do not call `federal_return.compute`. It needs a full return dict and stops on fields this skill will not have. `_brackets_tax` is private. From `healthcare.py`, use `params_from_assumptions`, `subsidy_at`, `irmaa_position`, `IRMAA_LOOKBACK_YEARS`, and `MEDICARE_AGE`. Also use `limits.retirement_ages`, `retirement.benefit_multiplier`, and `ssa.survivor_schedule`.
3. **Do not add a third copy of IRMAA tier parsing.** The same `IrmaaTier(...)` list-building code is in `skills/medicare-enrollment-timing/run.py` and `lib/pf/review.py`. Move it into `healthcare.py` once, and use it from all three places.
4. **Wire into the conflict registry.** `conflicts.py` entries `conversions-vs-aca` and `conversions-vs-irmaa` point `quantified_by` at `healthcare.magi_conflicts()`. This skill puts real dollar figures on both. Add it to those entries, or say why not.
5. **Golden coverage.** The example household is 41 and 39, with no Roth account, no gap-year ACA use until 2045, and state tax of 0. The golden will not exercise IRMAA crossings, ACA loss, RMDs near the start, the first death, or state tax. `CONTRIBUTING.md` asks fixtures to exercise both branches. Add a separate test fixture for an older couple, and say so in REQ-001 and REQ-006.
6. **Report length.** Four plans × about 55 rows is long. Think about a summary table plus key years (retirement, 63, 65, RMD start, first death, last year), with the full table in structured output.
7. **Edge cases to name in the spec:**
   - Single filer: how is filing status found (a `spouse` member)? Leave out married filing separately.
   - No traditional balance: all four plans are the same. Say so and skip the ranking.
   - A member already past RMD age at `meta.as_of`.
   - `meta.as_of` after 2026: `table_for` falls back to 2026 and returns a flag. Print that flag.
   - `meta.as_of` partway through a year (the example is 2026-08-30): is the first row a full year?
   - Which accounts count as "taxable money": `cash` rows that are the emergency fund? Leave out `hsa` and `education`.
8. **Name the weakest input** in the spec. The heirs' tax rate or the growth rate are the likely ones. `CONTRIBUTING.md` requires this.
9. **State tax base.** Say whether the flat rate applies to federal AGI or taxable income.

### tenx/v1 notes

- REQ IDs 001–010 are unique, and each has all four fields.
- REQ-004's "Applies when" leaves the absent case undefined (see C4).
- REQ-005 depends on an heirs' tax rate field that is not named. Name it, or say it is the builder's call (the "Builder's calls" list hints at it).
- REQ-007 cannot be verified without the field list (C4).
- REQ-010's obligation has the wrong start year (C5).
- "Open questions: None" is not accurate while C3 and C4 are open. These are proposed changes for the household owner to approve, not settled rules.

## Verified Claims (things you confirmed are correct)

- `federal_return.FEDERAL_TABLES` has 2025 and 2026, with brackets for `mfj`, `single`, `hoh`, and `mfs`, plus standard deductions and the extra amounts for age 65. Joint and single filing are both covered.
- `federal_return.table_for(year)` returns the latest table and a "projected" flag for later years. This supports "hold thresholds at the latest table year."
- `federal_return.taxable_social_security` is public and follows the Form 1040 worksheet.
- `healthcare.py` has `SubsidyParams`, `params_from_assumptions` (it reads `assumptions.fpl_base`, `fpl_per_additional_person`, `aca_benchmark_premium_annual`, `aca_applicable_pct_schedule`, `aca_cliff_applies`, `medicaid_expansion_state`), `subsidy_at`, `irmaa_position`, `IRMAA_LOOKBACK_YEARS = 2`, and `MEDICARE_AGE = 65`.
- IRMAA tiers come from `assumptions.irmaa_tiers` (read in `medicare-enrollment-timing/run.py` and `review.py`). They are facts inputs, not repo data, as the design implies.
- `assumptions.state_tax_rate` exists (0.0 in the example).
- `limits.retirement_ages` gives the RMD start age: 75 for births from 1960, 73 for 1951–1959.
- `account_type` values `taxable`, `tax_deferred`, `roth`, `hsa`, `education` exist in `SCHEMA.md`.
- No existing code does a year-by-year, multi-plan tax projection. `scenario.py` is a monthly cash engine that "does not infer taxes." `tax_planning._roth_conversion_opportunity` covers one year of bracket room only. The roth, ACA, Medicare, and withdrawal skills only give advice in words. So a new module is not duplicate work.
- `ROADMAP.md` names the "retirement transition plan" as the strongest candidate. It also asks "wrap or reimplement" first, and the design answers that.
- The contract tests (`tests/test_skill_contract.py`, `tests/skill_harness.py`) and `review.ADAPTERS` (enforced by `tests/test_review.py`) back REQ-008 as written.
- `roth-conversion-window` does warn about the widow's tax trap, as the design says.
