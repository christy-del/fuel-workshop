---
name: cash-flow-forecast-playground
description: Build a single-file HTML financial playground (P&L, Software, Payroll, Active MRR, Cash Inflow, Cash Flow tabs) from a company's historical P&L, payroll, software, and revenue roster. Models cash on a direct-method basis for recurring-revenue (SaaS) and service businesses — per-customer billing frequency (monthly/quarterly/annual), accounts receivable, and average days-to-pay drive when cash lands, not just when revenue is recognized. Use for an interactive/editable financial model, a "playground" to test scenarios, a cash flow forecast with AR/collection timing, promoting a forecast month to actual, adding a saved scenario, or a KPI dashboard from exported JSON. Trigger on "model I can play with," "toggle clients on/off," "when will the cash actually hit," "customers pay on different schedules." Not a static comps/DCF/LBO workbook — a standalone browser tool.
---

# Cash flow forecast playground

You build one self-contained `index.html` (vanilla JS, no bundler, no npm, no build step) that a
finance team can open by double-clicking. It shows a company's actual + forecast monthly P&L,
payroll, software spend, recurring revenue (MRR), and cash trajectory, with every plan month
editable in the browser. Actual months are locked, read-only history.

This is a financial tool before it is a coding task. A bug here doesn't just break a UI — it makes
someone misjudge runway or a break-even date. Move slowly through data validation before you write a
single line of the file.

## Order of operations — do not skip ahead

1. **Confirm scope.** Which build mode does the user need — from scratch, adapting an existing
   template, or a lighter P&L-only version? See `references/scenarios.md` for the three modes and
   what changes in each.
2. **Collect input data** in the structure described in `references/input-data-schema.md`. If the
   user hasn't provided something the schema needs (a payroll roster, a churn assumption, an anchor
   cash balance), ask for it. Do not invent a number to fill a gap — a placeholder number in a
   financial model is worse than a visible blank, because it looks authoritative.
3. **Run every check in `references/data-quality-checks.md`** against the data before generating any
   code. If a check fails — an MRR cascade that doesn't tie, a month where cash moved more than net
   income explains — say exactly what doesn't reconcile and ask the user to resolve it or confirm
   it's expected (e.g. "yes, we drew $50k on the credit line in March, that's the gap"). Silently
   proceeding past a reconciliation failure is how a playground quietly becomes untrustworthy.
4. **Only once the data is confirmed**, generate `index.html`.
5. **Verify your own output** — see "Before you hand it over" below. Don't assume the file is correct
   because you followed the recipe; grep it and read it back.

## The architecture rule everything else depends on

The actual/forecast boundary is defined by two arrays, nothing else:

```js
const ACTUAL_MONTHS = ['jan','feb','mar','apr','may'];   // read-only, from real data
const PLAN_MONTHS   = ['jun','jul','aug','sep','oct','nov','dec']; // editable, forecast
const LAST_ACTUAL_MONTH = ACTUAL_MONTHS[ACTUAL_MONTHS.length - 1]; // derive once, reuse everywhere
```

Every other piece of the app — read-only checks, "previous month" lookups, cash trajectory
iteration, column headers, colspans, subtitle text — must be a *pure function* of these two arrays
and `MONTH_LABELS`. **No month name may appear as a string literal anywhere in application logic**
(literals inside the data payloads themselves are fine — `RAW_DATA.pl.revenue.mar = 41000` is data,
not logic).

Concretely, this means:

- Read-only check for a cell: `ACTUAL_MONTHS.includes(m)` — never `m === 'jan' || m === 'feb'`
- "Previous month" for the first plan month is `LAST_ACTUAL_MONTH` — never a literal like `'may'`
- Cash trajectory: iterate `ACTUAL_MONTHS` to seed balances from data, set
  `balance[LAST_ACTUAL_MONTH] = startCash`, then iterate `PLAN_MONTHS` to accumulate forward. Never
  hand-write `balance.jun = ...; balance.jul = ...`
- Cash Inflow columns: rendered by `PLAN_MONTHS.forEach(...)` inside the HTML-generation function,
  never a static `<th>Jun</th>` in markup
- Subtitle text ("Jan–May actual · Jun–Dec plan") built from
  `MONTH_LABELS[ACTUAL_MONTHS[0]]`, `MONTH_LABELS[LAST_ACTUAL_MONTH]`,
  `MONTH_LABELS[PLAN_MONTHS[0]]`, `MONTH_LABELS[PLAN_MONTHS.at(-1)]`
- Header colspans: `colspan="${ACTUAL_MONTHS.length}"`, never a numeric literal
- The start-cash input writes to `pl.cash_balance[LAST_ACTUAL_MONTH]`; every KPI reads from that same
  key

