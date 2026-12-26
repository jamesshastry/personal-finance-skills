# AGENTS.md

Guide for AI agents working in this repository.

## What this repo is

personal-finance-skills is a set of skills for household money decisions. Each skill reads a
private facts file, runs tested math, and prints a Markdown report. Read `README.md` first.

## Read before you change anything

- `CONTRIBUTING.md`: how to add or change a skill, the four files each skill needs, and the
  rules learned from past bugs.
- `SCHEMA.md`: every field in the facts file.
- `REVIEW.md`: known problems. `ROADMAP.md`: plans and what is out of scope.

## Rules

- **Never commit private data.** Real files in `inputs/`, `outputs/`, `history/`, `prompts/`,
  and `documents/` stay local. Only the example file, README files, and folder markers are
  committed.
  Do not use `git add -f` to get around this.
- **Never put real numbers in code, tests, or docs.** Use the made-up example household in
  `inputs/facts.example.yml`.
- **Never guess a missing fact.** If a field is empty, stop and name it. Empty is not zero.
- **Keep math in `lib/pf/`.** Do not repeat the math in `SKILL.md` or other docs.
- **Do not edit reference tables from memory.** Use the `reference-data-refresh` skill and cite
  a source.

## Commands

- Run a skill: `uv run skills/<name>/run.py --facts inputs/facts.yml`
- Run all tests: `uv run --with pytest --with pyyaml pytest -q`
- Check your setup: `uv run scripts/doctor.py`
- Check for leaked private data: `uv run scripts/privacy_audit.py`

## Writing Style

- Use plain, simple English in all text. This includes chat messages, code comments, docs, task descriptions, and every other kind of written text.
- Aim for a fifth-grade reading level.
- Use common words. Do not make up terms. Do not use analogies. Do not use a fancy word when a simple word will work.
- Use simple grammar and short sentences.
- Write for a reader who may not speak English as their first language and may have ADHD. Avoid long or dense sentences.
