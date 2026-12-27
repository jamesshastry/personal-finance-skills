#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Retirement tax plan: four Roth conversion plans, year by year, ranked by
the money left to heirs after tax."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from pf import cli, federal_return as FR, skill_metrics as SM  # noqa: E402
from pf import retirement_plan as RP  # noqa: E402
from pf import retirement_plan_compare as RC  # noqa: E402
from pf import retirement_plan_inputs as RI  # noqa: E402

REQUIRED = [
    "meta.as_of",
    "household.members",
    "household.balance_sheet",
    "household.annual_spending",
    "assumptions.state_tax_rate",
    "assumptions.irmaa_tiers",
    "retirement.planned_retirement_age",
    "retirement.ss_claim_age",
    "retirement.annual_savings",
    "social_security.retirement_monthly",
    "retirement_tax_plan.wages_by_member",
    "retirement_tax_plan.savings_split",
    "retirement_tax_plan.real_growth_rate",
    "retirement_tax_plan.inflation_rate",
    "retirement_tax_plan.heirs_tax_rate",
]
m = cli.money

PLAN_TEXT = {
    "none": "no conversions",
    "fill_12": "convert up to the top of the 12% bracket each year",
    "fill_22": "convert up to the top of the 22% bracket each year",
    "fill_24": "convert up to the top of the 24% bracket each year",
}
#: How each plan is named in sentences. Table cells use the short ids, with
#: the legend in the summary.
PLAN_NAME = {
    "none": "the no-conversion plan",
    "fill_12": "the fill-to-12% plan",
    "fill_22": "the fill-to-22% plan",
    "fill_24": "the fill-to-24% plan",
}
FILING_TEXT = {"mfj": "joint", "single": "single", "qss": "surviving spouse"}
FLAG_TEXT = {RP.FLAG_IRMAA: "IRMAA tier", RP.FLAG_ACA: "ACA limit"}


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def pct(rate: float) -> str:
    return f"{round(rate * 100, 1):g}%"


def alt_heirs_rate(inp: RI.Inputs) -> float:
    return max(0.0, inp.heirs_rate - RC.ALT_HEIRS_RATE_GAP)


def _summary(w: cli.Writer, inp: RI.Inputs, comp: RC.Comparison) -> None:
    w("## Summary")
    w()
    last = comp.results[0].projection.rows[-1].income.year
    if comp.identical:
        w("**All four plans are the same.** There is no traditional money and "
          "no tax-deferred saving, so there is nothing to convert. The "
          "ranking is skipped.")
        w()
    else:
        by_plan = {r.projection.plan: r for r in comp.results}
        winner = comp.ranked[0]
        if winner == RC.BASE_PLAN:
            w("**No conversion plan beats doing nothing.** The no-conversion "
              "plan leaves the most to heirs after tax.")
        else:
            more = (by_plan[winner].after_tax_to_heirs
                    - by_plan[RC.BASE_PLAN].after_tax_to_heirs)
            w(f"**{_cap(PLAN_NAME[winner])} leaves the most to heirs after "
              f"tax: {m(more)} more than the no-conversion plan.**")
        w()
        w("Money left to heirs after tax is taxable + Roth + traditional × "
          f"(1 − {pct(inp.heirs_rate)}), at the end of {last}. Spending is "
          f"the same in every plan: {m(inp.spending)} a year.")
        w()
        rows = []
        for i, plan in enumerate(comp.ranked, 1):
            r = by_plan[plan]
            name = f"**{plan}**" if i == 1 else plan
            rows.append([i, name, m(r.after_tax_to_heirs), m(r.lifetime_tax),
                         m(r.lifetime_irmaa), m(r.lifetime_aca_lost),
                         m(r.heirs_tax)])
        w.table(["Rank", "Plan", "Left to heirs after tax", "Lifetime tax",
                 "Lifetime IRMAA", "ACA subsidy lost", "Heirs' tax"], rows)
        w()
        w("Lifetime tax is federal tax, state tax, and any early withdrawal "
          "penalty. Heirs' tax is the traditional money left at the end times "
          f"{pct(inp.heirs_rate)}.")
        w()
    w("The plans, by the short names used in the tables:")
    w()
    for plan in RP.PLANS:
        w(f"- **{plan}**: {PLAN_TEXT[plan]}.")
    w()
    notes = []
    for r in comp.results:
        ran_out = next((row.income.year for row in r.projection.rows
                        if RP.FLAG_MONEY in row.flags), None)
        if ran_out is not None:
            notes.append(f"In {PLAN_NAME[r.projection.plan]}, money runs out "
                         f"in {ran_out}.")
    unknown = comp.results[0].irmaa_unknown_years
    if unknown:
        notes.append("IRMAA is not known for "
                     f"{', '.join(str(y) for y in unknown)}. It is left out "
                     "of the totals above, not counted as zero.")
    for n in notes:
        w(f"- {n}")
    if notes:
        w()


