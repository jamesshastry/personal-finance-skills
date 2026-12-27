# Retirement tax plan

## Summary

**fill_12 leaves the most to heirs after tax: $606,552 more than none.**

Money left to heirs after tax is taxable + Roth + traditional × (1 − 24%), at the end of 2082. Spending is the same in every plan: $96,000 a year.

| Rank | Plan | Left to heirs after tax | Lifetime tax | Lifetime IRMAA | ACA subsidy lost | Heirs' tax |
|---|---|---|---|---|---|---|
| 1 | **fill_12** | $5,760,910 | $495,944 | $0 | $0 | $0 |
| 2 | none | $5,154,359 | $878,885 | $42,348 | $0 | $322,965 |
| 3 | fill_22 | $4,989,097 | $487,973 | $0 | $0 | $0 |
| 4 | fill_24 | $4,953,157 | $487,311 | $0 | $0 | $0 |

Lifetime tax is federal tax, state tax, and any early withdrawal penalty. Heirs' tax is the traditional money left at the end times 24%.

The plans:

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

**The winner does not change.** fill_12 leaves the most in all 6 cases.

Growth stays the same in every year of each run. This is not a Monte Carlo test, and it does not show what happens in a bad market.

## Key years

Each table shows only the key years: the first year, each person's retirement year, the years each person turns 63 and 65, each owner's first RMD year, the first death, the first single-filing year, and the last year. A year that is key for more than one reason is shown once. Run with `--structured-output` to save every year of every plan.

Income is wages after pre-tax savings, plus Social Security, plus RMDs. Balances are at the end of the year. "unknown" means the IRMAA for that year cannot be worked out. "—" means there is no ACA subsidy figure that year.

### none

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | a1 41, a2 39 | joint | $150,600 | $0 | $15,472 | $0 | $0 | — | $0 | $352,976 | $4,368 | $124,725 |
| 2045 | a1 60, a2 58 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,559,167 | $130,071 | $1,127,405 |
| 2047 | a1 62, a2 60 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,686,395 | $145,227 | $1,011,185 |
| 2048 | a1 63, a2 61 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,753,850 | $151,036 | $951,792 |
| 2050 | a1 65, a2 63 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $1,896,965 | $163,361 | $825,785 |
| 2052 | a1 67, a2 65 | joint | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $2,051,757 | $176,691 | $729,431 |
| 2060 | a1 75, a2 73 | joint | $152,955 | $0 | $13,838 | $0 | $0 | — | $109,755 | $2,693,826 | $241,814 | $585,489 |
| 2062 | a1 77, a2 75 | joint | $160,378 | $0 | $15,471 | $0 | $0 | — | $117,178 | $2,668,839 | $261,546 | $734,060 |
| 2070 | a1 85, a2 83 | joint | $194,232 | $0 | $22,919 | $0 | $0 | — | $151,032 | $2,356,101 | $357,944 | $1,608,599 |
| 2073 | a2 86 | single | $186,221 | $0 | $31,553 | $0 | $4,235 | — | $147,821 | $2,183,020 | $402,638 | $2,007,457 |
| 2082 | a2 95 | single | $202,189 | $0 | $35,385 | $0 | $4,235 | — | $163,789 | $1,345,690 | $573,079 | $3,558,555 |

### fill_12

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | a1 41, a2 39 | joint | $150,600 | $0 | $15,472 | $0 | $0 | — | $0 | $352,976 | $4,368 | $124,725 |
| 2045 | a1 60, a2 58 | joint | $0 | $133,000 | $11,600 | $0 | $0 | $0 | $0 | $1,420,847 | $268,391 | $1,115,341 |
| 2047 | a1 62, a2 60 | joint | $0 | $133,000 | $11,600 | $0 | $0 | $0 | $0 | $1,254,615 | $577,007 | $973,526 |
| 2048 | a1 63, a2 61 | joint | $0 | $133,000 | $11,600 | $0 | $0 | $0 | $0 | $1,166,480 | $738,407 | $900,563 |
| 2050 | a1 65, a2 63 | joint | $0 | $134,650 | $11,600 | $0 | $0 | $0 | $0 | $977,776 | $1,082,550 | $745,764 |
| 2052 | a1 67, a2 65 | joint | $38,400 | $103,660 | $11,600 | $0 | $0 | — | $0 | $804,118 | $1,424,330 | $618,271 |
| 2060 | a1 75, a2 73 | joint | $52,746 | $90,034 | $11,600 | $0 | $0 | — | $9,546 | $140,653 | $2,899,205 | $232,372 |
| 2062 | a1 77, a2 75 | joint | $45,065 | $40,850 | $4,776 | $0 | $0 | — | $1,865 | $0 | $3,279,551 | $130,158 |
| 2070 | a1 85, a2 83 | joint | $43,200 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,160,451 | $0 |
| 2073 | a2 86 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,492,945 | $0 |
| 2082 | a2 95 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $5,760,910 | $0 |

