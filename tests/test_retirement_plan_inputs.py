"""Turning a facts file into retirement-tax-plan inputs."""

import copy
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from pf import retirement as R  # noqa: E402
from pf import retirement_plan_inputs as I  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "retirement-older-couple.yml"


@pytest.fixture
def older_couple():
    return yaml.safe_load(FIXTURE.read_text())


@pytest.fixture
def single_filer(older_couple):
    d = copy.deepcopy(older_couple)
    d["household"]["members"] = [m for m in d["household"]["members"]
                                 if m["id"] != "p2"]
    d["household"]["balance_sheet"] = [
        r for r in d["household"]["balance_sheet"] if r.get("owner") != "p2"]
    plan = d["retirement_tax_plan"]
    for k in ("spouse_retirement_age", "spouse_claim_age", "first_death"):
        plan.pop(k)
    plan["wages_by_member"].pop("p2")
    plan["savings_split"] = [
        {"owner": "p1", "account_type": "tax_deferred", "share": 0.7},
        {"owner": "p1", "account_type": "taxable", "share": 0.3}]
    d["social_security"].pop("spouse_own_projected_monthly")
    return d


def test_older_couple_parses(older_couple):
    inp = I.from_facts(older_couple)
    assert isinstance(inp, I.Inputs) and inp.married and len(inp.people) == 2
    assert inp.first_death == ("p1", 82)


def test_values_are_read_from_the_right_fields(older_couple):
    inp = I.from_facts(older_couple)
    assert inp.as_of_year == 2026
    assert [p.id for p in inp.people] == ["p1", "p2"]
    p1, p2 = inp.people
    assert (p1.birth_year, p1.retirement_age, p1.claim_age) == (1958, 65, 70)
    assert (p2.birth_year, p2.retirement_age, p2.claim_age) == (1962, 60, 67)
    assert (p1.rmd_age, p2.rmd_age) == (73, 75)
    assert p1.ss_annual == 12 * 3700
    assert p2.ss_annual == pytest.approx(12 * 1500)
    assert inp.taxable == 250000          # taxable and cash rows, not the HSA
    assert inp.traditional == {"p1": 600000, "p2": 400000}
    assert inp.roth == {"p1": 100000, "p2": 50000}
    assert inp.household_size == 2 and inp.dependent_birth_years == ()
    assert inp.spending == 80000 and inp.heirs_rate == 0.24
    assert inp.prior_irmaa_magi == {2024: 60000, 2025: 70000}
    assert len(inp.irmaa_joint) == 3 and len(inp.irmaa_single) == 3
    assert inp.aca is not None and inp.aca.computable


def test_prior_magi_keys_are_ints_even_when_strings(older_couple):
    older_couple["retirement_tax_plan"]["prior_irmaa_magi"] = {
        "2024": 1, "2025": 2}
    assert I.from_facts(older_couple).prior_irmaa_magi == {2024: 1.0, 2025: 2.0}


def test_prior_magi_is_optional(older_couple):
    older_couple["retirement_tax_plan"].pop("prior_irmaa_magi")
    assert I.from_facts(older_couple).prior_irmaa_magi == {}


def test_dependents_are_counted(older_couple):
    older_couple["household"]["members"].append(
        {"id": "c1", "role": "dependent", "birth_year": 2015})
    inp = I.from_facts(older_couple)
    assert inp.household_size == 3 and inp.dependent_birth_years == (2015,)


def test_missing_owner_on_tax_deferred_row_is_named(older_couple):
    older_couple["household"]["balance_sheet"][0].pop("owner")
    assert "household.balance_sheet[0].owner" in I.from_facts(older_couple)


def test_missing_owner_on_roth_row_is_named(older_couple):
    older_couple["household"]["balance_sheet"][2].pop("owner")
    assert "household.balance_sheet[2].owner" in I.from_facts(older_couple)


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


def test_single_tiers_not_needed_for_not_modelled_couple(older_couple):
    older_couple["retirement_tax_plan"]["first_death"] = "not_modelled"
    older_couple["assumptions"].pop("irmaa_tiers_single")
    inp = I.from_facts(older_couple)
    assert inp.irmaa_single == []


def test_aca_inputs_needed_with_a_gap_year(older_couple):
    older_couple["assumptions"].pop("fpl_base")
    assert "assumptions.fpl_base" in I.from_facts(older_couple)  # p2 is 64


def test_aca_inputs_not_needed_without_a_gap_year(older_couple):
    older_couple["household"]["members"][1]["birth_year"] = 1960  # 65+ already
    older_couple["assumptions"].pop("fpl_base")
    assert I.from_facts(older_couple).aca is None


def test_gap_year_in_the_future_needs_aca_inputs(older_couple):
    # p2 is 64 now but retires at 65 or later: no gap. At 64 she is in a gap
    # only if she has retired by then.
    older_couple["retirement_tax_plan"]["spouse_retirement_age"] = 64
    older_couple["assumptions"].pop("fpl_base")
    assert "assumptions.fpl_base" in I.from_facts(older_couple)
    older_couple["retirement_tax_plan"]["spouse_retirement_age"] = 65
    assert I.from_facts(older_couple).aca is None


def test_single_filer_needs_no_spouse_fields(single_filer):
    inp = I.from_facts(single_filer)
    assert isinstance(inp, I.Inputs)
    assert not inp.married and inp.first_death is None
    assert len(inp.people) == 1 and len(inp.irmaa_single) == 3


def test_single_filer_needs_single_tiers(single_filer):
    single_filer["assumptions"].pop("irmaa_tiers_single")
    assert "assumptions.irmaa_tiers_single" in I.from_facts(single_filer)


