# CFO × Claude workshop — accurate finance automations

Kit for a 30-minute hands-on workshop: build a monthly financial analysis on Claude that gives the
**same structure every month, every number traceable, and errors caught before the CFO sees them.**

## What's inside

| Folder | What |
|---|---|
| `plugins/finance-context-builder` | Skill that scans a company folder, pre-fills the context and asks the CFO 5–7 questions → `00_context/` |
| `plugins/basic-reports-analysis` | 7 skills: orchestrator → intake → statements analysis → insights → QA → report → feedback-learner (closed loop) |
| `plugins/cash-flow-forecast-playground` | Skill that builds an interactive single-file HTML cash-flow model (P&L, payroll, software, MRR, cash inflow) with direct-method collection timing; sample output in `examples/` |
| `plugins/finance-inbox-automation` | Google Sheets + Apps Script + Claude kit that reads a finance inbox (AR remittances, plus AP invoices, statements, POs, collections, payouts), with demo emails and answer keys |
| `plugins/fuel-skill-builder` | Skill that builds a new finance agent skill through an interview, or validates an existing SKILL.md |
| `workspace-template/Brightwave` | Fictional SaaS company with 14 months of raw data (QuickBooks P&L / BS / CF exports, GL, AR/AP aging, payroll, bank statements) |

## Install (Claude desktop app → Cowork)

1. **Customize → Plugins → Add → Add marketplace** → paste `https://github.com/christy-del/fuel-workshop`.
   Install **finance-context-builder** and **basic-reports-analysis**.
2. Download this repository: green **Code** button → **Download ZIP**, unzip it.
   *Fallback for step 1:* **Customize → Plugins → Add → Upload plugin** and pick the folders
   `plugins/finance-context-builder` and `plugins/basic-reports-analysis` from the unzipped repo (or zip each folder and upload the zip).
3. Copy `workspace-template/Brightwave` to e.g. `Documents/CFO-Workshop/Brightwave`.
4. In Cowork create a project **CFO Workshop** and add the `Brightwave` folder to it.
5. Check: in a new chat in that project type *"What plugins and folders do you have access to?"* —
   you should see both plugins and the Brightwave folder.

Claude Code users: `/plugin marketplace add christy-del/fuel-workshop`, then
`/plugin install finance-context-builder@fuel-workshop` and `/plugin install basic-reports-analysis@fuel-workshop`.
Optional extras: `/plugin install cash-flow-forecast-playground@fuel-workshop`, `/plugin install finance-inbox-automation@fuel-workshop`, `/plugin install fuel-skill-builder@fuel-workshop`.

## Run

```
Build the finance context for Brightwave for 2026-07.      (answer the questions from Brightwave_company_brief.md)
Run the basic reports analysis for Brightwave, 2026-07.
```

At the end the orchestrator asks you, as the CFO, to sign off and give feedback on each driver. Your
feedback becomes proposals; the ones you approve are written into `00_context/` and the next month's
run follows them.

## Closed loop

```
report → CFO sign-off + feedback (06_cfo_feedback.json)
       → feedback-learner proposals (07_lessons.md) → CFO approves each one
       → 00_context: learned_rules.json · known_events.md · data_map.json · improvement_backlog.md · context_log.md
       → next run: insights apply the rules, QA enforces them (Q8), every last-month action is followed up (Q9)
       → 02_working/run_history.json shows the trend: fewer CFO corrections, QA loops and warnings
```

The model does not learn; the system does — through written, CFO-approved memory. Agents never
loosen a threshold, delete a rule or change code by themselves, and a learned rule never overrides the data.

## Inputs

**Required:** P&L, balance sheet and cash flow (monthly, ideally 13+ months) and GL detail.
**Optional:** revenue by customer, AR/AP aging, payroll register, bank statements. Without them the related checks are skipped (shown as SKIP) and the report says what was not checked.

## Folder contract

```
<Company>/
  00_context/            context: company profile, data map, thresholds, known events, change log,
                         learned rules + improvement backlog (written only after CFO approval)
  01_inputs/<YYYY-MM>/   raw data for the month (read-only)
  02_working/<YYYY-MM>/  every step's output = audit trail, incl. CFO feedback and lessons
  02_working/run_history.json   one row per run: corrections, QA loops, warnings, rules
  03_outputs/<YYYY-MM>/  final HTML report
```

## Design principles

1. **Context first** — thresholds, mappings and known events are written once, not re-typed in prompts.
2. **Numbers by script, words by model** — the model never adds up a column.
3. **Intake checks integrity, not just presence** — BS balances, CF ties, GL ties, bank ties, duplicates.
4. **Separate QA gate** — explanations are checked against the numbers before the report is built.
5. **Fixed template** — stable layout and formulas; only numbers and checked explanations change.
6. **Everything leaves a trail** — `02_working/` shows which step produced which number.
7. **Human at two points** — the CFO confirms intake warnings and signs off the report with feedback.
8. **Closed loop** — approved feedback becomes context and rules; QA enforces them next month.

## Anatomy of a skill (agent)

Trigger (frontmatter `description`) · role and limits · inputs (which files, from which step) ·
steps + scripts (everything computable is a script) · output contract (exact file and schema in
`02_working/`) · checks and gates (when to stop, when to send work back, when to ask the CFO).

All data is fictional. MIT licence. Made by Christy (Fuel Finance).
