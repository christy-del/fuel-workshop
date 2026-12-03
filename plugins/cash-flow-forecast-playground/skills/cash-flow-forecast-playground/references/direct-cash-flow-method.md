# Direct-method cash flow for recurring-revenue businesses

This is the primary methodology for the Cash Inflow and Cash Flow tabs whenever the business has
recurring revenue (SaaS subscriptions, retainers) or milestone/project billing. Read this fully
before wiring the tabs — the direct method has more moving parts than the net-income shortcut, and
getting the moving parts wrong produces a cash forecast that looks reasonable but is quietly off by
exactly the size of the company's deferred revenue or AR balance.

## Why direct, not indirect, for these businesses

The indirect method starts from net income and adjusts for non-cash items. That works fine when
revenue recognition and cash collection happen in the same month. It breaks down as soon as a
business bills quarterly or annually but recognizes revenue ratably (monthly) — which is the norm
for SaaS and common for retainers — because now there are two separate timing gaps to track, not
one:

1. **Billings vs. recognized revenue** (deferred revenue) — a customer paying annually upfront
   creates a liability (deferred revenue) that shrinks as service is delivered each month. The cash
   arrived up front; the revenue shows up ratably over the year.
2. **Billings vs. cash collected** (accounts receivable) — even after an invoice goes out, the cash
   doesn't land until the customer actually pays, which for SaaS with enterprise contracts is
   typically 30-45 days, and should be modeled from each customer's actual payment history, not
   their stated terms.

The direct method sidesteps both gaps by forecasting cash the way it actually arrives: billing
amount, by billing date, collected after a lag. Build it this way rather than trying to patch the
indirect method — the direct method is also just easier to explain to a non-finance stakeholder
clicking through the playground.

## Step 1 — Billings, not revenue

For every recurring-revenue entity in the revenue roster, compute two separate monthly series:

- **Recognized revenue** (what shows up in the P&L / Active MRR tabs): the contract value spread
  evenly over the service period, regardless of when it's billed. A $9,000 quarterly contract
  recognizes $3,000/month for the three months it covers.
- **Billings** (what actually gets invoiced, and what cash timing depends on): the full amount,
  invoiced on the billing date, at the cadence in `billing_frequency`:
  - `monthly` → billed every month, same amount as recognized revenue that month
  - `quarterly` → billed once every 3 months, for the full quarter's value, on the entity's billing
    cadence (derive which months are billing months by counting forward from `next_billing_date` in
    3-month steps — never hardcode which calendar months are "the billing months")
  - `annual` → billed once every 12 months, for the full year's value, same derivation
  - `one-time` / `per-milestone` / `per-delivery` → billed in the specific month(s) defined by the
    entity's own schedule, not spread at all

Track the gap between billings and recognized revenue as a **deferred revenue** balance per entity:

```
deferred_revenue[m] = deferred_revenue[m-1] + billings[m] - recognized_revenue[m]
```

This balance should return to (or toward) zero at the end of each entity's billing period — if it
doesn't, the billing and recognition schedules are out of sync and something in the setup is wrong.

## Step 2 — Accounts receivable and days-to-pay

Every recurring-revenue entity needs an `avg_days_to_pay` figure — the average time between invoice
and cash receipt. Source it in this priority order, and record which source you used:

1. **Actual payment history for that customer**, if the user has it — this is the only source that
   should override a stated term. A customer whose contract says Net 30 but who has paid on day 50
   for the last six invoices pays on day 50; model day 50, not the contract term.
2. **The customer's stated payment terms** (Net 15 / Net 30 / Net 45), if no history exists yet.
3. **A blended company-wide DSO assumption** for NewBiz not yet in the roster, or customers with no
   history and no stated terms — ask the user for this rather than defaulting to 30 days silently.

Convert days to a whole-month lag for a monthly-grain model:

```
lag_months = round(avg_days_to_pay / 30)
```