def test_married_needs_spouse_fields(older_couple):
    older_couple["retirement_tax_plan"].pop("spouse_retirement_age")
    older_couple["retirement_tax_plan"].pop("spouse_claim_age")
    older_couple["social_security"].pop("spouse_own_projected_monthly")
    got = I.from_facts(older_couple)
    for path in ("retirement_tax_plan.spouse_retirement_age",
                 "retirement_tax_plan.spouse_claim_age",
                 "social_security.spouse_own_projected_monthly"):
        assert path in got


def test_claim_age_between_statement_keys_scales_fra_figure(older_couple):
    older_couple["retirement"]["ss_claim_age"] = 65
    p = I.from_facts(older_couple).people[0]
    fra = older_couple["social_security"]["full_retirement_age"]
    monthly = older_couple["social_security"]["retirement_monthly"][fra]
    assert p.ss_annual == pytest.approx(
        12 * monthly * R.benefit_multiplier(65, fra))


def test_born_before_1951_stops(older_couple):
    older_couple["household"]["members"][0]["birth_year"] = 1949
    assert any("birth_year" in m for m in I.from_facts(older_couple))


def test_spouse_fra_unknown_names_birth_year(older_couple):
    older_couple["household"]["members"][1]["birth_year"] = 1958
    assert "household.members[1].birth_year" in I.from_facts(older_couple)


def test_always_required_fields_are_listed_not_raised(older_couple):
    for path in (("household", "annual_spending"),
                 ("assumptions", "state_tax_rate"),
                 ("retirement", "planned_retirement_age"),
                 ("retirement_tax_plan", "heirs_tax_rate")):
        older_couple[path[0]].pop(path[1])
    got = I.from_facts(older_couple)
    assert "household.annual_spending" in got
    assert "assumptions.state_tax_rate" in got
    assert "retirement.planned_retirement_age" in got
    assert "retirement_tax_plan.heirs_tax_rate" in got


def test_empty_facts_do_not_crash():
    got = I.from_facts({})
    assert isinstance(got, list) and "meta.as_of" in got


def test_problems_are_not_repeated(older_couple):
    older_couple["household"]["members"][0].pop("birth_year")
    got = I.from_facts(older_couple)
    assert len(got) == len(set(got))


def test_row_without_account_type_is_named(older_couple):
    older_couple["household"]["balance_sheet"][4].pop("account_type")
    assert "household.balance_sheet[4].account_type" in I.from_facts(
        older_couple)


def test_typo_in_account_type_is_named(older_couple):
    older_couple["household"]["balance_sheet"][0]["account_type"] = "traditional"
    assert "household.balance_sheet[0].account_type" in I.from_facts(
        older_couple)


def test_illiquid_row_without_account_type_is_not_an_account(older_couple):
    older_couple["household"]["balance_sheet"].append(
        {"id": "home", "value": 500000, "tier": "illiquid"})
    assert isinstance(I.from_facts(older_couple), I.Inputs)


def test_hsa_and_education_rows_are_ignored(older_couple):
    older_couple["household"]["balance_sheet"].append(
        {"id": "529", "value": 30000, "account_type": "education"})
    inp = I.from_facts(older_couple)
    assert isinstance(inp, I.Inputs) and inp.taxable == 250000


@pytest.mark.parametrize("extra", [
    {"tier": "age_restricted"},
    {"tier": "illiquid", "retirement_eligible": True},
    {"liquidity_class": "illiquid"},
])
def test_typeless_row_that_could_be_an_account_is_named(older_couple, extra):
    older_couple["household"]["balance_sheet"].append(
        {"id": "x", "value": 1000, **extra})
    assert "household.balance_sheet[7].account_type" in I.from_facts(
        older_couple)


def test_first_death_before_first_year_is_named(older_couple):
    fd = older_couple["retirement_tax_plan"]["first_death"]
    member = next(m for m in older_couple["household"]["members"]
                  if m["id"] == fd["member"])
    year = int(str(older_couple["meta"]["as_of"])[:4])
    fd["age"] = year - member["birth_year"] - 1
    assert "retirement_tax_plan.first_death" in I.from_facts(older_couple)


# ── the spouse's benefit: own record or the spousal top-up ───────────────


def test_spouse_with_small_own_benefit_gets_the_spousal_amount(older_couple):
    # Worker PIA is 3000 (the figure at full retirement age, 67). The spouse
    # claims at 67, so the spousal amount is half of it, not reduced.
    older_couple["social_security"]["spouse_own_projected_monthly"] = 400
    inp = I.from_facts(older_couple)
    assert inp.people[1].ss_annual == pytest.approx(12 * 1500)
    assert inp.spouse_benefit_basis == "spousal"


def test_spouse_with_large_own_benefit_keeps_their_own(older_couple):
    older_couple["social_security"]["spouse_own_projected_monthly"] = 2500
    inp = I.from_facts(older_couple)
    assert inp.people[1].ss_annual == pytest.approx(12 * 2500)
    assert inp.spouse_benefit_basis == "own"


def test_early_spousal_claim_is_reduced(older_couple):
    # Claiming at 64 is 36 months before 67: 75% of the full spousal amount.
    older_couple["social_security"]["spouse_own_projected_monthly"] = 400
    older_couple["retirement_tax_plan"]["spouse_claim_age"] = 64
    inp = I.from_facts(older_couple)
    assert inp.people[1].ss_annual == pytest.approx(12 * 1500 * 0.75)


def test_unknown_worker_pia_falls_back_to_own(older_couple):
    older_couple["social_security"]["spouse_own_projected_monthly"] = 400
    older_couple["social_security"].pop("full_retirement_age")
    inp = I.from_facts(older_couple)
    assert inp.people[1].ss_annual == pytest.approx(12 * 400)
    assert inp.spouse_benefit_basis == "own_unchecked"
