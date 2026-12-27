VERDICT: NEEDS_REVISION

# Review 2: retirement-tax-plan design (revised)

Reviewed: `docs/specs/2026-12-26-retirement-tax-plan-design.md`, revised after review 1.
All checks were made against this repository only. I did not count the three open questions
against the design.

## Summary Assessment

The revision fixes most of review 1. The yearly solve, the RMD table, the required fields, the
survivor filing rules, and the MAGI and IRMAA details are now right. Five problems remain. Most
are small. The biggest is that the new `retirement_tax_plan` block records several facts a
second time, which this repo treats as a known source of bugs.

## Critical Issues (must fix)

### C1. The new block repeats facts the file already holds

`retirement_tax_plan` asks again for facts the facts file already records:

| New field | Already recorded as |
|---|---|
| `irmaa_tiers_by_status.joint` | `assumptions.irmaa_tiers` (a joint list, read by `medicare-enrollment-timing` and `review.py`) |
| `members[].retirement_age` | `retirement.planned_retirement_age` |
| `members[].ss_claim_age` | `retirement.ss_claim_age` |
| `members[].ss_monthly_at_claim` | `social_security.retirement_monthly` (for the primary member) |
| `members[].annual_wages` | `household.members[].income_annual` |
| `contributions_until_retirement` | `retirement.annual_savings` (as a total) |

The design gives one reason: "so other skills' saved reports do not change." The repo does not
accept that reason. `CONTRIBUTING.md` says "Import, never restate." `conflicts.ALIASES` exists
because the same quantity stored under two names drifts apart, and its docstring says the reason
for a second key is "Never a justification." The docstring of `healthcare.params_from_assumptions`
warns about this same kind of defect for IRMAA and ACA figures. If a household updates
`assumptions.irmaa_tiers` and forgets the new block, `medicare-enrollment-timing` and this skill
will print different IRMAA costs for the same income.

**Fix (pick one per field, and say which in the spec):**

- Read the existing field where it already answers the question. Add new fields only for what is
  truly missing, such as a spouse's claim age and benefit, single IRMAA tiers, and the split of
  savings by account type.
- Where a second field is truly needed, add an entry to `conflicts.ALIASES`, or a similar check,
  so the two values are compared and a mismatch is reported. Note: `aliased()` compares single
  numbers today, so a tier list would need its own check.

Changing the example values to fill the existing fields (for example `ss_claim_age`) will change
other goldens. That is allowed if the golden diff is read, as `CONTRIBUTING.md` asks.

### C2. Contributions have no owner and no end date for a couple

`contributions_until_retirement` is one household amount. But RMDs are now per owner, and the
two members can retire in different years.

- Which member's tax-deferred account gets the contributions? This sets each owner's balance, so
  it sets each owner's RMD.
- "Until retirement" of which member? With retirement ages 60 and 55, the spec does not say
  whether contributions stop at the first or the last retirement, or are split.

**Fix:** Put contributions on each entry in `members` (by account type), and stop each member's
contributions at that member's retirement age. Add a unit test where the two members retire in
different years.

### C3. The senior deduction would have to be copied

Step 3 says "the senior deduction applies only in the years the law gives it." That math (the
$6,000 per person, the 6% phase-out, and the joint and single thresholds) is written inline in
`federal_return._compute` (lines 1784–1795). It is not a function this skill can call. The reuse
list does not mention it. As written, the builder must copy it, which the anti-goal forbids.

**Fix:** Say that a small `senior_deduction(magi, status, seniors, year)` helper is pulled out of
`_compute` and used by both. Add it to the REQ-004-style "source inspection" check, or to a new
acceptance line.

### C4. REQ-008 cannot pass as written

REQ-008's acceptance says "no other skill's saved report changes." But the design's own wiring
changes two of them:

- A new `household-review` adapter adds a line to `tests/golden/household-review.md`.
- Adding the skill to the `conversions-vs-aca` and `conversions-vs-irmaa` entries changes
  `tests/golden/conflict-check.md`, which prints each entry's skills and `quantified_by`.
- C1's fix may also change goldens.

**Fix:** Change the acceptance to: "Only the `household-review` and `conflict-check` goldens
change (plus any listed in the spec), and each diff is read and named in the change."

### C5. The horizon change needs the owner's approval

The household agreed to "age 95 of the older member." The revision moves this to the younger
member's 95th year and calls it "the author's call." It is a better rule, and I asked for it.
But it changes an agreed requirement, so in tenx/v1 it is an exception the owner has not
approved yet.

**Fix:** Add it to Open questions as item 4, with the reason (the survivor may still be alive
when the older member would have turned 95). Keep REQ-002 as written, pending approval.

## Suggestions (nice to have)

1. **Required-field form.** "`household.members` (with `birth_year` and `role`)" must not
   become `household.members[].birth_year` in `REQUIRED`. `facts.require` checks every list
   item, and the example's children (`c1`, `c2`) have no `birth_year`. The contract test would
   then fail. Check adults only, inside `build`.
2. **Qualifying surviving spouse needs an age test over time.** "A dependent child is in
   `household.members`" is checked today. A death at 85 is decades away, and the example
   children (8 and 5) will be adults by then. Use the child's age in the year of death.
