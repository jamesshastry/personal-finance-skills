# personal-finance-skills Product Brief

## Overview

personal-finance-skills is a set of skills for an AI coding agent. Each skill helps a household
answer one money question. Is my insurance enough? Should I convert to a Roth this year? Do I
need to report a foreign bank account? What will my tax return look like?

Each skill does three things:

1. It reads a data file that you own and keep private.
2. It runs tested math from a small Python library.
3. It prints a report in Markdown, which is plain text with simple formatting.

There is no server and no account. The code is public. Your numbers stay on your computer.

Today the project has 73 skills, 54 Python modules, and 3,975 passing tests. It has no outside
users. It has been tested with made-up households and with one real household's data.

## Problem

Most household money decisions do not need hard math. They need the right question and a
clear rule. For example:

- Can an umbrella policy start where your car insurance stops?
- Will a Roth conversion raise your income enough to cut your health insurance subsidy?
- Is a foreign mutual fund taxed under special U.S. rules?

The tools people use today fall short:

- **Spreadsheets.** The same number gets typed in two places. Later the copies do not match.
- **Paid apps.** They want you to upload your private data. Many people will not.
- **AI chat.** It answers every question with the same confidence, even when it should not. It
  may use the wrong state's rule or last year's limit.

The worst problem is a wrong number that spreads. A misread statement becomes a "fact." Three
reports later it becomes advice, and nothing marks it as unsure.

## Solution

The project keeps rules and values apart.

- **Skills hold the rules.** Each rule is a named number in the code, with a comment that says
  why it has that value.
- **Your facts file holds the values.** This file is `inputs/facts.yml`. Git ignores it, so it
  is never committed.

This split does two jobs. Anyone can read and check the skills without seeing anyone's data.
And every rule lives in one place where you can find it and question it.

Three habits follow:

- A skill lists the fields it needs. If one is missing, the skill stops and names it.
- All math lives in `lib/pf/` and has tests. Skill docs never repeat the math in words.
- Tax limits and state rules live in tables with a source and a year. If a case is not in a
  table, the answer is `UNKNOWN`, and the report says so.

## Target Users

**A household that is good with computers.** They can read Python and edit YAML, a simple text
format for data. They have their own policies, statements, and tax returns. They want to see how
an answer was worked out, not just the answer.

**The AI agent.** The agent picks which skill to run. Each skill has a short description with a
"Use when …" line so the agent can choose well. The usual loop is:

1. The household puts documents in private folders under `inputs/`.
2. The agent runs `document-intake`, reads the documents, and suggests values.
3. The person checks the values and adds them to the facts file.
4. The agent runs skills and explains the reports.

**A person adding a skill.** `CONTRIBUTING.md` explains how, and tests check most of it.

## Product Decisions

**Stop instead of guess.** A missing field stops the skill and names the field. A guessed number
inside advice is worse than a gap, because you can see a gap.

**Empty does not mean zero.** `null` means nobody has looked yet. Treating it as zero gives a sure
answer that is wrong, and it is usually wrong in the direction of doing nothing. For the same
reason, `scripts/init_facts.py` writes a file of empty fields, not a copy of the example. No
made-up number can hide in your file.

**Say what kind each number is.** Before or after tax? Today's dollars or future dollars? Mixing
these caused four separate bugs. Now the schema asks for it, and a test checks it.

**Work out each number in one place.** Shared rules are imported, not copied. A number worked out
in two places will one day give two answers.

**Use checked tables, and say `UNKNOWN` outside them.** A state is added only after its rule is
checked against its own law, with a source and a date. A wrong entry is worse than a missing
one, because you can see that an entry is missing.

**Rank missing fields by what they unlock.** The schema has hundreds of fields. A "percent done"
score would only discourage people. `document-intake` ranks each empty field by how many skills
it unlocks. `household.members` alone unlocks 42 of the 71 skills that read a facts file, so it
comes first.

**Keep one list of conflicts.** Two skills can each be right and still clash. Roth conversions
fill low tax brackets, but the extra income can cut a health insurance subsidy and raise Medicare
costs two years later. For someone who retires before 65, those are the same years. A shared list
in `lib/pf/conflicts.py` is easier to manage than seventy skills calling each other.

**Save history only when asked.** A normal run never saves a snapshot. Snapshots keep separate
dates for when a fact was true, seen, and worked out. They are never overwritten. Snapshots with
a different basis are never compared.

