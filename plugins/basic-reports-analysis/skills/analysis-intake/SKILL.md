---
name: analysis-intake
description: Step 1 of the basic reports analysis. Checks that a period's inputs are complete AND internally consistent (BS balances, CF ties to BS, GL ties to P&L, aging ties to BS, bank ties to books, payroll ties to GL, duplicates) before any analysis. Use when the orchestrator reaches intake or the user asks "are my inputs ready", "check the data for <period>".
---

# Analysis Intake — completeness and integrity gate

**Principle:** "the file is there" is not the same as "the data is right". A report built on a
balance sheet that does not balance, or a GL that does not tie to the P&L, looks finished and is
wrong. Intake catches that before anyone writes a sentence of analysis.

## Run

```
python3 <plugin root>/scripts/intake_checks.py "<company folder>" <YYYY-MM>
```

The script reads file patterns, sheet names and account mappings from `00_context/data_map.json`
and tolerances from `thresholds.json`. It writes `02_working/<period>/01_intake_checks.json` and `.md`.

## The checks

| # | Check | Blocking if failed |
|---|---|---|
| C1 | All required files present (statements, GL, revenue by customer, AR/AP aging, payroll, banks) | yes |
| C2 | ≥ 13 contiguous months including the period | yes (< 7 months) |
| C3 | Every account mapped in context | yes |
| C4 | Balance sheet balances, every month | yes |
| C5–C7 | Net income P&L = CF; ending cash CF = BS; CF net change = Δ BS cash | yes |
| C8 | Retained earnings roll forward by net income | warn |
| C9 | GL detail = P&L by account (current + prior month) | yes |
| C10 | Revenue by customer = P&L revenue | warn |
| C11–C12 | AR / AP aging = BS | yes if ≥ materiality |
| C13 | Bank statements = book cash (bank is source of truth) | yes if ≥ materiality |
| C14 | Payroll register = payroll GL accounts | warn |
| C15 | Duplicate postings (same counterparty + reference + amount) | warn — books error |
| C16 | AR overdue profile | warn — business risk |

Only the three statements and the GL are required. Revenue by customer, AR/AP aging, payroll and bank
statements are optional: when one is not provided (null in `data_map.files`), the checks that need it
show **SKIP** — they are not failures. Tell the CFO in one line which checks were skipped and which file
would enable them.

## What you do with the result

- **Exit code 2 (BLOCKED):** stop the workflow. Show each failing check with its detail and say
  exactly which file must be fixed. Do not try to "work around" bad data.
- **Exit code 0 with warnings:** show every WARN in one line and ask the CFO whether to continue
  (orchestrator Gate A). Every WARN must later appear in the insights as a risk or action — QA enforces
  this (Q6). A WARN that was an action last month and is still there shows up again in follow-ups (Q9).
- Never edit files in `01_inputs/`. Never change a tolerance to make a check pass.

## Why the CFO cares

Each check is one sentence a reviewer would otherwise check by hand. Writing them as code means
they run every month, on every company, in seconds — and the report can say *how* it was checked.