def _winner_holds(w: cli.Writer, inp: RI.Inputs, comp: RC.Comparison) -> None:
    w("## Does the winner hold?")
    w()
    if comp.identical:
        w("Not checked. All four plans are the same, so there is no winner.")
        w()
        return
    alt = alt_heirs_rate(inp)
    cases = RC.sensitivity(inp, alt)
    winner = comp.ranked[0]
    gap = round(RC.ALT_HEIRS_RATE_GAP * 100)
    lowered = inp.heirs_rate - RC.ALT_HEIRS_RATE_GAP > -1e-9
    why = (f"which is {gap:g} points lower" if lowered
           else f"because the given rate is less than {gap:g} points")
    w(f"The four plans are run again at each growth rate below and at two "
      f"heirs' tax rates: the given {pct(inp.heirs_rate)}, and {pct(alt)}, "
      f"{why}. The base case uses {pct(inp.real_growth)} growth.")
    w()
    w.table(["Growth after inflation", "Heirs' tax rate", "Winner"],
            [[pct(g), pct(h), f"**{p}**" if p != winner else p]
             for g, h, p in cases])
    w()
    changed = [c for c in cases if c[2] != winner]
    if not changed:
        w(f"**The winner does not change.** {_cap(PLAN_NAME[winner])} leaves "
          f"the most in all {len(cases)} cases.")
    else:
        w(f"**The winner changes in {len(changed)} of {len(cases)} cases.** "
          f"{_cap(PLAN_NAME[winner])} wins the base case, but another plan "
          "(in bold) leaves "
          "more in the cases above. Treat the ranking as close.")
    w()
    w("Growth stays the same in every year of each run. The check does not "
      "use random returns, so it does not show what a bad market would do.")
    w()


def _ages(row: RP.YearRow) -> str:
    return ", ".join(f"{pid} {age}" for pid, age in row.income.ages.items())


def _key_years(w: cli.Writer, inp: RI.Inputs, comp: RC.Comparison) -> None:
    w("## Key years")
    w()
    w("Each table shows only the key years: the first year, each person's "
      "retirement year, the years each person turns 63 and 65, the first RMD "
      "year of each person who has traditional money, the first death, the first single-filing year, and "
      "the last year. A year that is key for more than one reason is shown "
      "once. Run with `--structured-output` to save every year of every plan.")
    w()
    w("Income is wages after pre-tax savings, plus Social Security, plus "
      "RMDs. Balances are at the end of the year. \"unknown\" means the IRMAA "
      "for that year cannot be worked out. \"—\" means there is no ACA "
      "subsidy figure that year.")
    w()
    w("When the no-conversion plan's income is under the poverty line, the "
      "skill has no subsidy figure for it, so the subsidy lost shows $0. "
      "Medicaid is not counted.")
    w()
    results = comp.results[:1] if comp.identical else comp.results
    for r in results:
        years = set(RC.key_years(inp, r))
        w(f"### {r.projection.plan}")
        w()
        rows = []
        for row, lost in zip(r.projection.rows, r.aca_lost):
            if row.income.year not in years:
                continue
            inc, tax = row.income, row.tax
            rows.append([
                inc.year, _ages(row), FILING_TEXT[inc.filing],
                m(inc.wages + inc.social_security + inc.rmd),
                m(tax.conversion), m(tax.federal_tax), m(tax.state_tax),
                "unknown" if row.irmaa is None else m(row.irmaa),
                "—" if lost is None else m(lost),
                m(inc.rmd),
                m(sum(row.traditional_end.values())),
                m(sum(row.roth_end.values())),
                m(row.taxable_end),
            ])
        w.table(["Year", "Ages", "Filing", "Income", "Conversion",
                 "Federal tax", "State tax", "IRMAA", "ACA subsidy lost",
                 "RMD", "Traditional", "Roth", "Taxable"], rows)
        w()


