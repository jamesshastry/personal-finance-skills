# Retirement tax plan

## Summary

**The fill-to-12% plan leaves the most to heirs after tax: $233,325 more than the no-conversion plan.**

Money left to heirs after tax is taxable + Roth + traditional × (1 − 24%), at the end of 2057. Spending is the same in every plan: $80,000 a year.

| Rank | Plan | Left to heirs after tax | Lifetime tax | Lifetime IRMAA | ACA subsidy lost | Heirs' tax |
|---|---|---|---|---|---|---|
| 1 | **fill_12** | $2,231,853 | $213,644 | $0 | $0 | $0 |
| 2 | fill_22 | $2,062,286 | $227,778 | $9,600 | $0 | $0 |
| 3 | none | $1,998,528 | $416,167 | $13,440 | $0 | $164,254 |
| 4 | fill_24 | $1,982,528 | $233,536 | $16,320 | $0 | $0 |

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
| 2026 | p1 68, p2 64 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,040,000 | $156,000 | $176,800 |
| 2027 | p1 69, p2 65 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,081,600 | $162,240 | $100,672 |
| 2031 | p1 73, p2 69 | joint | $89,947 | $0 | $1,423 | $711 | $0 | — | $27,547 | $1,236,670 | $189,798 | $45,416 |
| 2037 | p1 79, p2 75 | joint | $121,380 | $0 | $8,648 | $3,810 | $0 | — | $58,980 | $1,324,031 | $240,155 | $144,608 |
| 2040 | p1 82, p2 78 | joint | $127,470 | $0 | $9,417 | $4,131 | $0 | — | $65,070 | $1,284,988 | $270,142 | $267,081 |
| 2041 | p2 79 | single | $105,300 | $0 | $12,420 | $4,024 | $0 | — | $60,900 | $1,273,051 | $280,947 | $286,975 |
| 2057 | p2 95 | single | $127,700 | $0 | $17,348 | $5,145 | $960 | — | $83,300 | $684,393 | $526,209 | $952,180 |

### fill_12

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | p1 68, p2 64 | joint | $0 | $140,650 | $11,600 | $5,040 | $0 | $0 | $0 | $893,724 | $302,276 | $159,494 |
| 2027 | p1 69, p2 65 | joint | $0 | $148,300 | $11,600 | $5,040 | $0 | — | $0 | $775,241 | $468,599 | $65,369 |
| 2031 | p1 73, p2 69 | joint | $75,329 | $49,020 | $11,600 | $5,040 | $0 | — | $12,929 | $507,282 | $852,034 | $0 |
| 2037 | p1 79, p2 75 | joint | $68,961 | $49,020 | $11,600 | $5,040 | $0 | — | $6,561 | $67,522 | $1,416,250 | $0 |
| 2040 | p1 82, p2 78 | joint | $62,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,596,195 | $0 |
| 2041 | p2 79 | single | $44,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,623,019 | $0 |
| 2057 | p2 95 | single | $44,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,231,853 | $0 |

### fill_22

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | p1 68, p2 64 | joint | $0 | $245,519 | $35,932 | $10,570 | $0 | $0 | $0 | $784,660 | $411,340 | $128,438 |
| 2027 | p1 69, p2 65 | joint | $0 | $247,232 | $35,932 | $10,570 | $0 | — | $0 | $558,925 | $684,915 | $2,013 |
| 2031 | p1 73, p2 69 | joint | $62,400 | $0 | $0 | $0 | $1,920 | — | $0 | $0 | $1,198,321 | $0 |
| 2037 | p1 79, p2 75 | joint | $62,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,392,419 | $0 |
| 2040 | p1 82, p2 78 | joint | $62,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,509,144 | $0 |
| 2041 | p2 79 | single | $44,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,532,486 | $0 |
| 2057 | p2 95 | single | $44,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,062,286 | $0 |

### fill_24

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | p1 68, p2 64 | joint | $0 | $437,400 | $82,048 | $20,177 | $0 | $0 | $0 | $585,104 | $610,896 | $70,485 |
| 2027 | p1 69, p2 65 | joint | $0 | $327,310 | $82,048 | $20,177 | $0 | — | $0 | $151,896 | $975,734 | $0 |
| 2031 | p1 73, p2 69 | joint | $62,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,167,633 | $0 |
| 2037 | p1 79, p2 75 | joint | $62,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,356,018 | $0 |
| 2040 | p1 82, p2 78 | joint | $62,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,468,198 | $0 |
| 2041 | p2 79 | single | $44,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,489,902 | $0 |
| 2057 | p2 95 | single | $44,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,982,528 | $0 |

## Flagged years

These are the years a plan crosses an IRMAA tier or the ACA subsidy limit. Going one dollar over an IRMAA tier costs the whole surcharge for that tier.

- **none**: 2042 (IRMAA tier)
- **fill_12**: 2026 (ACA limit)
- **fill_22**: 2026 (IRMAA tier, ACA limit)
- **fill_24**: 2026 (IRMAA tier, ACA limit)

## Basis and limits

**Weakest inputs:** the heirs' tax rate (24%) and the growth rate (4%). Both are guesses about the far future, and both can change the winner. The section above checks how much.

- All money is in today's dollars. The first row is the full year 2026.
- Tax brackets and the standard deduction are held at the latest tax table year, in today's dollars. IRMAA tiers and the ACA poverty line come from the facts file (`assumptions.irmaa_tiers`, `assumptions.irmaa_tiers_single`, and `assumptions.fpl_base`) and are held at those values.
- Years after 2026 use tax figures projected from the latest tax table (2026).
- The Social Security tax base amounts are fixed in law and not indexed. They shrink each year in today's dollars by the inflation rate (2.5%).
- Every account grows at a fixed growth rate of 4% a year after inflation. There are no random returns.
- State tax is a flat 5% of federal taxable income.
- Savings come out of wages. The pre-tax share lowers taxable wages. Each share stops when its owner retires.
- Spending and tax are paid from taxable money first, then traditional, then Roth. Taxable money is the taxable and cash rows. HSA and education accounts are not used.
- Known IRMAA and any ACA subsidy lost against the no-conversion plan are paid out of the household's money each year.
- The ACA household is the living adults plus the dependents under 19 in that year.
- p2's Social Security is $18,000 a year from age 67. This is p2's own benefit. It is at least as large as the spousal amount.
- p1 dies at age 82, in 2040. p2 files jointly that year. From 2041, p2 files as single.
- The survivor keeps the larger of the two Social Security benefits. This ignores the cut for a survivor who is under full retirement age. All accounts pass to the survivor.

**Left out:** capital gains on taxable withdrawals; tax each year on dividends and interest; the 3.8% tax on investment income; Roth five-year rules; state rules that exempt Social Security or retirement income; ACA premiums that rise with age; Medicaid; gifts to charity made straight from an IRA; the timing of heirs' 10-year payout; and the rule that lets a full-time student count as a child after 18. The earnings test (benefits held back while a person under full retirement age still works) is ignored. Married filing separately is not supported.

The skill does not search for the best amount to convert each year. The best path may sit between two plans.

---

*Not financial, tax, or legal advice. Thresholds are in `lib/pf/retirement_plan.py` with their reasons; every figure above is derived, not restated. The comparison is in `lib/pf/retirement_plan_compare.py`.*
