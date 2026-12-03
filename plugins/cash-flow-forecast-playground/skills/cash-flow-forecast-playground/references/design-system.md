# Design system — Notion-inspired

The default look for every playground this skill builds. Apply it unless the user hands you a
different design system. (Scenario B keeps the template's existing style — see `scenarios.md` — so
this reference governs Scenario A and C, and any "restyle it" request.)

It is still **minimal functional CSS first**: this file gives you a small, consistent token set and a
handful of component recipes, not a heavy framework. Structure and logic come first; this is the
polish pass, and it stays inside the one HTML file.

## Principles (from the brief)

1. **Minimalist, block-based.** Content sits in bounded blocks — cards, tables, callouts — on an
   open white canvas. No chrome for its own sake.
2. **Density without clutter.** Dense financial tables are the point; earn the density with generous
   line-height, hairline dividers, and muted secondary text rather than boxes-inside-boxes.
3. **Readability first.** Near-black text on white, `Inter` as the workhorse sans, a serif and a
   typewriter mono available for contrast.
4. **Bounded callout blocks** carry every piece of meta-information — assumptions, reconciliation
   warnings, the onboarding note, TODOs — as distinct-background "sticky notes," never as loose
   paragraphs.

## Non-negotiables (where design meets the skill's integrity rules)

- **One file, no build tooling, no required network font.** The palette below is plain CSS custom
  properties. Fonts use a system stack with `Inter` first (see Typography) — the file must still look
  right opened offline by double-click. Charting libs still lazy-load per tab (`SKILL.md`
  §Data structure).
