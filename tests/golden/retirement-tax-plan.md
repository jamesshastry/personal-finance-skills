# Retirement tax plan

## Summary

**The fill-to-12% plan leaves the most to heirs after tax: $659,798 more than the no-conversion plan.**

Money left to heirs after tax is taxable + Roth + traditional × (1 − 24%), at the end of 2082. Spending is the same in every plan: $96,000 a year.

| Rank | Plan | Left to heirs after tax | Lifetime tax | Lifetime IRMAA | ACA subsidy lost | Heirs' tax |
|---|---|---|---|---|---|---|
| 1 | **fill_12** | $6,291,233 | $512,956 | $0 | $0 | $0 |
| 2 | none | $5,631,436 | $928,027 | $42,348 | $0 | $322,965 |
| 3 | fill_22 | $5,557,293 | $487,973 | $0 | $0 | $0 |
| 4 | fill_24 | $5,521,354 | $487,311 | $0 | $0 | $0 |

Lifetime tax is federal tax, state tax, and any early withdrawal penalty. Heirs' tax is the traditional money left at the end times 24%.

The plans, by the short names used in the tables:

- **none**: no conversions.
- **fill_12**: convert up to the top of the 12% bracket each year.
- **fill_22**: convert up to the top of the 22% bracket each year.
- **fill_24**: convert up to the top of the 24% bracket each year.

## Does the winner hold?

The four plans are run again at each growth rate below and at two heirs' tax rates: the given 24%, and 14%, which is 10 points lower. The base case uses 4% growth.

| Growth after inflation | Heirs' tax rate | Winner |
|---|---|---|
| 3% | 24% | fill_12 |
| 3% | 14% | fill_12 |
| 5% | 24% | fill_12 |
| 5% | 14% | fill_12 |
| 7% | 24% | fill_12 |
| 7% | 14% | fill_12 |

**The winner does not change.** The fill-to-12% plan leaves the most in all 6 cases.

Growth stays the same in every year of each run. The check does not use random returns, so it does not show what a bad market would do.

## Key years

Each table shows only the key years: the first year, each person's retirement year, the years each person turns 63 and 65, the first RMD year of each person who has traditional money, the first death, the first single-filing year, and the last year. A year that is key for more than one reason is shown once. Run with `--structured-output` to save every year of every plan.

Income is wages after pre-tax savings, plus Social Security, plus RMDs. Balances are at the end of the year. "unknown" means the IRMAA for that year cannot be worked out. "—" means there is no ACA subsidy figure that year.

When the no-conversion plan's income is under the poverty line, the skill has no subsidy figure for it, so the subsidy lost shows $0. Medicaid is not counted.

### none

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | a1 41, a2 39 | joint | $150,600 | $0 | $15,472 | $0 | $0 | — | $0 | $352,976 | $4,368 | $124,725 |
| 2045 | a1 60, a2 58 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,559,167 | $130,071 | $1,127,405 |
| 2047 | a1 62, a2 60 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,686,395 | $145,227 | $1,011,185 |
| 2048 | a1 63, a2 61 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,753,850 | $151,036 | $951,792 |
| 2050 | a1 65, a2 63 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,896,965 | $163,361 | $825,785 |
| 2052 | a1 67, a2 65 | joint | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $2,051,757 | $176,691 | $729,431 |
| 2060 | a1 75, a2 73 | joint | $167,355 | $0 | $16,531 | $0 | $0 | — | $109,755 | $2,693,826 | $241,814 | $700,973 |
| 2070 | a1 85, a2 83 | joint | $208,632 | $0 | $25,612 | $0 | $0 | — | $151,032 | $2,356,101 | $357,944 | $1,925,724 |
| 2071 | a2 84 | single | $178,644 | $0 | $29,734 | $0 | $0 | — | $140,244 | $2,304,491 | $372,261 | $2,057,780 |
| 2082 | a2 95 | single | $202,189 | $0 | $35,385 | $0 | $4,235 | — | $163,789 | $1,345,690 | $573,079 | $4,035,633 |

### fill_12

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | a1 41, a2 39 | joint | $150,600 | $0 | $15,472 | $0 | $0 | — | $0 | $352,976 | $4,368 | $124,725 |
| 2045 | a1 60, a2 58 | joint | $0 | $133,000 | $11,600 | $0 | $0 | $0 | $0 | $1,420,847 | $268,391 | $1,115,341 |
| 2047 | a1 62, a2 60 | joint | $0 | $133,000 | $11,600 | $0 | $0 | $0 | $0 | $1,254,615 | $577,007 | $973,526 |
| 2048 | a1 63, a2 61 | joint | $0 | $133,000 | $11,600 | $0 | $0 | $0 | $0 | $1,166,480 | $738,407 | $900,563 |
| 2050 | a1 65, a2 63 | joint | $0 | $134,650 | $11,600 | $0 | $0 | $0 | $0 | $977,776 | $1,082,550 | $745,764 |
| 2052 | a1 67, a2 65 | joint | $38,400 | $103,660 | $11,600 | $0 | $0 | — | $0 | $804,118 | $1,424,330 | $618,271 |
| 2060 | a1 75, a2 73 | joint | $70,578 | $74,362 | $11,600 | $0 | $0 | — | $12,978 | $241,195 | $2,795,093 | $354,227 |
| 2070 | a1 85, a2 83 | joint | $57,600 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,464,737 | $26,952 |
| 2071 | a2 84 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,611,453 | $0 |
| 2082 | a2 95 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $6,291,233 | $0 |