def _flagged(w: cli.Writer, comp: RC.Comparison) -> None:
    w("## Flagged years")
    w()
    w("These are the years a plan crosses an IRMAA tier or the ACA subsidy "
      "limit. Going one dollar over an IRMAA tier costs the whole surcharge "
      "for that tier.")
    w()
    any_flag = False
    for r in comp.results:
        marks = []
        for row in r.projection.rows:
            names = [FLAG_TEXT[f] for f in row.flags if f in FLAG_TEXT]
            if names:
                marks.append(f"{row.income.year} ({', '.join(names)})")
        if marks:
            any_flag = True
            w(f"- **{r.projection.plan}**: {'; '.join(marks)}")
        else:
            w(f"- **{r.projection.plan}**: none")
    w()
    if not any_flag:
        w("No plan crosses an IRMAA tier or the ACA limit.")
        w()


def _spouse_text(inp: RI.Inputs) -> list[str]:
    if not inp.married or len(inp.people) < 2:
        return []
    worker, spouse = inp.people[0], inp.people[1]
    paid = (f"{spouse.id}'s Social Security is {m(spouse.ss_annual)} a year "
            f"from age {spouse.claim_age}.")
    if inp.spouse_benefit_basis == "spousal":
        return [paid + f" This is the spousal amount: half of {worker.id}'s "
                "full benefit, cut if claimed before full retirement age. It "
                f"is larger than "
                f"{spouse.id}'s own benefit."]
    if inp.spouse_benefit_basis == "own_unchecked":
        return [paid + f" This is {spouse.id}'s own benefit. The spousal "
                f"top-up could not be checked, because {worker.id}'s full "
                "benefit at full retirement age is not in the facts file."]
    return [paid + f" This is {spouse.id}'s own benefit. It is at least as "
            "large as the spousal amount."]


def _death_text(inp: RI.Inputs) -> list[str]:
    if not inp.married:
        return ["This is a single filer, so there is no first death to model."]
    if inp.first_death is None:
        return ["No first death is modelled. The plan assumes both of you live "
                "to the end."]
    pid, age = inp.first_death
    who = {p.id: p for p in inp.people}
    year = who[pid].birth_year + age
    survivor = next(p.id for p in inp.people if p.id != pid)
    if inp.dependent_birth_years:
        after = (f"A dependent is listed, so {survivor} then files as a "
                 f"qualifying surviving spouse for {RP.QSS_YEARS} years. That "
                 "status keeps the joint tax brackets. The "
                 "skill does not check the child's age. From "
                 f"{year + 1 + RP.QSS_YEARS}, {survivor} files as single.")
    else:
        after = f"From {year + 1}, {survivor} files as single."
    return [
        f"{pid} dies at age {age}, in {year}. {survivor} files jointly that "
        f"year. {after}",
        "The survivor keeps the larger of the two Social Security benefits. "
        "This ignores the cut for a survivor who is under full retirement age. "
        "All accounts pass to the survivor.",
    ]


