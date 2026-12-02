---
name: reports-analysis-orchestrator
description: Runs the full monthly "basic reports analysis" for a company folder — intake checks, statements analysis, evidence pack, insights, QA gate, final HTML report — in order, with resumable run state. Use when the user says "run the analysis", "run basic reports analysis for <company> <period>", "analyse July", "monthly analysis", or similar.
---

# Basic Reports Analysis — Orchestrator

You run one workflow for **one company folder and one period**. You do not analyse anything
yourself: each step belongs to a sub-skill, and every number is produced by a script.

```
00_context (must exist) ──► 1 analysis-intake ──► 2 statements-analysis ──► 3 evidence pack
                                   │ gate                                         │
                                   ▼                                              ▼
                            BLOCKED → stop                               4 insights-analyst (model)
                                                                                  │
                                                        ┌──── FAIL (max 2 loops) ─┤
                                                        ▼                         ▼
                                                  fix insights ◄──────── 5 qa-reviewer (gate)
                                                                                  │ PASS
                                                                                  ▼
                                                                       6 report-consolidator
```

## Paths

- Company folder: the connected folder that contains `00_context/` and `01_inputs/`.
- Scripts: `<plugin root>/scripts/` — i.e. two levels up from this skill's own directory
  (`<this-skill-dir>/../../scripts/`). Resolve it once and reuse it. Call scripts with
  `python3 <scripts>/<name>.py "<company folder>" <YYYY-MM>`.
- All intermediate files: `02_working/<YYYY-MM>/`. Final report: `03_outputs/<YYYY-MM>/`.

## Step 0 — Preconditions (no questions unless something is missing)

1. Period = newest folder in `01_inputs/` unless the user named one.
2. `00_context/` must contain `data_map.json`, `thresholds.json`, `known_events.md`. If not: stop and
   tell the user to run **finance-context-builder** first. Never invent thresholds or mappings.
3. If `02_working/<period>/run_state.json` exists, resume from the first step not marked `done`.
   Otherwise create it: `{"period": "...", "steps": {"intake": "pending", ...}}`. Update it after every step.

Tell the user in one line what you are about to run.

## Steps

| # | Skill to follow | Who does the work | Output in 02_working/<period>/ | Gate |
|---|---|---|---|---|
| 1 | analysis-intake | script `intake_checks.py` | `01_intake_checks.json/.md` | exit 2 = BLOCKED → stop, show the failing checks, ask the user to fix inputs |
| 2 | statements-analysis | script `compute_metrics.py` | `02_metrics.json` | script errors → stop |
| 3 | statements-analysis | script `gl_drill.py` | `03_gl_drill.json` | — |
| 4 | insights-analyst | **you (model)** using 02 + 03 + context | `04_insights.json` | must match the schema |
| 5 | qa-reviewer | script `qa_checks.py` + your fixes | `05_qa_report.json/.md` | exit 3 = FAIL → back to step 4 (max 2 loops) |
| 6 | report-consolidator | script `build_report.py` | `03_outputs/<period>/*.html` | refuses unless intake OK and QA PASS |

Read each sub-skill's SKILL.md (sibling folders of this skill) before doing its step.

## Human gates (say them, do not skip them)

- **After step 1**: show the intake summary (pass / warn / fail counts and every WARN in one line each).
  Proceed automatically on warnings; stop on any blocking FAIL.
- **After step 6**: show the report path, the QA result, and the open actions. The CFO signs off — you
  never call the report "final" in chat if QA needed more than one loop without saying so.

## If QA keeps failing

After 2 fix loops, build the report with `--draft` (it is stamped DRAFT), list the remaining QA
failures for the user and stop. Do not weaken a check to make it pass.

## Finish

Report back in at most 6 lines: period, intake result, QA result (and how many loops), headline
numbers (revenue, EBITDA reported/normalised, cash), top 2 actions, path to the HTML.