### fill_22

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | a1 41, a2 39 | joint | $150,600 | $93,000 | $35,932 | $0 | $0 | — | $0 | $256,256 | $101,088 | $103,447 |
| 2045 | a1 60, a2 58 | joint | $0 | $30,576 | $0 | $0 | $0 | $0 | $0 | $0 | $1,689,237 | $791,384 |
| 2047 | a1 62, a2 60 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,831,622 | $647,744 |
| 2048 | a1 63, a2 61 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,904,887 | $573,814 |
| 2050 | a1 65, a2 63 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,060,325 | $416,964 |
| 2052 | a1 67, a2 65 | joint | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,228,448 | $287,250 |
| 2060 | a1 75, a2 73 | joint | $57,600 | $0 | $0 | $0 | $0 | — | $0 | $0 | $3,048,651 | $0 |
| 2070 | a1 85, a2 83 | joint | $57,600 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,033,272 | $0 |
| 2071 | a2 84 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,134,699 | $0 |
| 2082 | a2 95 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $5,557,293 | $0 |

### fill_24

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | a1 41, a2 39 | joint | $150,600 | $285,150 | $82,048 | $0 | $0 | — | $0 | $56,420 | $300,924 | $55,486 |
| 2045 | a1 60, a2 58 | joint | $0 | $30,576 | $0 | $0 | $0 | $0 | $0 | $0 | $1,689,237 | $782,963 |
| 2047 | a1 62, a2 60 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,831,622 | $638,637 |
| 2048 | a1 63, a2 61 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,904,887 | $564,342 |
| 2050 | a1 65, a2 63 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,060,325 | $406,719 |
| 2052 | a1 67, a2 65 | joint | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,228,448 | $276,170 |
| 2060 | a1 75, a2 73 | joint | $57,600 | $0 | $0 | $0 | $0 | — | $0 | $0 | $3,033,486 | $0 |
| 2070 | a1 85, a2 83 | joint | $57,600 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,010,825 | $0 |
| 2071 | a2 84 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,111,354 | $0 |
| 2082 | a2 95 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $5,521,354 | $0 |

## Flagged years

These are the years a plan crosses an IRMAA tier or the ACA subsidy limit. Going one dollar over an IRMAA tier costs the whole surcharge for that tier.

- **none**: none
- **fill_12**: 2045 (ACA limit)
- **fill_22**: none
- **fill_24**: none

## Basis and limits

**Weakest inputs:** the heirs' tax rate (24%) and the growth rate (4%). Both are guesses about the far future, and both can change the winner. The section above checks how much.

- All money is in today's dollars. The first row is the full year 2026.
- Tax brackets and the standard deduction are held at the latest tax table year, in today's dollars. IRMAA tiers and the ACA poverty line come from the facts file (`assumptions.irmaa_tiers`, `assumptions.irmaa_tiers_single`, and `assumptions.fpl_base`) and are held at those values.
- Years after 2026 use tax figures projected from the latest tax table (2026).
- The Social Security tax base amounts are fixed in law and not indexed. They shrink each year in today's dollars by the inflation rate (2.5%).
- Every account grows at a fixed growth rate of 4% a year after inflation. There are no random returns.
- State tax is a flat 0% of federal taxable income.
- Savings come out of wages. The pre-tax share lowers taxable wages. Each share stops when its owner retires.
- Spending and tax are paid from taxable money first, then traditional, then Roth. Taxable money is the taxable and cash rows. HSA and education accounts are not used.
- Known IRMAA and any ACA subsidy lost against the no-conversion plan are paid out of the household's money each year.
- The ACA household is the living adults plus the dependents under 19 in that year.
- a2's own Social Security is $4,800 a year from age 67. A spousal top-up of $14,400 a year is added from 2054, once both a2 and a1 have filed. Together they make the spousal amount: half of a1's full benefit, cut if it starts before a2's full retirement age.
- a1 dies at age 85, in 2070. a2 files jointly that year. No dependent is under 19 by then, so from 2071, a2 files as single. A dependent counts as a child only while under 19 at the end of the year.
- The survivor keeps the larger of the two Social Security benefits. This ignores the cut for a survivor who is under full retirement age. All accounts pass to the survivor.

**Left out:** capital gains on taxable withdrawals; tax each year on dividends and interest; the 3.8% tax on investment income; Roth five-year rules; state rules that exempt Social Security or retirement income; ACA premiums that rise with age; Medicaid; gifts to charity made straight from an IRA; the timing of heirs' 10-year payout; and the rule that lets a full-time student count as a child after 18. The earnings test (benefits held back while a person under full retirement age still works) is ignored. Married filing separately is not supported.

The skill does not search for the best amount to convert each year. The best path may sit between two plans.

---

*Not financial, tax, or legal advice. Thresholds are in `lib/pf/retirement_plan.py` with their reasons; every figure above is derived, not restated. The comparison is in `lib/pf/retirement_plan_compare.py`.*