**A "what if" is not a fact.** The scenario engine plays planned events on a monthly cash-flow
base. It does not guess odds, fetch prices, sell assets, or change your facts file.

**The agent only suggests.** `document-intake` and `broker-import` propose values. A person
confirms every change. `broker-import` gives a ready-to-paste change but never writes it.

**Keep retirement math simple and open.** Retirement checks show a 3×3 grid: three withdrawal
rates by three return rates. One number from a hidden model would look more exact than any
forty-year guess can be.

**One test is meant to fail.** It fails when the calendar passes the last year in the tax limits
table. That is a reminder to update the table. Without it, an old limit would be quoted as if it
were current.

## Architecture

[![Architecture diagram. Your computer is the private area. Inside it, the AI agent suggests values, you confirm them into private files, and a skill run checks fields, runs tested math, and reads cited tables before printing a report. A broker snapshot and public property websites sit outside and can feed the agent. Only code is pushed to the public GitHub repo, where commit hooks block private files. The public repo and the weekly GitHub check cannot see private files.](assets/personal-finance-skills-architecture.svg)](assets/personal-finance-skills-architecture.svg)

*Open the diagram at full size: [personal-finance-skills-architecture.svg](assets/personal-finance-skills-architecture.svg)*

**Three areas.** The diagram shows three areas with clear borders.

- **Your computer** is the private area. It holds your documents, the facts file, saved history,
  and saved results. The skills run here and make no network calls.
- **Outside sources** can feed the agent, but never the skills directly. The agent may save a
  read-only broker snapshot. The `home-offer-strategy` research step may use the agent's web
  access to look up public home sales. It does not upload your facts file or documents.
- **The public GitHub repo** holds code, tests, and a made-up example household. A weekly GitHub
  job checks the public tax tables. Neither can see your private files.

**One skill run.** Every skill is four files:

```
lib/pf/<module>.py        tested math and named rules
skills/<name>/SKILL.md    description for the agent, and how to read the report
skills/<name>/run.py      short script that calls the shared runner
tests/test_<module>.py    tests for the math
```

You run a skill with `uv run`. Each script lists the packages it needs at the top of the file, so
there is no install step. The shared runner, `lib/pf/cli.py`, loads the facts file and checks the
schema version. If a required field is empty, it lists the field and exits with an error code.
Otherwise it runs the skill. The math modules return data and findings, never finished text.

No module reads the computer's clock. The date comes from `meta.as_of` in the facts file. So the
same facts file always gives the same report, and tests can compare each report with a saved
copy.

**Shared parts.** A few modules serve all skills:

- `provenance.py` knows every reference table, when it was last checked, and its source. It makes
  a checklist of all 453 values in 29 tables.
- `review.py` runs every skill's check and builds one ranked list.
- `conflicts.py` lists where skills give opposite advice.
- `scenario.py` and `timeseries.py` run the "what if" and history features.

**Tests.** Unit tests cover each branch, rule edge, and refusal. Contract tests run over every
skill. They check its description, its required fields, a clean stop on missing data, a match
with a saved report, and its place in `household-review`. The full suite runs on the developer's
computer. The weekly GitHub job runs only the reference-table tests.

**Privacy.** Privacy is built into the setup, so it does not depend on people being careful.
`.gitignore` keeps private files out of git. A commit hook runs gitleaks, a tool that finds
secrets. A second hook blocks private files in `inputs/`, `outputs/`, `history/`, and `prompts/`.
That matters because `git add -f` gets past `.gitignore`, and a typo in an ignore rule fails
silently. `scripts/privacy_audit.py` scans the files and the full git history.

## Design System

There is no app, no screen, and no charts. You use a command line, a text file, and a report. So
the report is the design system.

Every report starts with a title and shows the math in tables. It names its weakest input. It
marks estimates and unchecked numbers. It puts a date on any finding that will expire. It ends
with a note that names the module holding its rules, so a reader can check them. Tests check the
title, the closing note, the absence of leftover placeholders, and that the output is the same
every time.

A stop message gets the same care. It names each missing field once, exits with an error code,
and never shows a crash trace.

The agent reads the top of each `SKILL.md`: a name, a "Use when …" description, and the required
fields. `SCHEMA.md` is the version for people.

## Current Capabilities

73 skills run today. 71 read a facts file.