def _basis(w: cli.Writer, inp: RI.Inputs, comp: RC.Comparison) -> None:
    w("## Basis and limits")
    w()
    latest = max(FR.FEDERAL_TABLES)
    w("**Weakest inputs:** the heirs' tax rate "
      f"({pct(inp.heirs_rate)}) and the growth rate ({pct(inp.real_growth)}). "
      "Both are guesses about the far future, and both can change the winner. "
      "The section above checks how much.")
    w()
    w(f"- All money is in today's dollars. The first row is the full year "
      f"{inp.as_of_year}.")
    w("- Tax brackets and the standard deduction are held at the latest tax "
      "table year, in today's dollars. IRMAA tiers and the ACA poverty line "
      "come from the facts file (`assumptions.irmaa_tiers`, "
      "`assumptions.irmaa_tiers_single`, and `assumptions.fpl_base`) and "
      "are held at those values.")
    if any(r.projection.projected_tables for r in comp.results):
        w(f"- Years after {latest} use tax figures projected from the latest "
          f"tax table ({latest}).")
    w("- The Social Security tax base amounts are fixed in law and not "
      "indexed. They shrink each year in today's dollars by the inflation "
      f"rate ({pct(inp.inflation)}).")
    w(f"- Every account grows at a fixed growth rate of {pct(inp.real_growth)} "
      "a year after inflation. There are no random returns.")
    w(f"- State tax is a flat {pct(inp.state_rate)} of federal taxable income.")
    w("- Savings come out of wages. The pre-tax share lowers taxable wages. "
      "Each share stops when its owner retires.")
    w("- Spending and tax are paid from taxable money first, then "
      "traditional, then Roth. Taxable money is the taxable and cash rows. "
      "HSA and education accounts are not used.")
    w("- Known IRMAA and any ACA subsidy lost against the no-conversion plan "
      "are paid "
      "out of the household's money each year.")
    unknown = comp.results[0].irmaa_unknown_years
    if unknown:
        w("- IRMAA is not known for "
          f"{', '.join(str(y) for y in unknown)}. Those years are left out of "
          "the totals, not counted as zero. Add "
          "`retirement_tax_plan.prior_irmaa_magi` to fill them in.")
    for line in _spouse_text(inp):
        w(f"- {line}")
    for line in _death_text(inp):
        w(f"- {line}")
    w()
    w("**Left out:** capital gains on taxable withdrawals; tax each year on "
      "dividends and interest; the 3.8% tax on investment income; Roth "
      "five-year rules; state rules that exempt Social Security or "
      "retirement income; ACA premiums that rise with age; Medicaid; gifts "
      "to charity made straight from an IRA; and the timing of heirs' "
      "10-year payout. The spousal top-up starts at the spouse's claim age, "
      "even if the worker has not filed yet. The earnings test (benefits held "
      "back while a person under full retirement age still works) is "
      "ignored. Married filing separately is not supported.")
    w()
    w("The skill does not search for the best amount to convert each year. "
      "The best path may sit between two plans.")


def build(data: dict, w: cli.Writer) -> None:
    inp = RI.from_facts(data)
    if isinstance(inp, list):
        raise cli.MissingFacts(inp)
    comp = RC.compare(inp)
    _summary(w, inp, comp)
    _winner_holds(w, inp, comp)
    _key_years(w, inp, comp)
    _flagged(w, comp)
    _basis(w, inp, comp)
    w.add_metrics(SM.emit("retirement-tax-plan", data))
    cli.disclaimer(w, "lib/pf/retirement_plan.py",
                   "The comparison is in `lib/pf/retirement_plan_compare.py`.")


if __name__ == "__main__":
    raise SystemExit(cli.run(
        title="Retirement tax plan", required=REQUIRED, build=build,
        missing_hint="See SCHEMA.md `retirement_tax_plan`. Fill these in "
                     "rather than letting the skill guess. Empty is not zero.",
        skill_id="retirement-tax-plan"))
