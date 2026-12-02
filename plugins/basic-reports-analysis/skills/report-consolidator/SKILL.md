---
name: report-consolidator
description: Step 6 of the basic reports analysis. Renders the board-ready HTML report from the checked JSON files with a fixed template (same sections, order and formulas every month), refusing to publish if intake is blocked or QA has not passed. Use when the orchestrator reaches the report step or the user asks to "build the report".
---

# Report Consolidator — fixed template, variable content

**Principle:** decide up front what is **stable** and what is **variable**.

| Stable (code, same every month) | Variable (changes every month) |
|---|---|
| Section list and order, KPI cards, tables, charts | the numbers (from 02_metrics.json) |
| Formulas (Rule of 40, DSO, normalisation) | drivers, explanations, risks, summary (QA-checked) |
| Colours and bands (from context benchmarks) | which lines are material |
| "How this report was checked" section | intake / QA results |
| Follow-ups section, sign-off strip | last month's actions and their status, CFO sign-off, rules applied |

Because the layout never changes, two months can be compared side by side and a reader learns
where to look. The model does not design the report each time.

## Run

```
python3 <plugin root>/scripts/build_report.py "<company folder>" <YYYY-MM>
```

Writes `03_outputs/<period>/<Company>_Analysis_<period>.html`. The script refuses to build if intake
is BLOCKED or QA is not PASS. Only the orchestrator may use `--draft` (after 2 failed QA loops); a
draft is stamped DRAFT on every page.

## Sections (fixed)

1. Trust strip — intake result, QA result, open intake warnings, CFO sign-off, learned rules applied
2. Key metrics & financial health — P&L, cash, balance-sheet cards; Rule of 40; normalised EBITDA
3. Executive summary
4. P&L decomposition — 14-month table, what moved and why, drivers with class and evidence,
   EBITDA bridge (reported → corrected → normalised), vertical analysis vs benchmarks, operating leverage, charts
5. Cash flow — cash trend, EBITDA vs OCF, OCF bridge (ties to CF statement), runway, AR/AP
6. Customers — new / churn / expansion bridge, concentration
7. Balance sheet ratios
8. Follow-ups from last month — every prior action with status and evidence
9. Risks & actions
10. How this report was checked — workflow steps (script / model / CFO), intake checks, QA checks

## After building

Open the HTML once and check: the trust strip is green or explains why not; no section is empty;
the executive summary matches the drivers table. Then give the user the file path. After the CFO signs off (orchestrator Gate B), build once more so the
trust strip shows the sign-off instead of PENDING.
