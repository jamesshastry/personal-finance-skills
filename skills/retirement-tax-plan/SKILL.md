---
name: retirement-tax-plan
description: Compare four Roth conversion plans year by year, from now to the younger person's 95th year - no conversions, and filling the 12%, 22%, and 24% brackets. Counts federal and state tax, RMDs, IRMAA, lost ACA subsidy, and the first death, then ranks the plans by money left to heirs after tax. Use when asked how much to convert to Roth each year, whether conversions pay off over a lifetime, or how IRMAA and ACA costs change the answer. Reads figures from a local facts file.
requires:
  - meta.as_of
  - household.members
  - household.balance_sheet
  - household.annual_spending
  - assumptions.state_tax_rate
  - assumptions.irmaa_tiers
  - retirement.planned_retirement_age
  - retirement.ss_claim_age
  - retirement.annual_savings
  - social_security.retirement_monthly
  - retirement_tax_plan.wages_by_member
  - retirement_tax_plan.savings_split
  - retirement_tax_plan.real_growth_rate
  - retirement_tax_plan.inflation_rate
  - retirement_tax_plan.heirs_tax_rate
---

# Retirement tax plan

## The idea

`roth-conversion-window` finds the low-tax years and says "fill a bracket."
It names the side effects and stops. This skill puts a dollar figure on them.

It runs four plans, every year, from the `meta.as_of` year to the year the
younger person turns 95:

- **none**: no conversions.
- **fill_12**: convert up to the top of the 12% bracket each year.
- **fill_22**: convert up to the top of the 22% bracket each year.
- **fill_24**: convert up to the top of the 24% bracket each year.

Each year counts wages, Social Security, RMDs, federal tax, a flat state tax,
IRMAA two years later, and ACA subsidy lost in the years before Medicare. For
a married couple it can model the first death, when the survivor moves to the
single brackets.

## The decision rule

**Rank the plans by money left to heirs after tax**: taxable + Roth +
traditional × (1 − heirs' tax rate), at the end of the last year. Spending is
the same in every plan, so the end balances can be compared fairly.

If money runs out, a plan that leaves spending unpaid is worse, however much
its heirs get. So the plans are ranked first by the spending left unpaid,
least first, and then by money left to heirs. The summary then shows the
unpaid spending and the first year money runs out.

Do not rank by total tax paid. Tax paid in different years is not the same
size of cost, and the plans end with different balances. The tax, IRMAA, and
ACA totals are in the table to explain the result, not to decide it.

Then check whether the winner holds. The report reruns the plans at three
growth rates and two heirs' tax rates. If the winner changes, treat the
ranking as close.

## How to read the report

1. **Summary.** The ranking, and how much more the winner leaves than doing
   nothing.
2. **Does the winner hold?** Six cases. If the winner is the same in all six,
   the answer does not depend much on the guesses.
3. **Key years.** Only the years where something changes: retirement, ages 63
   and 65, the first RMD, the first death, the first single year, and the last
   year. The full table is saved with `--structured-output`.
4. **Flagged years.** Years a plan crosses an IRMAA tier or the ACA limit.
   One dollar over an IRMAA tier costs the whole surcharge for that tier, so
   a slightly smaller conversion can save it.
5. **Basis and limits.** What the numbers assume and what they leave out.

The weakest inputs are the heirs' tax rate and the growth rate. Both are
guesses about the far future.

## What it will not do

- It does not search for the best amount each year. The best path may sit
  between two plans.
- It does not use random returns. Growth is a fixed rate.
- It does not guess. A missing field stops the skill and is named. An
  unknown IRMAA year is shown as unknown and left out of the totals.
- It does not compute a Social Security benefit. Each person's benefit comes
  from the facts file. A spouse gets the larger of their own benefit and the
  spousal amount: half the worker's full benefit, cut for a claim before
  full retirement age. The own benefit starts at the spouse's claim age. The
  top-up to the spousal amount starts only once the worker has filed too.
  The earnings test (benefits held back while a person under full
  retirement age still works) is ignored.
- A dependent counts as a child only while under 19. This decides the
  surviving-spouse filing status and the size of the ACA household. The rule
  for full-time students is left out.
- It leaves out capital gains on taxable withdrawals, tax on dividends and
  interest, the 3.8% tax on investment income, Roth five-year rules, state
  rules for Social Security or retirement income, ACA premiums that rise with
  age, Medicaid, gifts to charity made straight from an IRA, and the timing
  of heirs' 10-year payout.
- It does not support married filing separately.
- It does not change the facts file, make trades, or file anything.

## Closing

1. **Name the winner** and how much more it leaves than no conversions.
2. **Say whether it holds** across the six cases.
3. **Point at the flagged years.** That is where the next dollar of
   conversion costs the most.
4. **Pay the conversion tax from taxable money while there is some.** That is
   what the plans assume. Before 59½, a conversion is cut so its tax fits in
   the taxable money left. After 59½, once taxable money is gone, the tax is
   paid from more traditional money, which is itself taxed. The report counts
   that tax.

---

*Not financial, tax, or legal advice. Tax tables, IRMAA tiers, and ACA
figures change every year. Check current figures before converting.*
