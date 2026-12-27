"""The Uniform Lifetime Table for required minimum distributions."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from pf import provenance, rmd  # noqa: E402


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


def test_table_covers_every_age_from_72_to_120():
    assert sorted(rmd.UNIFORM_LIFETIME) == list(range(72, 121))


def test_table_is_registered_with_provenance():
    names = [t.name for t in provenance.registry()]
    assert any("Uniform Lifetime" in n for n in names)
