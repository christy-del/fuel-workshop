---
name: statements-analysis
description: Steps 2-3 of the basic reports analysis. Computes every P&L, cash-flow, working-capital, customer and balance-sheet metric by script (MoM, YoY, trailing averages, vertical %, benchmark bands, operating leverage, OCF bridge, runway, DSO/DPO, MRR bridge, ratios) and builds the evidence pack for root-cause work. Use when the orchestrator reaches statements analysis or the user asks to "compute the metrics" for a period.
---

# Statements Analysis — numbers by script, never by the model

**Principle:** a language model is good at explaining and bad at adding up 14 columns. So every
number in the report comes from `compute_metrics.py`; the model never computes, rounds or
re-derives a figure. If a number you need is not in the output, add it to the script — do not
calculate it in chat.

## Run

```
python3 <plugin root>/scripts/compute_metrics.py "<company folder>" <YYYY-MM>   # -> 02_metrics.json
python3 <plugin root>/scripts/gl_drill.py        "<company folder>" <YYYY-MM>   # -> 03_gl_drill.json
```

## What `02_metrics.json` contains

| Block | Content | Settings come from |
|---|---|---|
| `pl_table` | per line: current, prior, MoM $ and %, average MoM % of the prior 6 months **per line**, YoY %, % of revenue, `material` flag | materiality in thresholds.json |
| `account_variance` | per account: movement, new-this-month, months non-zero in last 6, 6-month average | — |
| `vertical` | gross margin, opex, S&M, R&D, G&A, EBITDA as % of revenue + band | benchmarks (CFO targets override) |
| `operating_leverage` | cost-line growth vs revenue growth, MoM **and** YoY chips; EBITDA uses margin change (profit line logic) | — |
| `cash` | cash, CFO/CFI/CFF series, OCF bridge that must tie to the CF statement, trailing 3m and TTM, runway on the context basis | runway_basis |
| `ar_ap` | AR/AP totals, aging buckets, DSO, DPO, CCC, top debtors with overdue, top creditors | — |
| `customers` | new logos, churn, expansion, contraction, bridge check, concentration | — |
| `ratios` | current, quick, cash ratio, D/E, interest coverage, working capital | — |
| `kpis` | headline numbers + Rule of 40 for SaaS (formula fixed in code) | archetype |

`03_gl_drill.json` is the **evidence pack**: for every account inside a material line it lists
counterparty movements, the biggest current-month GL lines with references, duplicate references,
payroll headcount and new hires by department, payroll notes, new/churned customers, overdue AR, and
`prior_actions` — every action last month's report committed to (ref `<period>#A<n>`), plus open
follow-ups carried forward, so insights must report their status this month.

## Built-in self-checks (the script prints them)

- OCF bridge (NI + D&A ± working-capital changes) must equal the CF statement's operating cash flow.
- Revenue bridge (prior + new + expansion − contraction − churn) must equal current revenue.
If either prints `False`, stop and tell the user — the inputs are inconsistent.

## Rules

- A line is **material** only if it moved ≥ `mom_pct` AND ≥ `mom_abs` (from context). Lines below
  materiality are not explained — the report says so explicitly instead of calling them "in line".
- Benchmarks, targets and the runway basis are read from context; never hard-code them here.