### fill_22

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | a1 41, a2 39 | joint | $150,600 | $93,000 | $35,932 | $0 | $0 | — | $0 | $256,256 | $101,088 | $103,447 |
| 2045 | a1 60, a2 58 | joint | $0 | $30,576 | $0 | $0 | $0 | — | $0 | $0 | $1,689,237 | $791,384 |
| 2047 | a1 62, a2 60 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,831,622 | $647,744 |
| 2048 | a1 63, a2 61 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,904,887 | $573,814 |
| 2050 | a1 65, a2 63 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,060,325 | $416,964 |
| 2052 | a1 67, a2 65 | joint | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,228,448 | $287,250 |
| 2060 | a1 75, a2 73 | joint | $43,200 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,930,366 | $0 |
| 2062 | a1 77, a2 75 | joint | $43,200 | $0 | $0 | $0 | $0 | — | $0 | $0 | $3,057,464 | $0 |
| 2070 | a1 85, a2 83 | joint | $43,200 | $0 | $0 | $0 | $0 | — | $0 | $0 | $3,678,379 | $0 |
| 2073 | a2 86 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $3,950,679 | $0 |
| 2082 | a2 95 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,989,097 | $0 |

### fill_24

| Year | Ages | Filing | Income | Conversion | Federal tax | State tax | IRMAA | ACA subsidy lost | RMD | Traditional | Roth | Taxable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 | a1 41, a2 39 | joint | $150,600 | $285,150 | $82,048 | $0 | $0 | — | $0 | $56,420 | $300,924 | $55,486 |
| 2045 | a1 60, a2 58 | joint | $0 | $30,576 | $0 | $0 | $0 | — | $0 | $0 | $1,689,237 | $782,963 |
| 2047 | a1 62, a2 60 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,831,622 | $638,637 |
| 2048 | a1 63, a2 61 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $1,904,887 | $564,342 |
| 2050 | a1 65, a2 63 | joint | $0 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,060,325 | $406,719 |
| 2052 | a1 67, a2 65 | joint | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,228,448 | $276,170 |
| 2060 | a1 75, a2 73 | joint | $43,200 | $0 | $0 | $0 | $0 | — | $0 | $0 | $2,915,201 | $0 |
| 2062 | a1 77, a2 75 | joint | $43,200 | $0 | $0 | $0 | $0 | — | $0 | $0 | $3,041,061 | $0 |
| 2070 | a1 85, a2 83 | joint | $43,200 | $0 | $0 | $0 | $0 | — | $0 | $0 | $3,655,931 | $0 |
| 2073 | a2 86 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $3,925,429 | $0 |
| 2082 | a2 95 | single | $38,400 | $0 | $0 | $0 | $0 | — | $0 | $0 | $4,953,157 | $0 |

## Flagged years

These are the years a plan crosses an IRMAA tier or the ACA subsidy limit. A tier is a cliff: one dollar over it costs the whole step.

- **none**: none
- **fill_12**: 2045 (ACA limit)
- **fill_22**: none
- **fill_24**: none

## Basis and limits

**Weakest inputs:** the heirs' tax rate (24%) and the growth rate (4%). Both are guesses about the far future, and both can change the winner. The section above checks how much.

- All money is in today's dollars. The first row is the full year 2026.
- Tax brackets, the standard deduction, IRMAA tiers, and the ACA poverty line are held at the latest tax table year, in today's dollars.
- Years after 2026 use tax figures projected from the latest tax table (2026).
- The Social Security tax base amounts are fixed in law and not indexed. They shrink each year in today's dollars by the inflation rate (2.5%).
- Every account grows at a fixed growth rate of 4% a year after inflation. There are no random returns.
- State tax is a flat 0% of federal taxable income.
- Savings come out of wages. The pre-tax share lowers taxable wages. Each share stops when its owner retires.
- Spending and tax are paid from taxable money first, then traditional, then Roth. Taxable money is the taxable and cash rows. HSA and education accounts are not used.
- Known IRMAA and any ACA subsidy lost against the none plan are paid out of the household's money each year.
- a1 dies at age 85, in 2070. a2 files jointly that year. A dependent is listed, so a2 then files as a qualifying surviving spouse for 2 years. The skill does not check the child's age. From 2073, a2 files as single.
- The survivor keeps the larger of the two Social Security benefits. This ignores the cut for a survivor who is under full retirement age. All accounts pass to the survivor.

**Left out:** capital gains on taxable withdrawals; tax each year on dividends and interest; the NIIT; Roth five-year rules; state rules that exempt Social Security or retirement income; ACA premiums that rise with age; Medicaid; qualified charitable distributions; and the timing of heirs' 10-year payout. Married filing separately is not supported.

There is no optimizer. The best path may sit between two plans.

---

*Not financial, tax, or legal advice. Thresholds are in `lib/pf/retirement_plan.py` with their reasons; every figure above is derived, not restated. The comparison is in `lib/pf/retirement_plan_compare.py`.*
