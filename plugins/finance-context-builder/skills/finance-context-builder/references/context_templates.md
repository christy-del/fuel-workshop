# Context file templates

Use these shapes exactly — the analysis scripts read the JSON files by these keys.

## data_map.json

```json
{
  "company": "Brightwave Analytics, Inc.",
  "currency": "USD",
  "files": {
    "statements": {"pl": "Brightwave_QBO_ProfitAndLoss_*.csv", "bs": "Brightwave_QBO_BalanceSheet_*.csv",
                   "cf": "Brightwave_QBO_CashFlow_*.csv"},
    "gl_detail": "GL_detail_PL_accounts_*.csv",
    "revenue_by_customer": "Revenue_by_customer_*.csv",
    "ar_aging": "AR_aging_*.csv",
    "ap_aging": "AP_aging_*.csv",
    "payroll": "Payroll_register_*.csv",
    "bank_statements": ["Bank_statement_Mercury_Operating_*.csv", "Bank_statement_Mercury_Savings_*.csv"]
  },
  "unavailable": {"budget": "No budget for 2026 (CFO, 2026-08-03)"},
  "pl_mapping": {"4000": "revenue", "5000": "cogs", "6000": "sm", "6500": "rnd", "7000": "ga",
                 "8000": "da", "8100": "interest", "8200": "tax"},
  "bs_mapping": {"1000": "cash", "1200": "ar", "1300": "prepaid", "1500": "fixed_assets", "2000": "ap",
                 "2100": "accrued", "2200": "deferred_revenue", "2500": "debt", "3000": "equity", "3100": "equity"},
  "payroll_department_map": {"Customer Support": "5100", "Sales & Marketing": "6000", "Engineering": "6500", "G&A": "7000"},
  "source_of_truth": {
    "cash": "bank_statement",
    "pl_bs": "financial_statements",
    "conflict_rule": "show both values and the difference; never silently pick one"
  }
}
```

Statements can also come as ONE workbook: replace `statements` with
`"financial_statements": "*Financials*.xlsx"` and add `"sheets": {"pl": "Profit and Loss", "bs": "Balance Sheet", "cf": "Statement of Cash Flows"}`.

Allowed P&L categories: `revenue, cogs, sm, rnd, ga, da, interest, tax, other_income_expense`.
Allowed BS categories: `cash, ar, prepaid, fixed_assets, other_current_assets, other_assets, ap, accrued,
deferred_revenue, debt, other_current_liabilities, other_liabilities, equity`.
Every account code found in the statements must be mapped (validator enforces this).

## thresholds.json

```json
{
  "archetype": "saas",
  "materiality": {"mom_pct": 10, "mom_abs": 5000,
                  "rule": "flag a line if |MoM %| >= mom_pct AND |MoM $| >= mom_abs"},
  "explained_coverage_min_pct": 80,
  "benchmarks": { "...copy the archetype + universal blocks from default_benchmarks.json, then apply CFO targets..." },
  "cfo_targets": {"gross_margin_pct": 75, "ebitda_margin_pct": 15, "dso_days": 35},
  "normalization_policy": {"exclude": ["one_time", "temporary", "error"], "include": ["recurring", "variable", "timing"]},
  "runway_basis": "trailing_12m",
  "reconciliation_tolerance_abs": 1
}
```

When the CFO gives a target, put it in `cfo_targets` AND overwrite the matching Healthy bound in
`benchmarks` (e.g. DSO target 35 → `dso_days.healthy_max = 35`). Note the override in `context_log.md`.

## company_profile.md

```markdown
# <Company> — company profile
- Business model / archetype: SaaS (B2B analytics platform)
- Revenue streams: subscription (monthly / annual prepay / quarterly in advance), implementation fees
- Billing & terms: monthly invoices at month-end net-30; 3 annual prepay customers; Northwind quarterly in advance net-45
- Currency / fiscal year / accounting system: USD / calendar / QuickBooks Online
- Team: 26 FTE (Eng 13, S&M 6, Support 4, G&A 3)
- Banks & debt: Mercury operating + savings; SVB term loan
- Report audience & style: CFO + founders; numbers-first, short
```

## known_events.md

```markdown
# Known events — <YYYY-MM>
| # | Event | Amount | Account(s) | Class | Evidence |
|---|---|---|---|---|---|
| 1 | 4 engineers hired Jul 1 (permanent) | ~$34K/mo | 6500 | recurring | CFO interview 2026-08-03; payroll register |
| 2 | AWS→GCP migration project, fixed fee | $8,000 | 5050 | one_time | CFO; invoice 4521 |
```

## context_log.md

```markdown
# Context log
## 2026-08-03 — created for period 2026-07
- Built from scan of 01_inputs/2026-07 (8 files) + CFO interview (7 answers)
- Overrides: DSO healthy_max 30 → 35 (CFO target)
- OPEN: none
```
