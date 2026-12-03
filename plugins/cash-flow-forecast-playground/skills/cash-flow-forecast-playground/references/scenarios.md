# Build modes

Ask the user which of these three they need — or infer it from what they've given you (a full
template attached usually means Scenario B; a request that explicitly excludes cash timing usually
means Scenario C).

## Scenario A — build from scratch

Full architecture: all six tabs, editable plan months, saved scenarios, baseline-vs-current
comparison chart, JSON export.

What the user should be able to do once it's built:
- Click any plan-month cell and edit the number
- Toggle a client on/off in Active MRR (churn simulation)
- Change price/quantity per project per month
- Edit a client's billing frequency or `avg_days_to_pay` and see the Cash Inflow / Cash Flow tabs
  reflect the new collection timing
- Toggle each software line on/off
- Change individual payroll amounts per month
- Save a named scenario ("Save scenario as...")
- Compare baseline vs. current in a Monthly Net Income chart
- Export a JSON snapshot

## Scenario B — adapt an existing template for a new client

The user attaches a working `index.html`. You produce a copy with:

- Company name replaced in the header
- `RAW_DATA.pl`, `RAW_DATA.projects`, `RAW_DATA.software`, `payroll`, and `BASELINE` replaced with the
  new client's data
- `ACTUAL_MONTHS` / `PLAN_MONTHS` updated to match the new client's actual/forecast split

Leave unchanged: all calculation logic (P&L formulas, cash trajectory, `previously_signed_mrr`
cascade), the edit-on-click / saved-scenario / export UX, and the visual style (unless asked to
strip it back to functional-only CSS).

Before touching anything, run the checks in `data-quality-checks.md` on the new client's data — a
template swap is not exempt from validation just because the code already works for a different
client.

## Scenario C — P&L only, no cash-flow complexity

Drop the Software, Active MRR, and Cash Inflow tabs entirely. Keep Payroll (it still drives
`project_team_salary` and the other payroll-derived P&L lines). Simplify the Cash Flow tab to:
cumulative net income + a cash balance projection based on `startCash + Σ(net_income + depreciation)`
— see SKILL.md §Cash trajectory for why the depreciation add-back still applies even in this
simplified mode. No AR schedule, no vendor prepayments, no NewBiz cash inflow modeling.

State explicitly to the user that this mode assumes AR/AP timing doesn't materially affect monthly
cash — get their confirmation, don't assume it silently.

## Deliverables (all three scenarios)

1. `index.html` — opens by double-click, no deploy step
2. A data map: how each field in the user's source data maps to `RAW_DATA` / `BASELINE` / `projects`
   / `software` / `payroll` keys
3. The list of assumptions you made (e.g. "assumed monthly billing where frequency wasn't specified")
4. A TODO list of things the user needs to add manually afterward
5. A short onboarding note: how to use it, what's safe to edit, how to save a scenario, what will
   break it
6. The file itself, handed over as a downloadable artifact
