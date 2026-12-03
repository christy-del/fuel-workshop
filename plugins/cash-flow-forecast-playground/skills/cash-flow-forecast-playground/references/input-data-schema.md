# Input data schema

Collect the sections below before generating any code. Copy the shape, don't invent values for
anything the user hasn't given you — ask instead.

## 1. Company profile

- Industry, business model (subscription / project-based / retail / marketplace / retainer+project /
  mixed), legal structure, pricing model, currency, stage, team size
- Historical period available, last actual month (everything through this month is read-only),
  forecast period (from/through), anchor cash balance at end of last actual month

## 2. Historical P&L (full actual period, monthly)

Rows, per month:

- Gross revenue; MRR/ARR if recurring; NewBiz MRR, one-off revenue, bootstrap, downsells, upsells,
  churn ($ and %)
- Less: discounts (sales/CSM/referral), bad debt → Net revenue
- COGS: direct labor (project team salary + employer tax + bonuses), project direct cost,
  subcontractors, direct software, payment processor fees
- Gross Profit + margin
- OPEX by function: Sales, Marketing, Outbound, R&D, G&A — each broken into salary / software /
  other as available
- EBITDA + margin
- Depreciation & amortization, non-operating income, taxes
- Net Income + margin
- Cash balance (ending of month)

Check on ingest: `net_income[m] == gross_profit[m] - opex[m] - depreciation[m] + non_op[m] - taxes[m]`
for every actual month (see `data-quality-checks.md`).

## 3. Revenue sources

One row per revenue-generating entity (client, project, contract, product line):

- Entity name, revenue type (recurring / one-time / project / retainer / milestone / product sale)
- Amount per period, **billing frequency** (monthly / quarterly / annual / one-time / per-milestone /
  per-delivery) — this is not a cosmetic label, it drives when cash is actually invoiced; see
  `direct-cash-flow-method.md`
- Next/first billing date, billing pay-day (1–31, if applicable)
- **`avg_days_to_pay`** — the average number of days between invoice and cash receipt for this
  customer, plus which source it came from: actual payment history (preferred), stated contract
  terms (Net 15/30/45), or a blended assumption for customers with no history yet. Don't default this
  to 30 days without asking — for enterprise SaaS contracts the real number is often 45+, and using
  the wrong one is the single most common way a cash forecast quietly drifts from reality
- Duration/end date (ongoing, or a specific end month), expected churn month if known
- Category (subscription tier / project type / product line / service package)

**Normalize frequency to a monthly-equivalent when reconciling to MRR/recognized revenue** — monthly
= amount as-is, quarterly = amount / 3, annual = amount / 12. This monthly-equivalent is what shows
up in the P&L and Active MRR tabs (revenue *recognized*). It is a separate number from what gets
*billed* in a given month and separate again from when that billing turns into *cash* — see
`direct-cash-flow-method.md` for how billings and days-to-pay turn into the Cash Inflow tab. One-time
and milestone-based revenue is recognized in the month(s) it's actually invoiced, not smoothed into a
monthly run-rate, and its cash timing follows the same `avg_days_to_pay` treatment.

## 4. Payroll roster

One row per position:

- Position/department, employment type (employee / contractor / agency / consultant / advisor),
  base monthly gross, bonus formula, start month, end month
- **`plLine`**: which of the six canonical P&L destinations this role's cost lands in (see SKILL.md
  §Canonical category taxonomy)

Employment type affects loaded cost: employees typically carry employer tax burden on top of gross
in the P&L; contractors/agencies usually flow through at the invoiced amount with no employer tax
add-on. Confirm which convention the user's numbers already reflect before you build the payroll →
P&L reconciliation check — if gross figures don't include employer tax, the check needs a tolerance
band for that, not a "discrepancy" flag.

Plus: any one-off payment overrides (employee, month, amount).

## 5. Software subscriptions

One row per subscription:

- Category (FP&A / Marketing / R&D / Ops / Outbound / Sales / Recruitment / Product & COGS / Finance
  — display category), monthly amount, frequency (recurring / one-off), status (must-have /
  nice-to-have / low-usage / canceled)
- **`plLine`**: same six-destination mapping as payroll — this is what makes the software
  reconciliation check actually sum to the P&L software lines

## 6. Cash inflow schedule (only if the build needs a detailed Cash Inflow tab)

With `billing_frequency` and `avg_days_to_pay` captured per entity in §3, the Cash Inflow tab's
per-client, per-month cash receipt is *derived*, not manually entered — see
`direct-cash-flow-method.md`. Manual entry is still the right call when the user has better
information than the formula would produce (a known payment plan, a customer who's asked to defer,
etc.) — treat that as an override on top of the derived figure, not a replacement for collecting
`billing_frequency` / `avg_days_to_pay` in the first place.

Still collect separately: NewBiz cash inflow (clients not yet in the roster — apply a blended
`avg_days_to_pay` assumption, confirmed with the user), AR receivables from named clients with a
payment offset, opening AR balance at the start of the actual period (if available — otherwise assume
zero and say so), and vendor prepayments / large one-off outflows (bonus payouts, tax payments,
equipment).

## 7. Forecast assumptions (for plan months)

Expected new bookings/month, expected churn rate or $ amount, expected upsell/expansion, salary
increases (when/how much/which cohort), planned new hires (position/start/cost/type), one-time
expenses, marketing spend ramp, FX assumptions, inflation/indexation assumptions, known tax changes.

## 8. Special constraints

Break-even target month, minimum cash runway, investor milestone dates.