Note this is a simplification — a customer at 45 days doesn't collect exactly half in one month and
half in the next, they collect continuously through the month. Round-to-nearest-month is the right
default for a monthly playground; if the user needs sub-month precision (e.g. a 13-week rolling
forecast), that's a different grain of model and worth flagging as out of scope rather than faking
precision this tool doesn't have.

Then:

```
cash_collected[m] = billings[m - lag_months]     // billings from lag_months ago land as cash now
ar_balance[m]      = ar_balance[m-1] + billings[m] - cash_collected[m]
```

Billings from before the modeled period (i.e. `m - lag_months` falls before `ACTUAL_MONTHS[0]`)
should be treated as zero unless the user gives you an opening AR balance to seed the first month(s)
— don't invent a number for pre-period billings.

## Step 3 — Cash paid out

For the outflow side of the direct method, the default assumption is that payroll, software, and
COGS are paid in the same month they're incurred (subscriptions auto-charge, payroll runs on
schedule) — unless the user tells you a vendor has payment terms that create a lag, in which case
apply the same `lag_months` logic to that vendor's AP. Capex, debt service, and other financing flows
land in the specific months the user specifies, never smoothed.

```
cash_paid[m] = cogs_cash[m] + opex_cash[m] + capex[m] + debt_service[m]   // depreciation excluded — it's non-cash
```

## Step 4 — Net cash flow and the cross-check

```
net_cash_flow[m] = cash_collected_from_customers[m] + other_cash_in[m] - cash_paid[m] + financing_flows[m]
cash_end[m]       = cash_end[m-1] + net_cash_flow[m]
```

Always cross-check this against the indirect method, extended to include the deferred-revenue term
that recurring-revenue billing creates:

```
net_cash_flow[m] ≈ net_income[m] + depreciation[m] + Δdeferred_revenue[m] - Δaccounts_receivable[m] - Δother_working_capital[m] - capex[m] + financing_flows[m]
```

If the two don't tie within a small tolerance, there's an untracked timing item — usually a
recognized-revenue line that doesn't have a matching billings/AR/deferred-revenue treatment, or a
vendor cost with an AP lag that wasn't modeled. Find it before shipping the file; don't average the
two numbers or quietly pick whichever one is more convenient.

## New revenue (NewBiz) — cash rules by billing structure

Forecast/new revenue gets the **same** billings → lag → cash treatment as existing clients; never
shortcut it to "cash = new MRR." Recognized MRR from new business smooths; the cash from it does
not, and the billing structure is the single biggest driver of near-term cash for a growing SaaS
business — decide that structure explicitly before modeling the cash. Two cases:

1. **Named future signing** (a specific deal you expect to close): model it as a roster entity with a
   `start` = the signing month, a `billing_frequency`, and an `avg_days_to_pay`. Monthly deals bill
   each active month; quarterly/annual deals bill the full period amount at the signing month and
   each period thereafter, collected after the lag. An annual deal signed in a plan month bills 12×
   that month and lands as one lag-shifted cash lump — not 1/12 per month.
2. **Unnamed NewBiz** (a bookings assumption, not a named client): choose the billing structure new
   business is expected to take (or a documented blend), apply a blended company-wide DSO for
   `avg_days_to_pay` (ask the user — don't default to 30), and run each month's new-bookings cohort
   through the same billings / deferred-revenue / AR roll-forwards as its own mini-entity.

New revenue is **plan-only**: start new entities in a plan month so actual-month cash (locked
history) never changes.

## What the Cash Inflow tab shows

Per recurring-revenue entity, per month: billing frequency, whether this month is a billing month,
the billed amount, `avg_days_to_pay` (and its source), the month cash is expected, and the running AR
balance. Add NewBiz cash inflow (not-yet-named future customers, using the blended DSO assumption)
and any named AR receivables or vendor prepayments as separate rows, same as the input schema
describes.
