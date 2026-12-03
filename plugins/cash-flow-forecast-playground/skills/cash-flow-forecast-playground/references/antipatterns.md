# Antipatterns

1. Don't calculate anything until the input data has been confirmed by the user.
2. Don't invent numbers when data is missing — ask a clarifying question instead.
3. No React/Vue/Angular/Vite/build tooling — vanilla JS in one HTML file only.
4. Don't compute `cash_balance` as a naive `cumsum(net_income)` — account for depreciation add-back,
   and AR/AP timing if a Cash Inflow tab is in scope. (Scenario C's documented, user-confirmed
   exception in `scenarios.md` is the one deliberate carve-out — everywhere else, treat this pattern
   as a bug.)
5. Don't hardcode specific months anywhere in application logic — every boundary reference is a
   function of `ACTUAL_MONTHS` / `PLAN_MONTHS`. Testable: promoting a month later should require only
   a data change, never a code patch.
6. After making code changes, read the file back from disk and grep for the exact patterns you meant
   to change — don't trust an intermediate summary of what you think you wrote.
7. Don't visually merge actual and plan months — actual is always read-only and visually distinct.
8. Don't add external CSS/JS dependencies without a clear need — keep everything in one file.
9. Don't add login/auth unless asked — this is an internal tool.
10. Don't let two different parts of the code encode the same business rule two different ways (e.g.
    the MRR sign convention, or the category-to-P&L-line mapping) — pick one place, one convention,
    and have everything else reference it.
11. Don't equate revenue-recognition timing with cash timing for anything billed quarterly or
    annually — recognized revenue, billings, and cash collected are three different monthly series
    for a business with that billing mix. See `direct-cash-flow-method.md`.
12. Don't default a customer's `avg_days_to_pay` to 30 (or any other number) without asking. Use
    actual payment history if it exists — a customer who always pays on day 50 pays on day 50,
    regardless of what the contract says.
13. Don't shortcut new/forecast revenue to "cash = new MRR." New bookings get the same
    billings → days-to-pay → cash treatment as existing clients: a named signing is a roster entity
    starting in a plan month; unnamed NewBiz is a bookings assumption with a chosen billing structure
    and a blended DSO. An annual deal's cash lands as one lag-shifted lump, not 1/12 per month. See
    `direct-cash-flow-method.md` §New revenue.
14. Don't let a subtotal/total/cascade row omit `colspan` on its label cell. If a table has N leading
    label columns, a subtotal row's label needs `colspan="N"` — otherwise its month values shift left
    and the last months fall off the table. (Real regression: an MRR cascade with a 1-column label
    against a 3-column header made every total look mis-dated.)
15. Don't gate editability on hover. An editable cell must look editable at rest (input-like tint and
    inset border) — a hover-only affordance is undiscoverable. See `design-system.md` §Cell states.
16. Don't let a value's stored sign and its displayed sign disagree. Store expenses as positive
    magnitudes and negate only at display; make edit handlers take `Math.abs` so a user who types the
    minus they see doesn't double-flip the cost to a positive. (Real regression: an expense cell
    showed `-$20k`, the user typed `-20k`, and it rendered `+$20k`.) One convention, applied at the
    boundary.
17. Keep manual overrides and global-assumption edits scoped to plan months. If an override or an
    assumption change (employer-tax %, a rate) silently rewrites an actual month, "actuals are locked"
    is broken. Branch on `inPlan(m)` at the point the value is resolved, not in the UI.
