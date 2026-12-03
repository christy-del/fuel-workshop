# Cash Flow Forecast Playground — Claude skill

This package contains a Claude **skill** that turns a company's financials into an interactive,
single-file cash-flow model you open in a browser. Install it once, then ask Claude to build or
update a playground from your numbers.

## What's in this zip

- `cash-flow-forecast-playground/` — **the skill** (this is the part you install): `SKILL.md` plus a
  `references/` folder with the design system, cash-flow method, data-quality checks, input schema,
  scenarios, follow-ups, and antipatterns.
- `example/northwind-cash-flow-playground.html` — a **sample output** so you can see what the skill
  produces. Just double-click to open it in any browser (no install, works offline).
- `README.md` — this file.

## Setup

**Option A — one-click (easiest).** If you also have the `cash-flow-forecast-playground.skill` file,
open it in Claude and click **Save skill**. Done.

**Option B — manual, from this zip:**

1. Unzip the archive.
2. Put the `cash-flow-forecast-playground/` folder where Claude looks for skills:
   - **Claude desktop / Cowork:** open **Settings → Capabilities** and add/import the skill.
   - **Claude Code:** copy the folder into a skills directory — `~/.claude/skills/cash-flow-forecast-playground/`
     for all projects, or `<your-project>/.claude/skills/cash-flow-forecast-playground/` for one project.
3. **Keep the structure intact:** `SKILL.md` must sit at the folder root with `references/` next to it.
4. Restart / reload Claude so it picks up the new skill.

## How to use it

Ask Claude something like:

> "Build me a cash-flow playground from these numbers"

and attach or paste your history — P&L, payroll roster, software spend, and your customer roster
(with each customer's billing frequency and average days-to-pay). The skill will confirm scope, run
its data-quality checks, and produce a single `index.html` you open in a browser. From there you can
edit any forecast month, toggle clients/software/hires, add new revenue, save scenarios, and export a
snapshot.

You can also come back later and ask it to promote a closed month to actual, add a saved scenario, or
build a read-only KPI dashboard from an exported snapshot.

## Requirements

- Nothing to run the **output** — it's one self-contained HTML file that opens by double-click in any
  modern browser, offline.
- To **build/edit** a playground you need Claude with skills enabled (Claude desktop/Cowork or Claude
  Code).

## What makes it different

It models cash the way it actually arrives — by each customer's billing frequency and real
days-to-pay — so recognized revenue, billings, and cash collected are tracked as three separate
timelines. It won't invent missing numbers, and it reconciles the P&L, the MRR waterfall, and cash
before it builds anything.