3. **Survivor Social Security edge cases.** "The larger of the two benefits being paid" gives
   zero if the dead spouse had not claimed yet, or the survivor has not. Say what happens then,
   or stop. The report's note about the cut under full retirement age is good.
4. **Spousal benefit.** "No new benefit math" means the user must enter a spouse's benefit that
   includes any spousal top-up (for the example spouse with 4 credits, that is the only
   benefit). Say this in SKILL.md and SCHEMA.md.
5. **RMD table for a much younger spouse.** If the sole beneficiary is a spouse more than 10
   years younger, the IRS uses the Joint Life table, not the Uniform table. Add it to "Left
   out" (it overstates the RMD a little), or add the table.
6. **Rule of 55 and 72(t).** REQ-015 counts the 10% penalty on any early traditional withdrawal.
   It ignores the Rule of 55 (from a workplace plan) and 72(t) payments. That overstates the
   penalty. Add them to "Left out."
7. **ACA when one spouse is on Medicare or still working.** `aca_benchmark_premium_annual` is one
   figure for the whole household. Once one spouse is 65, or if one spouse still has job
   coverage, the benchmark is too high. Add this to "Left out," or require a per-person
   benchmark.
8. **Thresholds text vs REQ-014.** The design says the Additional Medicare and NIIT thresholds
   shrink too. NIIT is left out, and payroll taxes are not counted. Either drop those two from
   the text, or say they are listed only for the future. REQ-014 only covers the Social Security
   base amounts, which is right.
9. **IRMAA MAGI.** "IRMAA MAGI is AGI" is true only because tax-exempt interest is not modelled.
   Say that in one line.

### On the open questions

- **Q1 (ranking)** is framed fairly. Step 8 already holds spending the same in every plan, so
  both measures can be computed from the same run. A low-cost option is to show both columns
  and rank by one. Whatever the owner picks, add a REQ for the summary ranking. No REQ covers it
  today.
- **Q2 (key years):** add "the year after the first death" (the first single year) to the list.
  That is where the widow's tax trap shows.
- **Q3 (sensitivity)** is framed fairly. Say whether the three growth rates are
  `retirement.REAL_RETURN_SCENARIOS` (0.03, 0.05, 0.07), so the skill reuses them instead of
  picking new ones.

### tenx/v1 notes

- REQ IDs 001–015 are unique, in order, and each has all four fields.
- REQ-011 to REQ-015 have clear conditions and testable acceptance criteria.
- REQ-008: see C4. REQ-002: see C5.
- REQ-012's acceptance ("single tiers apply from the year whose lookback year was a
  single-filing year") is right, but add the exact year: the first single year is death year
  + 1, so single tiers start in death year + 3.

## Verified Claims (things you confirmed are correct)

Review 1 items, checked:

- **C2 (circular steps): resolved.** The year is solved together until it stops changing. REQ-003
  now tests the gross-up case and the Social Security case.
- **C3 (missing inputs): mostly resolved.** There is now a cited RMD table with provenance
  (REQ-011), an `owner` on tax-deferred and Roth rows, per-member retirement age, wages, and
  benefits, contributions, and a spending field. The open gap is contribution ownership (C2
  above).
- **C4 (required fields): resolved.** There is a full list. Conditional inputs stop and are
  never counted as zero. Unknown early IRMAA years are shown as unknown (REQ-013).
- **C5 (survivor): resolved.** Joint in the death year, then single or qualifying surviving
  spouse. The horizon is fixed (pending approval, C5 above).
- **C6 (domain rules): resolved.** There are two MAGI figures, per-person IRMAA by lookback filing
  status, shrinking non-indexed Social Security bases, the senior deduction's end, the 59½ rule,
  and a stated "Left out" list.

New claims, checked against the code:

- `federal_return.table_for`, `regular_tax`, `taxable_social_security`, `FederalYear.standard_deduction`, and `additional_standard_married` / `_unmarried` all exist and can be called without `compute`.
- `SENIOR_DEDUCTION_YEARS = range(2025, 2029)` exists. The deduction math itself is inline only (C3).
- `healthcare.params_from_assumptions`, `subsidy_at`, `irmaa_position`, `IRMAA_LOOKBACK_YEARS`, and `MEDICARE_AGE` exist.
- IRMAA tier parsing is copied in `skills/medicare-enrollment-timing/run.py` and `lib/pf/review.py`, as the design says.
- `limits.retirement_ages` gives 73 for births 1951–1959 and 75 from 1960. Stopping for births before 1951 avoids its wrong answer there.
- No RMD table exists yet, so a new `lib/pf/rmd.py` registered with `provenance.py` follows `CONTRIBUTING.md`.
- Balance-sheet rows have no `owner` field today. Adding one is new.
- `household.annual_spending` (96000) and `assumptions.state_tax_rate` (0.0) exist in the example. `retirement.ss_claim_age` is `null` there.
- `facts.require` treats `null` as missing and checks `list[].field` on every item (see suggestion 1).
- `conflicts.py` has `conversions-vs-aca` and `conversions-vs-irmaa` with `quantified_by` pointing at `healthcare.magi_conflicts()`. `conflict-check` prints both, so wiring changes its golden (C4).
- Using a word (`not_modelled`) instead of `null` for "not modelled" matches the repo rule that `null` means nobody looked.