- **Actual vs plan must stay visually distinct** (`antipatterns.md` #7). The cell-state styles below
  are not cosmetic — they are how a user tells locked history from an editable forecast at a glance.
  Don't collapse them into one look.
- **One color per category, everywhere** (`antipatterns.md` #10). The category→color map below is the
  single source of truth; a category wears the same tag color in the P&L, the tags, and the charts.

## Design tokens

Drop this `:root` block in once and reference the variables everywhere. This is the canonical copy —
`notion-design-preview.html` embeds the identical block.

```css
:root{
  /* Surfaces */
  --bg:#ffffff;                       /* page canvas */
  --bg-sidebar:#fbfbfa;               /* quick-actions rail / side panels */
  --bg-subtle:#f7f6f3;                /* formula-derived rows, grouped headers */
  --bg-actual:rgba(55,53,47,0.035);   /* locked actual-month cells */
  --hover:rgba(55,53,47,0.06);        /* row + editable-cell hover */
  --border:rgba(55,53,47,0.09);       /* hairline dividers */
  --border-strong:rgba(55,53,47,0.16);/* card + button outlines */

  /* Text — Notion's warm near-black */
  --text:#37352f;
  --text-muted:rgba(55,53,47,0.65);   /* labels, secondary */
  --text-faint:rgba(55,53,47,0.45);   /* placeholders, property icons */

  /* Semantic numbers */
  --pos:#187a5b;                      /* positive / income / gross profit */
  --neg:#c4554d;                      /* negative / expense / burn */
  --edit-bg:#eef5fc; --edit-line:#4a86c7; /* editable-cell tint + border */

  /* Notion tag palette — bg / text pairs */
  --tag-gray-bg:#e3e2e0;   --tag-gray-tx:#32302c;
  --tag-brown-bg:#eee0da;  --tag-brown-tx:#64473a;
  --tag-orange-bg:#fadec9; --tag-orange-tx:#663e13;
  --tag-yellow-bg:#fdecc8; --tag-yellow-tx:#402c1b;
  --tag-green-bg:#dbeddb;  --tag-green-tx:#1c3829;
  --tag-blue-bg:#d3e5ef;   --tag-blue-tx:#183347;
  --tag-purple-bg:#e8deee; --tag-purple-tx:#412454;
  --tag-pink-bg:#f5e0e9;   --tag-pink-tx:#4c2237;
  --tag-red-bg:#ffe2dd;    --tag-red-tx:#5d1715;

  /* Type */
  --font-sans:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;
  --font-serif:'Lyon-Text',Georgia,'Times New Roman',ui-serif,serif;
  --font-mono:'iA Writer Mono','SFMono-Regular',Menlo,Consolas,'Liberation Mono',monospace;

  /* Radii — Notion is barely-rounded */
  --r-pill:3px; --r:4px; --r-md:6px; --r-lg:8px;

  /* Elevation — nearly flat */
  --shadow-card:0 1px 2px rgba(15,15,15,0.04);
  --shadow-pop:0 4px 12px rgba(15,15,15,0.12);
}
body{ background:var(--bg); color:var(--text); font-family:var(--font-sans);
      font-size:14px; line-height:1.5; -webkit-font-smoothing:antialiased; }
```

## Typography

Three families, matching the brief:

- **Sans — `Inter`** is the default for everything: body, table cells, labels, values. Near-black
  (`--text`), never pure `#000`.
- **Serif — Georgia/Lyon** for the occasional editorial touch: a page title, a quote inside a
  callout. Use sparingly; it is contrast, not the workhorse.
- **Mono — typewriter** for **every figure** — table numbers, KPI values, anything you want to line
  up in a column. Pair with `font-variant-numeric: tabular-nums` so digits align.

Weights: 400 body, 500 labels/tabs/buttons, 600 KPI values and formula-derived rows. Sizes: 26px KPI
value, 14px body/cells, 12.5px table headers and tags, 12px card labels.

**Offline caveat:** ship the system stack above (Inter first, graceful fallback). Only add a
`<link>` to a web font when you know the file will be opened online, and say so to the user — don't
make an offline double-click depend on the network.

## Category → color map (single source of truth)

Every payroll line and software line already maps to one of the six P&L destinations
(`SKILL.md` §Canonical category taxonomy). Give each destination one tag color and reuse it in the
P&L rows, the category pills, and the chart series:

| P&L destination | Tag color |
|---|---|
| COGS — direct labor / delivery | `blue` |
| Sales OPEX | `green` |
| Marketing OPEX | `pink` |
| Outbound OPEX | `orange` |
| R&D OPEX | `purple` |
| G&A OPEX | `gray` (use `brown` for a second G&A sub-group if you need one) |

Revenue / MRR reads as positive (`--pos`), not a tag color. Churn / downsell deltas read as negative
(`--neg`).

## Component recipes

### KPI card (header stats — YTD Burn, EOY Cash, Break-even, last-month EBITDA)

White block, hairline outline, tiny muted label with an optional trend glyph, big mono value colored
by sign.

```css
.card{ background:var(--bg); border:1px solid var(--border-strong); border-radius:var(--r-lg);
       padding:16px 18px; box-shadow:var(--shadow-card); }
.card__label{ display:flex; justify-content:space-between; align-items:center;
              font-size:12px; font-weight:500; color:var(--text-muted); }
.card__value{ margin-top:6px; font-family:var(--font-mono); font-size:26px; font-weight:600;
              letter-spacing:-0.01em; }
.card__value.is-pos{ color:var(--pos); } .card__value.is-neg{ color:var(--neg); }
```

### Database table (P&L, Software, Payroll, MRR, Cash tabs)

Notion "database" look: muted property-icon headers, hairline row dividers, tabular-num figures
right-aligned, row hover only where rows are interactive.

```css
.table{ width:100%; border-collapse:collapse; font-size:14px; }
.table th{ text-align:left; padding:8px 12px; border-bottom:1px solid var(--border);
           font-size:12.5px; font-weight:500; color:var(--text-muted); white-space:nowrap; }
.table td{ padding:7px 12px; border-bottom:1px solid var(--border); }
.num{ font-family:var(--font-mono); font-variant-numeric:tabular-nums; text-align:right; }
.num.is-pos{ color:var(--pos); } .num.is-neg{ color:var(--neg); }
```

Numbers use the compact format from `SKILL.md` (`12.5k`, `1.1M`).

### Cell states — the important one

Three visually distinct states. Do not merge them.

```css
/* Actual month: locked history, muted, not clickable */
.cell--actual{ background:var(--bg-actual); color:var(--text-muted); cursor:default; }
/* Plan month, derived (shown, not directly editable): plain white */
.cell--plan{ background:var(--bg); }
/* Editable input cell: MUST look editable AT REST — input-like tint + inset border.
   Never a hover-only affordance; users can't discover what they can't see. */
.cell--edit{ cursor:text; background:var(--edit-bg); box-shadow:inset 0 0 0 1px var(--edit-line); }
.cell--edit:hover{ background:#e2eefb; }
.cell--edit:focus{ outline:none; background:#fff; box-shadow:inset 0 0 0 2px var(--edit-line); }
/* Formula-derived (Gross Profit, EBITDA, Net Income, Cash Balance): computed, never editable */
.cell--formula{ background:var(--bg-subtle); font-weight:600; color:var(--text); cursor:default; }
```

Distinguish four things, not three: **locked** actual, **derived** plan (white, read-only),
**editable** input (the blue input-like cells above), and **computed** subtotals. Put a one-line
legend near the KPI cards so the states are self-explanatory — and give the same input-like look to
any inline editable widget (e.g. an editable days-to-pay chip), so "what can I type in" is obvious
without hovering.

### Tag pill (categories, subcategories, status)

```css
.tag{ display:inline-block; padding:2px 8px; border-radius:var(--r-pill);
      font-size:12.5px; line-height:1.4; white-space:nowrap; }
.tag--blue  { background:var(--tag-blue-bg);   color:var(--tag-blue-tx);   }
.tag--green { background:var(--tag-green-bg);  color:var(--tag-green-tx);  }
.tag--pink  { background:var(--tag-pink-bg);   color:var(--tag-pink-tx);   }
.tag--orange{ background:var(--tag-orange-bg); color:var(--tag-orange-tx); }
.tag--purple{ background:var(--tag-purple-bg); color:var(--tag-purple-tx); }
.tag--gray  { background:var(--tag-gray-bg);   color:var(--tag-gray-tx);   }
/* …brown / yellow / red follow the same pattern */
```

### Callout block (assumptions, warnings, onboarding, TODO)

The brief's "bounded text areas with distinct background colors" — every piece of meta-information
lives in one of these, with a leading icon.

```css
.callout{ display:flex; gap:10px; padding:14px 16px; border-radius:var(--r-md);
          background:var(--bg-subtle); border:1px solid var(--border);
          font-size:14px; line-height:1.5; }
.callout__icon{ flex:0 0 auto; font-size:16px; }
.callout--info   { background:var(--bg-subtle);     border-color:var(--border); }
.callout--warn   { background:var(--tag-yellow-bg); border-color:transparent; color:var(--tag-yellow-tx); }
.callout--danger { background:var(--tag-red-bg);    border-color:transparent; color:var(--tag-red-tx); }
.callout--success{ background:var(--tag-green-bg);  border-color:transparent; color:var(--tag-green-tx); }
```

Suggested mapping: assumptions → `info` (📝), reconciliation break / "doesn't tie" → `danger` (⚠️),
"promoted to actual" / passed checks → `success` (✅), onboarding note → `info` (👋).

### Tabs (the six views)

Underline tabs, Notion "views" style. Rendered from `PLAN_MONTHS`/tab config, never hardcoded.

```css
.tabbar{ display:flex; gap:2px; border-bottom:1px solid var(--border); }
.tab{ padding:8px 12px; font-size:14px; font-weight:500; color:var(--text-muted);
      border-bottom:2px solid transparent; cursor:pointer; }
.tab:hover{ background:var(--hover); }
.tab.is-active{ color:var(--text); border-bottom-color:var(--text); }
```

### Buttons / quick actions

Subtle bordered blocks with a leading `+`/icon — "New scenario," "Export JSON," "Add project."

```css
.btn{ display:inline-flex; align-items:center; gap:6px; padding:5px 10px; font-size:14px;
      color:var(--text-muted); background:var(--bg); border:1px solid var(--border-strong);
      border-radius:var(--r-md); cursor:pointer; }
.btn:hover{ background:var(--hover); color:var(--text); }
```

### Collapsible subtotal groups

Reuse `--bg-subtle` for the group header row and a ▸/▾ disclosure glyph; children indent 16px. Keeps
dense tables scannable without adding borders.

## Charts

Feed the chart the **same tag palette** as categorical colors so a slice/line matches its tag. Keep
axes and gridlines at `--border`, labels at `--text-muted`, no heavy backgrounds. Lazy-load the chart
lib only when its tab opens (`SKILL.md` §Data structure).

## Dark mode (optional)

Light is canonical and matches the reference screenshots. If the user wants dark, override the
surface + text tokens under `[data-theme="dark"]` (`--bg:#191919; --bg-subtle:#202020;
--text:rgba(255,255,255,0.9); --border:rgba(255,255,255,0.11)`) and lift the tag palette to Notion's
dark variants. Don't ship dark unless asked — it doubles the QA surface.

## Done when

- Actual, plan, and formula cells are distinguishable at a glance without reading a legend.
- Editable cells are recognizable **without hovering** (input-like tint + border), and so is every
  inline editable widget.
- Subtotal / total / cascade rows span all leading label columns (`colspan`), so their values line
  up under the right months.
- Every category wears its mapped color in the table, its tag, and the chart — no mismatches.
- All assumptions / warnings / TODO / onboarding text sits in callout blocks, not loose prose.
- The file still opens offline by double-click and looks right with the system font fallback.
- No color, radius, or font is hardcoded outside the `:root` block.