**Testable definition:** promoting a month from forecast to actual must be achievable by editing only
`ACTUAL_MONTHS` / `PLAN_MONTHS` and the data payload. If that requires touching any other line of
code, the architecture has a leak — fix the code, not the workflow. `references/follow-ups.md` has
the exact promotion procedure and a grep command that proves the rule held.

## Canonical category taxonomy — decide this before coding

The source prompt this skill is based on had three *different* category lists in play (P&L OPEX
functions, payroll departments, software categories) that don't line up one-to-one, plus a
reconciliation check that only summed some of them. That's a real bug pattern: if payroll,
software, and P&L each use their own vocabulary, reconciliation checks silently drop money into a
bucket nobody sums.

Fix it once, up front, with a single mapping table you build from the user's data — every payroll
line and every software line must map to exactly one of these six P&L destinations:

| P&L destination | What lands here |
|---|---|
| COGS — direct labor / delivery | Project/delivery team salaries, subcontractors, direct client-facing software |
| Sales OPEX | Sales salaries, sales software, sales commissions/tools |
| Marketing OPEX | Marketing salaries, marketing/advertising software |
| Outbound OPEX | Outbound/SDR salaries, outbound tooling |
| R&D OPEX | Engineering/product salaries, dev tooling |
| G&A OPEX | Everything else: Finance/FP&A, Recruitment, Ops, G&A staff, general software |

If the user's software list uses richer categories (FP&A, Recruitment, Product & COGS, Ops, Finance
— as in `references/input-data-schema.md` §5), keep those as display tags for the Software tab, but
require each one to also carry a `plLine` field pointing at one of the six destinations above. The
reconciliation check in `references/data-quality-checks.md` sums by `plLine`, not by the display
category — that's what makes the check actually close.

## MRR cascade — sign convention

`total_mrr[m] = previously_signed_mrr[m] + newbiz_mrr[m] + upsell_mrr[m] + downsell_mrr[m] + churn_mrr[m]`
is only a valid sum if `downsell_mrr` and `churn_mrr` are **negative** deltas and `newbiz_mrr` /
`upsell_mrr` are positive. Confirm this with the user before ingesting their data — if their source
export gives churn as a positive magnitude (e.g. "churned $3,200"), negate it on the way in, once, at
the data-loading boundary. Don't scatter `- churn` vs `+ churn` across different parts of the code;
pick the negative-delta convention everywhere and the cascade is always a plain sum.

Also confirm: `previously_signed_mrr[m]` should equal `total_mrr[m-1]` (the prior month's ending
MRR) for every month, including the first plan month, where "prior month" is `LAST_ACTUAL_MONTH`.

One subtlety that's easy to miss: for actual months, `previously_signed_mrr` should be read straight
from the source data, the same as every other actual-month field — don't derive it via the cascade
formula for months that already have a real recorded value. The cascade derivation only kicks in
from the first plan month onward, where there's no source value to read.

## Cash trajectory — build it with the direct method

Do not compute `cash_balance` as a simple running sum of net income. Net income already has
depreciation subtracted out, but depreciation is non-cash — so a pure `cumsum(net_income)` will
under-state cash by the depreciation amount every month, and for any business with recurring revenue
it also misses the much bigger gap: the timing difference between when revenue is *recognized*, when
it's *billed*, and when it's actually *collected*.

For any business with recurring revenue (SaaS subscriptions, retainers) or milestone billing, build
the Cash Inflow / Cash Flow tabs on the **direct method** — forecast cash the way it actually
arrives (billing amount, by billing date and frequency, collected after each customer's typical
payment lag) rather than backing into it from net income. `references/direct-cash-flow-method.md`
has the full mechanics: billings vs. recognized revenue, deferred revenue, accounts receivable and
days-to-pay, and the cross-check formula against the indirect method. Read it before building the
Cash Inflow tab — this is the part of the tool most likely to look plausible and be wrong if rushed.

The short version:

```
cash_end[m] = cash_end[m-1]
            + cash_collected_from_customers[m]   // billings, lagged by each customer's avg_days_to_pay
            + other_cash_in[m]
            - cash_paid_to_vendors_and_payroll[m]
            - capex[m]
            + financing_flows[m]
```

Cross-check every month against the indirect method extended for recurring-revenue billing:
`net_income[m] + depreciation[m] + Δdeferred_revenue[m] - Δaccounts_receivable[m] - Δother_working_capital[m] - capex[m] + financing_flows[m]`.
The two must tie. If they don't, there's an untracked billing/AR/deferred-revenue item — go find it,
don't paper over the gap.

