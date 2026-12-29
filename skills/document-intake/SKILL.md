---
name: document-intake
description: Turns a pile of statements, policies and tax returns into a prioritised worklist for filling in a facts file, and flags files that still need organizing or archiving. Reports which schema fields are still unset, which of them block the most skills, and which document probably answers each. Use when starting from nothing, after adding documents to inputs, or when you want to know what the next hour of transcription would unlock. Does not parse documents or guess values.
---

# Document intake

## The idea

Sixty-five skills read a facts file. **Nothing writes one.** That gap is where
a new household actually stalls — not on understanding the schema, but on the
hour of transcription between a folder of PDFs and the first useful report.

This skill does not close the gap by parsing documents. It closes it by making
the transcription **ordered and finite**: here is what is still missing, here
is what each missing field costs you, here is the document that probably
answers it.

## Completeness is measured in skills, not fields

The schema has several hundred fields. Nobody fills all of them, and a
"percent complete" figure against the whole schema is discouraging, largely
meaningless, and never reaches 100.

So the measure is **how many skills can actually run**. That has three
properties the other measure lacks: it is honest, it is monotonic, and it
ranks the work for you. Ten fields that unlock four skills beat forty that
unlock none, and you find that out from the report rather than from an opinion
about what matters.

`household.members` is usually the first row, because it blocks around thirty
skills on its own. Four lines of YAML.

## What the report contains

| Section | What it answers |
|---|---|
| **Needs organizing** | Files outside the category folders, files that still carry a download name, and older statements that a newer file appears to replace |
| **Documents** | What is in categorized `inputs/<category>/` directories and the legacy `documents/` directory, and which schema area each path suggests |
| **What runs today** | How many skills are unblocked right now |
| **Next hour** | Skills blocked on one or two fields — shortest distance first |
| **Fields by blast radius** | One field, and everything it is holding up |
| **Not on any statement** | The fields no document announces, where intakes stall at ninety percent |

## Working with an agent

Put documents anywhere under `inputs/`. Run this. Hand an agent both the
report and the files. The legacy flat `documents/` directory is still scanned,
and so are loose files and stray folders under `inputs/`, because a folder
beside the categories used to be invisible to the scan.

When `--facts` points to `<project>/inputs/facts.yml`, the runner scans that
project's input directories rather than personal-finance-skills' own scaffold. Use
`--source-root` only when the facts file lives somewhere else.

The report says which fields are open and which document probably answers
each; the agent reads and **proposes** values; you confirm them into
`inputs/facts.yml`.

### Organize each document when you read it

The runner only looks at paths and names. It cannot rename a file well,
because it has not read the document. The agent does that work, at the moment
it opens a file and before it takes any figures out of it. That order matters.
A figure recorded first and filed later tends to keep the download name as its
source, and nobody can find it again.

For every document the agent reads, whether or not the report flagged it:

1. **Read the document itself** to learn the vendor, the account or plan, the
   type of document, and the period it covers. Never take those from the
   filename alone. Download names are often wrong about the month, and
   sometimes about the company too.
2. **Check the project's own rules first.** Look in the project's `AGENTS.md`
   and `inputs/README.md` for a naming rule, an archive rule, and a retention
   policy. Those rules win, because a private archive and a shared repository
   should not treat account numbers the same way. When a project has no rule,
   use `Vendor_Plan-Number_Type_YYYYMM.pdf`, with the last four digits only
   and no person's name. `AcmeBank_Checking-1234_MonthlyStatement_202610.pdf`
   is the shape.
3. **Take the month from the document**, never from the download day.
   Statements and exports use the month they end in. Tax forms and returns use
   December of the tax year. Contracts and deeds use the month they started or
   were signed. Screenshots use the month they show. Letters use the month
   they were issued. If the document does not show a month, use the year alone
   rather than guessing one.
4. **Move the file into the right category**, in a lowercase hyphenated
   subfolder if it needs one, such as `inputs/tax/2025/`. Use `git mv` for a
   tracked file so its history follows it. Then update anything that cites the
   old path, including comments in the facts file.
5. **Keep one copy.** Compare a new file with what is already on file, by hash
   and by extracted text, because a re-download often differs only in its
   timestamp. Remove an exact duplicate. Keep a detailed export beside a
   simple one when the columns differ, and name the difference.
6. **Archive what the new file replaces.** When the new file is the latest
   statement, screen, or export for an account, move the older file to
   `inputs/archive/<category>/` instead of deleting it. The category then
   holds only the latest source for that account, and the audit trail stays
   intact. Corrected tax forms need the project's retention policy, because
   an amended return may need the form that was originally filed from. Where
   the policy keeps only the latest correction, follow it and record what
   each correction changed. Where no policy exists, archive the earlier
   versions rather than deleting them, since a correction summary doesn't
   always carry the full original. A supporting document that the correction
   doesn't replace, such as an accrued-interest supplement, stays either way.
7. **Run this report again** and show the user what moved, what you removed,
   and what you archived.

Archive only a clear replacement, which means the same account and the same
kind of document. Contracts, deeds, receipts, letters, claim statements, and
tax forms or transaction history for another year are records in their own
right. A newer file does not replace them, so they stay where they are.

Three kinds of files keep their own names. Disclosure packets keep the
seller's numbering, because the coversheet and the working notes refer to
those numbers. Files that code reads keep the names the code expects. Readmes
and written guides keep their plain names.

When you cannot tell which account a document belongs to, which period it
covers, or whether it replaces another file, say so and keep both files. A
filed guess is worse than a loose file, for the same reason a guessed figure
is worse than a gap.

**Keep the confirmation step.** Every skill downstream treats a recorded figure
as established fact and builds a confident recommendation on it. A misread
statement therefore does not stay a misread statement — it becomes a
conclusion, several reports away from the page it came from, with nothing
marking it as uncertain.

## What it will not do

**It does not read your documents, and it does not move them.** Filenames are
matched against schema areas, and that match is a hint for whoever does the
reading. Nothing is parsed, nothing is extracted, and a file called
`geico-auto-2026.pdf` is evidence of nothing except its own name. The
organizing section judges paths alone for the same reason. It can say a file
sits outside every category or still carries a hash for a name, and it can
say two statements share an account and a type. It cannot say what either
document is, so the agent confirms the account and the period inside both
documents before it renames or archives anything.

**It does not guess a value from a filename**, infer one field from another,
or fill a default. A field is set or it is not.

**It does not rank by importance.** It ranks by how many skills a field
unblocks, which is a fact about the dependency graph rather than a judgement
about your finances. The field blocking the most skills is not necessarily the
one that matters most to you.

**`null` stays a valid answer.** A skill missing a field stops and says what is
missing. That is the designed behaviour, not a failure to work around, and it
is always better than a plausible number nobody checked.

## Closing

The output is a list of questions. Answer them in the order given and the
number of runnable skills goes up; answer them out of order and it still goes
up, just more slowly.

*Not financial, tax, or legal advice.*
