# Data quality checks — run before generating any code

If a check fails, don't proceed and don't quietly adjust the number to make it pass. Show the user
the exact gap and ask them to explain or correct it. A model built on data that doesn't reconcile
will produce plausible-looking numbers that are wrong, which is worse than an obvious error.

## 1. P&L internal consistency

For every actual month:

```
net_income[m] == gross_profit[m] - opex[m] - depreciation[m] + non_op[m] - taxes[m]
```

Also check for gaps — any actual month with missing rows.

Note: this formula has no interest-expense line. If the company carries debt, ask whether interest
is folded into non-op or needs its own line — don't assume it's zero.

## 2. MRR cascade

```
total_mrr[m] == previously_signed_mrr[m] + newbiz_mrr[m] + upsell_mrr[m] + downsell_mrr[m] + churn_mrr[m]
```

This only holds if `downsell_mrr` and `churn_mrr` are negative deltas. Before running this check,
confirm the sign convention the source data actually uses (see SKILL.md §MRR cascade). If the data
comes in as positive magnitudes, negate at ingest, then run the check — don't flip the formula
instead, or the next person to touch the code will flip it back.

Also confirm `previously_signed_mrr[m] == total_mrr[m-1]` for every month, where month zero's
"previous" is `LAST_ACTUAL_MONTH`.

## 3. Cash balance reconciliation

```
cash_end[m] - cash_end[m-1] ≈ net_income[m] + depreciation[m] + Δdeferred_revenue[m] - Δaccounts_receivable[m] - Δother_working_capital[m] - capex[m] + financing_flows[m]
```

Flag anything outside the user's stated materiality threshold (ask what threshold matters to them —
don't hardcode $500 into the check; that number belongs to the user's judgment about what's worth
investigating, and it will vary by company size).

If the gap is roughly the size of monthly depreciation, that's a sign the formula being used
elsewhere in the sheet is a naive `cumsum(net_income)` missing the non-cash addback. If the gap
tracks with a customer's billing cadence instead (e.g. it's large in the month a quarterly or annual
invoice goes out), the deferred-revenue or AR term is missing — see
`direct-cash-flow-method.md`. Check the formula before concluding the source data is wrong.

## 3a. Billings and AR/deferred-revenue roll-forwards tie out

For every recurring-revenue entity:

```
billings[m] == recognized_revenue[m] + Δdeferred_revenue[m]
billings[m] == cash_collected[m] + Δaccounts_receivable[m]
```

And over any complete billing cycle for that entity (e.g. a full quarter for a quarterly biller),
`deferred_revenue` and `accounts_receivable` should return to their opening balance — if they don't,
either the billing schedule or the `avg_days_to_pay` lag is inconsistent with the cadence you've
modeled.

Also confirm every active recurring entity has an `avg_days_to_pay` value with a recorded source
(actual history / stated terms / blended assumption). A missing value defaulting silently to same-
month collection is the most common way this kind of model overstates near-term cash.

## 4. Revenue roster reconciles to booked MRR/ARR

Sum `entity.amount` normalized to monthly-equivalent (÷3 for quarterly, ÷12 for annual) across active
entities and compare to the company's stated current MRR/ARR. A gap usually means either an entity is
missing from the roster, or a churn/end date wasn't applied.

## 5. Payroll reconciles to P&L payroll lines

Sum loaded payroll cost (gross + employer tax burden for employees; invoiced amount for
contractors/agencies) grouped by `plLine`, and compare to the corresponding P&L OPEX/COGS labor
lines. If the P&L figures are gross-only (no employer tax loaded), the two won't tie — confirm which
convention is in use before flagging a discrepancy.

## 6. Software reconciles to P&L software lines

Sum recurring monthly software cost grouped by `plLine` (not by the display category — see SKILL.md
§Canonical category taxonomy) and compare to the corresponding P&L software sub-lines. If any
software row is missing a `plLine`, that's the bug to fix before this check means anything — an
unmapped row silently falls out of every downstream total.
