"""The retirement-tax-plan report: its sections, its basis, and how it stops.

The engine tests live in test_retirement_plan.py and
test_retirement_plan_compare.py. These tests run the skill itself on the
made-up older couple in tests/fixtures/retirement-older-couple.yml, because
that couple reaches IRMAA, RMDs, and the first death. The example household
is too young to reach any of them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "skills" / "retirement-tax-plan" / "run.py"
OLDER = ROOT / "tests" / "fixtures" / "retirement-older-couple.yml"
EXAMPLE = ROOT / "inputs" / "facts.example.yml"
PLANS = ("none", "fill_12", "fill_22", "fill_24")
# The older couple's key years: first year, p2 turns 65, p1's first RMD,
# p2's first RMD, p1's death, the first single year, and the last year.
OLDER_KEY_YEARS = [2026, 2027, 2031, 2037, 2040, 2041, 2057]


def run(facts: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(RUNNER), "--facts", str(facts), *extra],
        cwd=ROOT, capture_output=True, text=True, timeout=120)


def write(tmp_path: Path, data: dict, name: str = "facts.yml") -> Path:
    p = tmp_path / name
    p.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return p


def older() -> dict:
    return yaml.safe_load(OLDER.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def older_couple_report() -> str:
    p = run(OLDER)
    assert p.returncode == 0, p.stderr
    return p.stdout


def section(report: str, title: str) -> str:
    lines = report.splitlines()
    start = lines.index(f"## {title}")
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start + 1:end])


# ── shape ─────────────────────────────────────────────────────────────────


def test_report_sections_in_order(older_couple_report):
    heads = [l for l in older_couple_report.splitlines() if l.startswith("## ")]
    assert heads == ["## Summary", "## Does the winner hold?", "## Key years",
                     "## Flagged years", "## Basis and limits"]


def test_basis_statements_present(older_couple_report):
    for phrase in ("today's dollars", "latest tax table year", "shrink each year",
                   "fixed growth", "Left out"):
        assert phrase in older_couple_report


def test_projected_table_note_appears_once(older_couple_report):
    assert older_couple_report.count("projected from the latest tax table") == 1


# ── summary ───────────────────────────────────────────────────────────────


def test_summary_ranks_exactly_the_four_plans(older_couple_report):
    summary = section(older_couple_report, "Summary")
    rows = [l for l in summary.splitlines()
            if l.startswith("| ") and l[2].isdigit()]
    plans = [r.split("|")[2].strip().strip("*") for r in rows]
    assert sorted(plans) == sorted(PLANS)
    assert len(plans) == 4


def test_summary_names_the_winner_and_the_gap_to_none(older_couple_report):
    summary = section(older_couple_report, "Summary")
    assert "leaves the most to heirs after tax" in summary
    assert "more than the no-conversion plan" in summary


# ── does the winner hold ──────────────────────────────────────────────────


def test_winner_check_shows_six_cases_and_says_it_holds(older_couple_report):
    hold = section(older_couple_report, "Does the winner hold?")
    rows = [l for l in hold.splitlines() if l.startswith("| ") and "%" in l]
    assert len(rows) == 6
    assert "The winner does not change" in hold


def test_alternate_heirs_rate_is_stated(older_couple_report):
    hold = section(older_couple_report, "Does the winner hold?")
    # The given rate is 24%; the second rate is 10 points lower.
    assert "14%" in hold
    assert "10 points lower" in hold


# ── key years ─────────────────────────────────────────────────────────────


def test_key_years_are_printed_once_each_for_every_plan(older_couple_report):
    keys = section(older_couple_report, "Key years")
    tables: dict[str, list[int]] = {}
    plan = None
    for line in keys.splitlines():
        if line.startswith("### "):
            plan = line[4:].strip()
            tables[plan] = []
        elif plan and line.startswith("| 20"):
            tables[plan].append(int(line.split("|")[1]))
    assert list(tables) == list(PLANS)
    for plan, years in tables.items():
        assert years == OLDER_KEY_YEARS, plan


def test_first_death_is_described(older_couple_report):
    basis = section(older_couple_report, "Basis and limits")
    assert "p1 dies at age 82, in 2040" in basis
    assert "larger of the two Social Security benefits" in basis


# ── flagged years ─────────────────────────────────────────────────────────


def test_flagged_years_name_each_plan(older_couple_report):
    flagged = section(older_couple_report, "Flagged years")
    assert "2042" in flagged          # the none plan crosses an IRMAA tier
    for plan in PLANS:
        assert f"**{plan}**" in flagged


# ── stopping ──────────────────────────────────────────────────────────────


def test_missing_conditional_field_stops_cleanly(tmp_path):
    data = older()
    del data["household"]["balance_sheet"][0]["owner"]
    p = run(write(tmp_path, data))
    assert p.returncode == 1
    assert "Traceback" not in p.stderr
    assert p.stdout.count("`household.balance_sheet[0].owner`") == 1
    assert "## Summary" not in p.stdout


def test_missing_always_required_field_stops_cleanly(tmp_path):
    data = older()
    del data["retirement_tax_plan"]["heirs_tax_rate"]
    p = run(write(tmp_path, data))
    assert p.returncode == 1
    assert "Traceback" not in p.stderr
    assert p.stdout.count("`retirement_tax_plan.heirs_tax_rate`") == 1
    assert "## Summary" not in p.stdout


# ── other branches ────────────────────────────────────────────────────────


def test_identical_plans_skip_the_ranking(tmp_path):
    data = older()
    rows = data["household"]["balance_sheet"]
    data["household"]["balance_sheet"] = [
        r for r in rows if r.get("account_type") != "tax_deferred"]
    data["retirement"]["annual_savings"] = 0
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    summary = section(p.stdout, "Summary")
    assert "All four plans are the same" in summary
    assert "| Rank |" not in summary


def test_not_modelled_first_death_is_said(tmp_path):
    data = older()
    data["retirement_tax_plan"]["first_death"] = "not_modelled"
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    assert "assumes both of you live to the end" in p.stdout


# ── structured output ─────────────────────────────────────────────────────


def test_structured_output_has_every_row(tmp_path):
    target = tmp_path / "plan.json"
    p = run(OLDER, "--structured-output", str(target))
    assert p.returncode == 0, p.stderr
    result = json.loads(target.read_text(encoding="utf-8"))
    metrics = result["metrics"]
    assert {m["clock"] for m in metrics} == {"projection"}
    assert {m["basis"] for m in metrics} == {"real"}
    assert {m["scenario"] for m in metrics} == set(PLANS)
    years = list(range(2026, 2058))
    for plan in PLANS:
        for column in ("income", "rmd", "conversion", "federal_tax",
                       "state_tax", "penalty", "irmaa", "aca_lost",
                       "shortfall", "traditional_end", "roth_end",
                       "taxable_end"):
            got = sorted(int(m["effective_date"][:4]) for m in metrics
                         if m["scenario"] == plan
                         and m["metric_id"] == f"retirement_tax_plan.{column}")
            assert got == years, (plan, column)
    # An unknown value carries a reason. It is never 0.
    for m in metrics:
        assert (m["value"] is None) == bool(m.get("unknown_reason")), m


# ── the spousal top-up on the example household ──────────────────────────


def test_example_spouse_gets_the_spousal_amount():
    # a2's own benefit is $400/mo. Half of a1's $3,200 PIA is $1,600/mo,
    # claimed at full retirement age (67), so no cut: $19,200 a year.
    p = run(EXAMPLE)
    assert p.returncode == 0, p.stderr
    basis = section(p.stdout, "Basis and limits")
    assert "a2's own Social Security is $4,800 a year from age 67" in basis
    assert "A spousal top-up of $14,400 a year is added from 2054" in basis
    assert "the spousal amount" in basis


def test_unknown_worker_pia_says_the_top_up_was_not_checked(tmp_path):
    data = older()
    data["social_security"]["spouse_own_projected_monthly"] = 400
    data["social_security"].pop("full_retirement_age")
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    assert "spousal top-up could not be checked" in p.stdout


# ── the older couple's report, pinned (REQ-001) ──────────────────────────

OLDER_GOLDEN = ROOT / "tests" / "golden" / "retirement-tax-plan-older-couple.md"


def test_older_couple_report_matches_its_golden(older_couple_report):
    from skill_harness import normalise
    actual = normalise(older_couple_report)
    if os.environ.get("PF_UPDATE_GOLDEN") == "1":
        OLDER_GOLDEN.write_text(actual, encoding="utf-8")
        pytest.skip(f"golden updated: {OLDER_GOLDEN.name}")
    assert OLDER_GOLDEN.is_file(), (
        "no golden for the older couple. Generate with:\n"
        "  PF_UPDATE_GOLDEN=1 pytest tests/test_retirement_plan_report.py")
    assert actual == OLDER_GOLDEN.read_text(encoding="utf-8"), (
        "older-couple report changed. If intended, regenerate with "
        "PF_UPDATE_GOLDEN=1 and read the diff before committing.")


# ── the example fields this skill filled keep their null branch ──────────


def _example_with(tmp_path: Path, **paths) -> Path:
    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    for dotted, value in paths.items():
        section_name, key = dotted.split("__")
        data[section_name][key] = value
    return write(tmp_path, data, "example.yml")


def test_roth_conversion_window_still_runs_with_no_claim_age(tmp_path):
    facts = _example_with(tmp_path, retirement__ss_claim_age=None)
    p = subprocess.run(
        [sys.executable, str(ROOT / "skills/roth-conversion-window/run.py"),
         "--facts", str(facts)],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr
    # With no claim age, the window closes at the latest claim age (70).
    assert "ages 60 to 70" in p.stdout


def test_social_security_timing_still_names_the_threshold_with_no_spouse_figure(
        tmp_path):
    facts = _example_with(
        tmp_path, social_security__spouse_own_projected_monthly=None)
    p = subprocess.run(
        [sys.executable, str(ROOT / "skills/social-security-timing/run.py"),
         "--facts", str(facts)],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr
    assert "spouse_own_projected_monthly` to test it" in p.stdout


# ── final review fixes ───────────────────────────────────────────────────


@pytest.fixture(scope="module")
def broke_report(tmp_path_factory) -> str:
    data = older()
    data["household"]["annual_spending"] = 200000
    p = run(write(tmp_path_factory.mktemp("broke"), data))
    assert p.returncode == 0, p.stderr
    return p.stdout


def test_unpaid_spending_is_shown_when_money_runs_out(broke_report):
    summary = section(broke_report, "Summary")
    assert "Unpaid spending" in summary
    assert "Money runs out" in summary
    assert "Spending is the same in every plan" not in summary
    assert "could not be fully paid" in summary
    assert "No conversion plan beats doing nothing" not in summary


def test_summary_without_shortfall_has_no_unpaid_column(older_couple_report):
    summary = section(older_couple_report, "Summary")
    assert "Unpaid spending" not in summary
    assert "Spending is the same in every plan" in summary


def test_review_acts_when_the_best_plan_leaves_spending_unpaid():
    from pf import review
    data = older()
    data["household"]["annual_spending"] = 200000
    out = review._retirement_tax_plan(data)
    assert out.status != "ok"
    assert "unpaid" in out.headline.lower()


def test_first_death_naming_a_dependent_stops_cleanly(tmp_path):
    data = older()
    data["household"]["members"].append(
        {"id": "k1", "role": "dependent", "birth_year": 2010})
    data["retirement_tax_plan"]["first_death"] = {"member": "k1", "age": 80}
    p = run(write(tmp_path, data))
    assert p.returncode == 1
    assert "Traceback" not in p.stderr
    assert "`retirement_tax_plan.first_death`" in p.stdout


def test_qss_text_states_the_under_19_rule(tmp_path):
    data = older()
    data["household"]["members"].append(
        {"id": "k1", "role": "dependent", "birth_year": 2030})
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    basis = section(p.stdout, "Basis and limits")
    assert "under 19" in basis
    assert "does not check the child's age" not in basis


def test_irmaa_unknown_note_is_printed_once(tmp_path):
    data = older()
    data["retirement_tax_plan"].pop("prior_irmaa_magi")
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    assert p.stdout.count("IRMAA is not known for") == 1
    assert "IRMAA is not known for" in section(p.stdout, "Summary")
    assert "prior_irmaa_magi" in section(p.stdout, "Basis and limits")


def test_single_filer_left_out_does_not_mention_the_spousal_top_up(tmp_path):
    data = older()
    data["household"]["members"] = [
        m for m in data["household"]["members"] if m["id"] == "p1"]
    data["household"]["balance_sheet"] = [
        r for r in data["household"]["balance_sheet"] if r.get("owner") != "p2"]
    plan = data["retirement_tax_plan"]
    for k in ("spouse_retirement_age", "spouse_claim_age", "first_death"):
        plan.pop(k)
    plan["wages_by_member"] = {"p1": 100000}
    plan["savings_split"] = [
        {"owner": "p1", "account_type": "tax_deferred", "share": 1.0}]
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    assert "spousal" not in section(p.stdout, "Basis and limits")


def test_medicaid_years_are_not_counted_in_an_expansion_state(tmp_path):
    # Both are aged 64 and retired in 2026, with no wages and no Social
    # Security yet. In the no-conversion plan, income is under the poverty
    # line in 2026, the one gap year.
    data = older()
    data["assumptions"]["medicaid_expansion_state"] = True
    data["household"]["members"][0]["birth_year"] = 1962
    data["retirement"]["planned_retirement_age"] = 60
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    summary = section(p.stdout, "Summary")
    assert "would be on Medicaid" in summary
    keys = section(p.stdout, "Key years")
    rows_2026 = [l for l in keys.splitlines() if l.startswith("| 2026")]
    assert len(rows_2026) == 4
    assert all("not counted" in l for l in rows_2026)


def test_spousal_top_up_start_year_is_said(tmp_path):
    data = older()
    data["social_security"]["spouse_own_projected_monthly"] = 400
    data["retirement_tax_plan"]["spouse_claim_age"] = 62
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    basis = section(p.stdout, "Basis and limits")
    assert "added from 2028" in basis
    assert "even if the worker has not filed yet" not in p.stdout


def test_winner_that_pays_all_spending_is_said_when_others_run_out(tmp_path):
    # At 112,500 a year the fill_12 plan pays everything; the others do not.
    data = older()
    data["household"]["annual_spending"] = 112500
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    summary = section(p.stdout, "Summary")
    assert ("The fill-to-12% plan pays all spending and leaves the most to "
            "heirs after tax." in summary)
    assert "Unpaid spending" in summary
    first = next(l for l in summary.splitlines() if l.startswith("| 1 |"))
    assert "| $0 | never |" in first


def test_broke_summary_says_no_plan_paid_everything(broke_report):
    summary = section(broke_report, "Summary")
    assert "could not be fully paid in any plan" in summary


def test_mixed_summary_says_only_some_plans_ran_short(tmp_path):
    data = older()
    data["household"]["annual_spending"] = 112500
    p = run(write(tmp_path, data))
    assert p.returncode == 0, p.stderr
    summary = section(p.stdout, "Summary")
    assert "Money runs out in some other plans" in summary
    assert "could not be fully paid in some plans" in summary
    assert "in any plan" not in summary
    assert "tax, IRMAA, and lost subsidy" in summary
