---
name: reports-analysis-orchestrator
description: Runs the full monthly "basic reports analysis" for a company folder as a closed loop — intake checks, statements analysis, evidence pack (incl. last month's actions), insights under CFO-approved learned rules, QA gate, fixed-template HTML report, CFO sign-off with structured feedback, and lessons that the CFO approves into 00_context for next month — in order, with resumable run state. Use when the user says "run the analysis", "run basic reports analysis for <company> <period>", "analyse July", "monthly analysis", or similar.
---

# Basic Reports Analysis — Orchestrator

You run one workflow for **one company folder and one period**. You do not analyse anything
yourself: each step belongs to a sub-skill, and every number is produced by a script. The workflow
is a **closed loop**: what the CFO corrects this month is written down, approved, and read by the
next month's run.

```
00_context (incl. learned_rules) ──► 1 intake ──► [GATE A: CFO if warnings] ──► 2 metrics ──► 3 evidence
                                       │ FAIL → stop                                        (+ last month's actions)
                                                                                             │
                                  ┌──── FAIL (max 2 loops) ───────────── 5 QA ◄──── 4 insights (model,
                                  ▼                                       │ PASS        learned rules)
                            fix insights                                  ▼
                                                                    6 report (fixed template)
                                                                          │
                                                  [GATE B: CFO sign-off + feedback] ── 06_cfo_feedback.json
                                                                          │
                                         8 feedback-learner: proposals → CFO approves → 00_context
                                                                          │
                                                  next month's run reads the new rules ──┘
```

## Paths

- Company folder: the connected folder that contains `00_context/` and `01_inputs/`.
- Scripts: `<plugin root>/scripts/` — i.e. two levels up from this skill's own directory
  (`<this-skill-dir>/../../scripts/`). Resolve it once and reuse it. Call scripts with
  `python3 <scripts>/<name>.py "<company folder>" <YYYY-MM>`.
- All intermediate files: `02_working/<YYYY-MM>/`. Final report: `03_outputs/<YYYY-MM>/`.
  History of all runs: `02_working/run_history.json`.

## Step 0 — Preconditions (no questions unless something is missing)

1. Period = newest folder in `01_inputs/` unless the user named one.
2. `00_context/` must contain `data_map.json`, `thresholds.json`, `known_events.md`. If not: stop and
   tell the user to run **finance-context-builder** first. Never invent thresholds or mappings.
   `learned_rules.json` is optional (it appears after the first approved lessons).
3. Look at the previous period: if `02_working/<previous period>/` has `06_cfo_feedback.json` but no
   `07_lessons.json` with every proposal decided, tell the user in one line: "Last month's feedback
   has N undecided lessons — approve them first so this run can use them?" and run step 8 for that
   period if they agree. Do not silently skip last month's lessons.
4. If `02_working/<period>/run_state.json` exists, resume from the first step not marked `done`.
   Otherwise create it: `{"period": "...", "steps": {"intake": "pending", ...}}`. Update it after every step.

Tell the user in one line what you are about to run, including how many learned rules are active.

## Steps

| # | Skill to follow | Who does the work | Output in 02_working/<period>/ | Gate |
|---|---|---|---|---|
| 1 | analysis-intake | script `intake_checks.py` | `01_intake_checks.json/.md` | exit 2 = BLOCKED → stop. Warnings → **Gate A** |
| 2 | statements-analysis | script `compute_metrics.py` | `02_metrics.json` | script errors → stop |
| 3 | statements-analysis | script `gl_drill.py` | `03_gl_drill.json` (incl. `prior_actions`) | — |
| 4 | insights-analyst | **you (model)** using 02 + 03 + context + learned rules | `04_insights.json` | must match the schema |
| 5 | qa-reviewer | script `qa_checks.py` + your fixes | `05_qa_report.json/.md` | exit 3 = FAIL → back to step 4 (max 2 loops) |
| 6 | report-consolidator | script `build_report.py` | `03_outputs/<period>/*.html` | refuses unless intake OK and QA PASS |
| 7 | (this skill) CFO review | **CFO** | `06_cfo_feedback.json` | **Gate B** — the run is not finished without it |
| 8 | feedback-learner | script `lessons.py` + you + **CFO** | `07_lessons.json/.md` → `00_context/` | nothing reaches 00_context without CFO approval |

Read each sub-skill's SKILL.md (sibling folders of this skill) before doing its step.

## Human gates (say them, do not skip them, never answer them yourself)

**Gate A — after step 1, only if there are warnings.** Show pass / warn / fail counts and every WARN
in one line each, then ask: "Continue with these warnings? They will appear as actions in the report."
Wait for the answer. No warnings → continue without asking. Any blocking FAIL → stop.

**Gate B — after step 6: CFO sign-off and feedback.** Show the report path, the QA result (and loops),
the EBITDA bridge in one line, and then the drivers as a numbered table (id, line, amount, class,
one-line explanation). Tell the CFO there are two ways to answer: fill in the **CFO review** form at
the bottom of the HTML report (it produces `06_cfo_feedback.json` to download or copy), or answer in
the chat. If they paste JSON, validate it against the shape below and write it to
`02_working/<period>/06_cfo_feedback.json`; if they say the file is saved, read it from there. If they
prefer the chat, ask in **one message**:
1. Sign-off: approved / approved with changes / rejected?
2. For each driver: ✓ correct, or a new class, or "wrong" — with a short reason. A correct driver
   can be marked "make it a rule" to fix it for next month.
3. Anything material the report missed?
4. Anything we should know about next month (known events)?
5. Any account mapped to the wrong line?
Write the answers to `02_working/<period>/06_cfo_feedback.json` in exactly this shape:

```json
{"period": "YYYY-MM", "reviewer": "CFO", "reviewed_at": "YYYY-MM-DD",
 "signoff": "approved | approved_with_changes | rejected",
 "drivers": [{"id": "D4", "verdict": "correct | reclassify | wrong", "new_classification": "temporary",
              "counterparty": "optional - narrows the rule", "make_rule": true, "comment": "why"}],
 "missed": [{"what": "...", "account": "1200", "amount": 10220, "classification": "optional", "make_rule": false, "comment": "..."}],
 "known_events": [{"period": "YYYY-MM", "event": "...", "amount": "...", "account": "...", "class": "timing"}],
 "account_mapping": [{"account": "6150", "category": "ga", "comment": "..."}],
 "comments": ["free text"]}
```
If the CFO answers "all fine", write every driver as `correct` and `signoff: approved`. Then re-run
`build_report.py` so the report's trust strip shows the sign-off. If the CFO reclassified drivers,
the report keeps this run's numbers (it was signed off as is) and the change takes effect next run;
if the CFO wants this month changed, go back to step 4 instead.

## If QA keeps failing

After 2 fix loops, build the report with `--draft` (it is stamped DRAFT), list the remaining QA
failures for the user and still run Gate B — a draft needs the CFO's eyes most. Do not weaken a check.

## Finish

Report back in at most 7 lines: period, intake result, QA result (and loops), headline numbers
(revenue, EBITDA reported / corrected / normalised, cash), follow-ups from last month (done / open),
lessons approved into 00_context, path to the HTML.
