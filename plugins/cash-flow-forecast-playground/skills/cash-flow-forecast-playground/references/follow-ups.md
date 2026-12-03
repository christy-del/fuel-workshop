# Follow-up requests on an existing playground

## Promote a month from forecast → actual

If the original build followed the boundary-logic rule in SKILL.md, this is a pure data change.

1. Move the month between the constants — add it to `ACTUAL_MONTHS`, remove it from `PLAN_MONTHS`.
2. Add the actual figures: `RAW_DATA.pl.[key].[month]` and `BASELINE.pl.[key].[month]` for every P&L
   line, plus the actual ending cash balance for that month.
3. Lock the month against recomputation: for every key in `BASELINE.pl`, set
   `BASELINE.plOverride[key].[month] = true` so `applyProjectsToPL` / `applyPayrollToPL` / any
   recompute pass doesn't overwrite the actuals.

Do not touch: hardcoded prev-month references, header colspan literals, subtitle text, static column
headers, cash trajectory logic, start-cash anchor code. If any of those need a patch to make the
promotion work, that's a bug in the original build — go fix the code, don't add a manual patch step
to this workflow.

**Verify:**
- Read the file back from disk and confirm the edits are actually present
- The promoted month should render read-only; subtitles, colspans, and column headers should update
  automatically from the new `ACTUAL_MONTHS`/`PLAN_MONTHS` values with no other code changes
- `grep` the file for the promoted month's name as a string literal outside `RAW_DATA` / `BASELINE` /
  the months arrays — zero hits

Re-run the checks in `data-quality-checks.md` against the newly-actual month before calling it done.

## Add a new saved scenario

Build it as a JSON snapshot the user pastes through "Save scenario as...":

- Base: current baseline
- `plOverride` changes for the specific months/keys the scenario touches
- Payroll changes (delay, reduction), software toggles, project/client churn or downsell simulations

Don't hand-modify `BASELINE` directly for a hypothetical scenario — that's what the saved-scenario
mechanism exists for. Ask the user for the specific change (e.g. "cut Marketing 30% from July, delay
the two planned hires by a quarter") and translate that into the override structure.

## KPI dashboard from an existing playground's export

A separate, read-only, standalone HTML built from the playground's JSON export — not the editable
tool itself. Include an executive summary (3–5 KPIs), trend charts (MRR, EBITDA, cash), a top-5
expense drivers list, top-5 revenue clients, and cohort/segment analysis if client-level data
supports it. This is export-friendly and not editable; keep visual design as a separate pass unless
the user gives you a design system up front.
