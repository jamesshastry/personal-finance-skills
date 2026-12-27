"""Required minimum distributions (RMDs) from pre-tax retirement accounts.

The RMD for a year is the account balance on December 31 of the year before,
divided by a number from the IRS Uniform Lifetime Table. The number depends on
the owner's age in the year of the RMD.

This table is for an owner whose spouse is not the only heir, or whose spouse
is not more than 10 years younger. Other cases use other tables. They are out
of scope here.
"""

from __future__ import annotations

RMD_SOURCE = (
    "26 CFR 1.401(a)(9)-9(c), Uniform Lifetime Table, "
    "https://www.ecfr.gov/current/title-26/section-1.401(a)(9)-9 ; "
    "IRS Publication 590-B, Appendix B, Table III"
)

# Checked on 2026-12-26: a script compared all 49 rows (ages 72 to 119,
# and "120+") with the eCFR text as of 2026-12-01. Every number matched.
# The owner approved marking it verified.
RMD_VERIFIED = "2026-12-26"

#: Age of the owner -> divisor. Age 120 and up all use the 120 factor.
UNIFORM_LIFETIME: dict[int, float] = {
    72: 27.4,
    73: 26.5,
    74: 25.5,
    75: 24.6,
    76: 23.7,
    77: 22.9,
    78: 22.0,
    79: 21.1,
    80: 20.2,
    81: 19.4,
    82: 18.5,
    83: 17.7,
    84: 16.8,
    85: 16.0,
    86: 15.2,
    87: 14.4,
    88: 13.7,
    89: 12.9,
    90: 12.2,
    91: 11.5,
    92: 10.8,
    93: 10.1,
    94: 9.5,
    95: 8.9,
    96: 8.4,
    97: 7.8,
    98: 7.3,
    99: 6.8,
    100: 6.4,
    101: 6.0,
    102: 5.6,
    103: 5.2,
    104: 4.9,
    105: 4.6,
    106: 4.3,
    107: 4.1,
    108: 3.9,
    109: 3.7,
    110: 3.5,
    111: 3.4,
    112: 3.3,
    113: 3.1,
    114: 3.0,
    115: 2.9,
    116: 2.8,
    117: 2.7,
    118: 2.5,
    119: 2.3,
    120: 2.0,
}

_LOWEST_AGE = min(UNIFORM_LIFETIME)
_HIGHEST_AGE = max(UNIFORM_LIFETIME)


def divisor(age: int) -> float:
    """The table number for this age. Ages over 120 use the 120 number."""
    if age < _LOWEST_AGE:
        raise ValueError(
            f"The table starts at age {_LOWEST_AGE}. Got age {age}.")
    return UNIFORM_LIFETIME[min(age, _HIGHEST_AGE)]


def rmd(prior_year_end_balance: float, age: int) -> float:
    """The RMD: last December 31 balance divided by the table number."""
    return prior_year_end_balance / divisor(age)