If the build is **Scenario C** (P&L-only, no Cash Inflow tab — see `references/scenarios.md`) and the
business genuinely has no material recurring-revenue billing lag (e.g. a retainer business billed and
paid monthly with no meaningful AR), you're allowed to drop straight to
`cash_end[m-1] + net_income[m] + depreciation[m]`, but say so out loud to the user first and get
their confirmation — don't assume it silently. Still add back depreciation even in the simplified
version; skipping that isn't a scope simplification, it's a formula error.

## Data structure & tabs

- Tabs: P&L Playground · Software · Payroll · Active MRR · Cash Inflow · Cash Flow (drop the last
  three for Scenario C — see `references/scenarios.md`)
- Cash Inflow tab is where the direct-method mechanics live: billing frequency, days-to-pay, and the
  resulting AR balance per customer (see `references/direct-cash-flow-method.md`) — this is what
  actually drives the numbers in the Cash Flow tab, not a cosmetic breakdown
- Header KPIs: YTD Burn (sum of net_income over `ACTUAL_MONTHS` — label it "burn" but it's really
  cumulative net income; if the user wants strict burn, sum only negative months and say so),
  EOY Cash (ending balance of `PLAN_MONTHS.at(-1)`), Break-even Month (first month, actual or plan,
  with EBITDA >= 0 — note out loud that this is an EBITDA break-even, not a cash break-even; a
  company can hit one before the other), Last-forecast-month EBITDA
- Lazy-load any chart library only when its tab is opened, not on scroll
- Actual months: read-only. Plan months: click-to-edit. Formula-derived rows (Gross Profit, EBITDA,
  Net Income, Cash Balance) are always computed, never directly editable, and visually distinct from
  manual-override cells
- Collapse/expand for subtotal groups
- Compact number formatting for dense tables ($167.5k, $2.1M)
- Interface language: English by default, or whatever the user specifies
- Fiscal month convention: calendar months for P&L, unless the user has a billing offset (e.g.
  7th–6th) for Cash Inflow — if so, ask for the cutoff day as a variable, never hardcode which
  calendar month a payment date rolls into
- Styling: apply the Notion-inspired design system in `references/design-system.md` by default — it's
  the standard look for playgrounds this skill builds (design tokens, tag palette, KPI cards,
  database-style tables, callout blocks for assumptions/warnings/TODO, and the actual/plan/formula
  cell states that keep locked history visually distinct from an editable forecast, per antipattern
  #7). Structure and logic still come first; styling is a separate pass, it stays inside the one file,
  and it must not depend on a network font (system stack with `Inter` first). Exceptions: if the user
  hands you their own design system, use theirs instead; Scenario B keeps the template's existing
  style unless asked to restyle.

## Before you hand it over

1. Read the generated file back from disk — don't trust your own summary of what you wrote.
2. `grep` the file for each actual/plan month name as a string literal outside the data payloads
   (`RAW_DATA`, `BASELINE`, the `MONTH_LABELS`/`ACTUAL_MONTHS`/`PLAN_MONTHS` definitions themselves).
   Zero hits, or you have a hardcoded boundary leak.
3. Confirm the deliverables in `references/scenarios.md` §Deliverables are all present: the file
   itself, a data map (input CSV/table fields → `RAW_DATA`/`BASELINE`/`projects`/`software`/`payroll`
   keys), the list of assumptions you made, a TODO list of things the user needs to add manually, and
   a short onboarding note for a colleague on how to use it without breaking it.
4. Re-run the checks in `references/data-quality-checks.md` against what actually got baked into
   `BASELINE`/`RAW_DATA` — not just the raw input — to make sure nothing drifted during transcription.
5. Design check (if you applied `references/design-system.md`): actual, plan, and formula cells are
   distinguishable at a glance; every category wears its mapped color in the table, its tag, and the
   chart; assumptions / warnings / TODO / onboarding all sit in callout blocks; and no color, radius,
   or font is hardcoded outside the `:root` token block.

## Antipatterns — read before writing code

`references/antipatterns.md` has the full list (no React/Vue/build tooling, no guessing missing
numbers, no naive cash cumsum, no hardcoded months, no merging actual/plan visually, no external
dependencies beyond what's needed). Skim it now if this is your first time building one of these.

## Follow-up requests on an existing playground

Once a playground exists, the user will come back with three kinds of asks — promoting a closed
month from forecast to actual, adding a new saved scenario, or building a read-only KPI dashboard on
top of an exported JSON snapshot. `references/follow-ups.md` has the exact procedure and verification
step for each. The month-promotion workflow is the one that proves whether you actually followed the
boundary-logic rule above — if it requires patching code instead of just editing data, go fix the
original file.
