---
name: finance-context-builder
description: Builds (or updates) the finance context a company's analysis workflows run on — scans the company folder's raw inputs, pre-fills everything it can find, asks the CFO only what it cannot know (5-7 questions), and writes validated context files to 00_context/. Use when the user says "build context", "set up context for <company>", "update context", "new period", or before running any analysis workflow on a folder whose 00_context/ is empty.
---

# Finance Context Builder

You build the **context layer** that every finance workflow reads first. Context = the facts and
rules an analyst would otherwise keep in their head: what the business is, where each number lives,
how accounts map to P&L lines, what counts as material, which source wins when two disagree, and
what management already knows about the period.

**Why this matters (say it to the user once, in one sentence):** without written context, two runs
of "analyse my P&L" use different thresholds, different groupings and miss what management already
knows — so results are neither repeatable nor comparable.

## Folder contract

The user's company folder (connected in Cowork) must look like this:

```
<Company>/
  00_context/            <- you write here
  01_inputs/<YYYY-MM>/   <- raw data, read-only for you
  02_working/<YYYY-MM>/  <- workflows' intermediate files
  03_outputs/<YYYY-MM>/  <- final reports
```

If the structure is missing, create the four folders and stop: ask the user to put the raw files
into `01_inputs/<YYYY-MM>/`. Never move or edit files in `01_inputs/`.

## Step 1 — Identify company folder and period

Find the connected folder that contains `01_inputs/`. Period = the newest `01_inputs/<YYYY-MM>/`
unless the user names one. Confirm both in one line ("Company folder: X, period: 2026-07") and go on —
do not wait for a reply unless something is ambiguous (several companies, several periods).

If `00_context/` already has files, this is an **update**: read them, and in Step 4 ask only about
what changed (new accounts from the scan, events of the new period). Never rebuild from scratch.
Read `learned_rules.json` and `improvement_backlog.md` too: they hold what the CFO approved after
earlier runs (written by **feedback-learner**). Never edit or drop a learned rule here — if a scan shows
a rule's account was renamed or retired, list it as a question for the CFO.

## Step 2 — Scan (script, not judgement)

Run the scanner from this skill's `scripts/` folder:

```
python3 <this-skill-dir>/scripts/scan_inputs.py "<company folder>" <YYYY-MM>
```

It writes `00_context/_scan.json`: each file's role (P&L / BS / CF statements, GL, AR/AP aging, payroll, bank,
revenue by customer), file-name patterns, sheet names, months covered, every P&L and BS account
with a suggested category and a confidence, payroll headcount by department, payroll notes, and a
list of `questions_for_cfo`.

Also read anything in the folder that describes the company (e.g. a company brief, a previous
report) and any connected source the user points you to. Prefer facts from files over assumptions.

## Step 3 — Pre-fill

Draft all five context files (formats below) from the scan and from what you read. Mark every
value you inferred rather than read with `(inferred)` so the CFO can see it.

## Step 4 — Short interview (5-7 questions, one message)

Show a compact summary of what you found (files by role, months covered, account mapping as a
table grouped by category, headcount), then ask **in one message** only what you could not
determine. Number the questions so the CFO can answer "1: yes, 2: 10% and $5K…". Default set:

1. **Business model, revenue streams & accounting policies** — confirm the archetype you detected
   (saas / services / ecommerce / marketplace / other), billing patterns (monthly, annual prepay,
   quarterly…), how prepaid revenue is recognised, the capitalisation threshold and what is accrued.
   Write the policies into `company_profile.md` under `## Accounting policies`.
2. **Account mapping** — confirm the table; ask explicitly about every low-confidence account.
3. **Materiality** — "Flag a line when it moves ≥ X% MoM AND ≥ $Y" (propose 10% and $5,000 or
   ~1.5% of monthly revenue, whichever is larger).
4. **Benchmarks & targets** — default ranges for the archetype (see `references/default_benchmarks.json`)
   or the company's own targets (gross margin, EBITDA margin, DSO…)?
5. **Known events this period** — hires, new/lost customers, one-off costs, migrations, estimates,
   unusual billing. Ask for amounts and whether each is one-time, temporary or recurring.
6. **Source of truth & conflicts** — cash: bank or books? P&L/BS: which export? When two sources
   disagree: show the difference, never silently pick one (default).
7. **Normalisation & runway** — which classes to exclude from normalised EBITDA (default: one_time,
   temporary, error) and runway basis (trailing 3/6/12 months; use 12 if revenue is lumpy).

Skip a question if the answer is already in a file. Do not ask anything else.
**Fast path:** if the user says the answers are in a document (e.g. a company brief in the folder),
read it, fill every answer you can from it with the source noted, and ask only what is still open. If the user answers
only partly, write what you have, list the gaps in `context_log.md` as OPEN, and continue.

## Step 5 — Write the context files

Write exactly these files to `00_context/` (templates in `references/context_templates.md`):

| File | Purpose | Read by |
|---|---|---|
| `company_profile.md` | business, revenue streams, billing, team, audience, currency | insights, report |
| `data_map.json` | file patterns per role, sheet names, account→category mapping, payroll dept→account, source of truth | every script |
| `thresholds.json` | archetype, materiality, benchmarks (CFO targets override defaults), normalisation policy, runway basis | metrics, QA |
| `known_events.md` | what management already knows about the period: event, amount, account, class, source | insights, QA |
| `context_log.md` | dated entries: created/updated, what changed, who confirmed, OPEN items | humans |

Two more files appear later and are written **only** by feedback-learner after CFO approval — never by
you: `learned_rules.json` (classification rules learned from CFO feedback, read by insights and QA)
and `improvement_backlog.md` (candidates for new checks, for the skill owner).

Rules:
- **Required inputs:** P&L, balance sheet, cash flow and GL detail. **Optional:** revenue by customer,
  AR/AP aging, payroll register, bank statements. If an optional file does not exist, set
  `data_map.files.<role>` to `null` (bank statements: `[]`) and give the reason in
  `data_map.unavailable.<role>` (e.g. "not exported, CFO 2026-12-03"). The analysis then skips the checks
  that need it and the report says what was not checked. Never invent a pattern for a missing file.
- File-name **patterns**, not exact names (e.g. `AR_aging_*.csv`), so next month works unchanged.
- Thresholds and mappings live **only** here, never inside a workflow skill. Logic in skills,
  settings in context.
- Every known event gets a class: `one_time`, `temporary`, `recurring`, `variable`, `timing`, or
  `error`, plus the evidence ("CFO, interview 2026-08-03").

## Step 6 — Validate (script) and hand off

```
python3 <this-skill-dir>/scripts/validate_context.py "<company folder>" <YYYY-MM>
```

Fix every ERROR and re-run until it prints `CONTEXT VALID`. Then tell the user, in at most 5 lines:
files written, open items (if any), and the next step ("run the basic reports analysis for
2026-07").

## Updating context next month

Run the same skill with the new period. Re-scan, compare with the existing `data_map.json`, ask only
about: new or renamed accounts, new files, and this period's known events. Append a dated entry to
`context_log.md`. Never delete prior known events — move them under a `## Past periods` heading.