**Topics covered:** insurance (auto, home, renters, umbrella, life, disability, long-term care);
estate (beneficiaries, wills and trusts, probate, digital accounts, survivor needs, a plan for
family if something happens); tax-advantaged accounts (401(k) match, contribution room, HSA,
Roth conversion); cash and debt; investing (asset mix, rebalancing, wash sales, employer stock,
equity pay); retirement (readiness, withdrawal order, Social Security, Medicare); housing (rent
or buy, mortgage, affordability, offer price, California disclosures); education and student
aid; living abroad (residency tests, foreign income, pensions, funds, account reporting, health
care); business owners; rental real estate; life changes (marriage, divorce, job loss,
windfalls, charity); and planning (tax planning from history, "what if" scenarios, and snapshot
reviews).

**Tax return workpapers.** Four skills turn the facts file into workpapers. They are not filings.
`federal-tax-return` covers Form 1040, its main schedules, K-1s, AMT, the foreign tax credit, and
next year's estimated payments. `ca-tax-return` covers California Form 540 and payment dates.
`india-tax-return` covers residency, old or new tax system, and a hand-off to the U.S. return.
`llc-tax-return` covers LLCs taxed in different ways, K-1 basis, and California LLC fees. A
separate reviewer checked each one for mistakes. When the reviewer disagreed with a primary
source, the code followed the source and recorded the disagreement.

**Student aid.** `student-aid-index` works out the federal Student Aid Index from the 2026–27
tables. It answers the key question: does income alone already cover the cost of college? If
yes, moving assets will not create need.

**Broker check.** `broker-import` compares a saved, read-only broker snapshot with the balance
sheet. For each row it says accept, review, or refuse. It refuses when an account does not
match, the account type differs, the snapshot is older than the row, or only some of a row's
accounts are present.

**Whole-household view.** `household-review` runs every skill's check and makes one to-do list.
Items that will expire come first. Next come losses you cannot insure later, then yearly costs,
then the rest. `conflict-check` shows where skills disagree.

**Without a facts file.** `document-intake` lists what to fill in first. `reference-data-refresh`
reports old tables, makes the checklist, and finds fields in your private file that the public
schema does not have yet. It never prints your values.

## Roadmap

1. **Check the reference values by hand.** All 453 have sources and dates, but no person has
   checked them yet. So every number built on them is provisional. Code cannot fix this. The tax
   return skills doubled the list, so it matters more now.
2. **Test with real data in more areas.** The real household data has no foreign income,
   business, or rental property. Those skills have only been tested with made-up data.
3. **Get a second household to try it.** One other person running one skill would show what is
   confusing. Report length and hand-editing YAML have not been tested with anyone else.
4. **Decide whether to split `SCHEMA.md`.** It is getting too long to read in one sitting.
5. **Look again at the "not advice" note.** Seventy skills, including tax return workpapers, may
   need more than a footer. A workpaper that looks like a Form 1040 is the clearest case.

**Not planned, on purpose:** budgeting, expense tracking, rate shopping, picking investments,
crypto, anything that needs live market prices, and anything that needs tax-lot data. This
project answers "should I, and how much?" A portfolio tool answers "which lots, and when?"

## My Role

This is my own product. I am the only author. I designed it and wrote every skill, module, test,
and document. I made the main design calls: keep rules and values apart, stop instead of guess,
use checked tables, keep one conflict list, and keep retirement math simple.

The part I would point to is the review habit. `REVIEW.md` lists mistakes in my own shipped
work. One entry records a time I claimed something about the real data without checking, and it
names the cause: I reasoned from a picture of the household instead of from the facts file.
`ROADMAP.md` has a "Found in use" list of bugs that made-up data could not catch. It also has a
"Deliberately not planned" list. One limit did slip once, and I recorded that too.

## Portfolio Summary

personal-finance-skills is a set of 73 AI agent skills for household money decisions and tax
return workpapers. It has 54 Python modules and 3,975 passing tests, and its skills make no
network calls. Its main idea is simple: the skills hold the rules, and your private file holds
the numbers. That lets the code be public while your data stays on your computer. It is built to
refuse when it should. It stops and names a missing field instead of guessing. It says `UNKNOWN`
outside its checked tables. And it flags when two correct skills give opposite advice. It has no
outside users yet, and its own review says so first.

---
Created: 2026-09-15
Last updated: 2026-12-26
