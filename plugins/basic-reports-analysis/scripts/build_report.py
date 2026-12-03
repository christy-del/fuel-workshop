#!/usr/bin/env python3
"""Render the final HTML report from the JSON files in 02_working. The template is FIXED:
same sections, same order, same formulas every month. Only the numbers and the
model-written explanations (already QA-checked) change.

Usage: python3 build_report.py <company_folder> <YYYY-MM>
Writes 03_outputs/<period>/<Company>_Analysis_<period>.html
Refuses to build if intake is blocked or QA has not passed (unless --draft).
"""
import html, json, os, sys
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fin_io import Workspace, short, load_json, learned_rules

ws_dir, period = sys.argv[1], sys.argv[2]
DRAFT = "--draft" in sys.argv
W = Workspace(ws_dir, period)
J = lambda f: json.load(open(os.path.join(W.work, f)))
I, M, D, N, Q = J("01_intake_checks.json"), J("02_metrics.json"), J("03_gl_drill.json"), J("04_insights.json"), J("05_qa_report.json")
if I["blocked"] and not DRAFT:
    sys.exit("REFUSED: intake is blocked - fix inputs first")
if Q["status"] != "PASS" and not DRAFT:
    sys.exit("REFUSED: QA has not passed - fix 04_insights.json and re-run qa_checks.py (or build with --draft)")

e = html.escape
meta, K, C, A, R, CU = M["meta"], M["kpis"], M["cash"], M["ar_ap"], M["ratios"], M["customers"]
NORM = Q["normalization"]
FB = load_json(os.path.join(W.work, "06_cfo_feedback.json"))   # present after CFO sign-off
RULES = learned_rules(W.ctx)
months, labels = meta["months"], meta["month_labels"]
cur = period


def money(v, k=False):
    if v is None:
        return "n/a"
    s = "-" if v < 0 else ""
    v = abs(v)
    if k:
        return f"{s}${v / 1000:,.1f}K" if v < 1e6 else f"{s}${v / 1e6:,.2f}M"
    return f"{s}${v:,.0f}"


def pc(v, sign=False):
    return "n/a" if v is None else (f"{v:+.2f}%" if sign else f"{v:.2f}%")


BAND = {"Healthy": ("#2BBC62", "Healthy"), "Watch": ("#864DFE", "Watch"), "At Risk": ("#EC4862", "At Risk"),
        "n/a": ("#9CA3AF", "n/a")}
CLS = {"recurring": "#11B3E7", "variable": "#46BDC6", "one_time": "#864DFE", "temporary": "#864DFE", "timing": "#9CA3AF",
       "error": "#EC4862"}


def chip(text, color):
    return f'<span class="chip" style="background:{color}22;color:{color};border:1px solid {color}55">{e(text)}</span>'


def bchip(b):
    c, t = BAND.get(b, BAND["n/a"])
    return chip(t, c)


def card(label, value, sub="", color="#11B3E7", subvalue=""):
    return (f'<div class="kpi-card"><div class="kpi-accent" style="background:{color}"></div><div class="kpi-label">{e(label)}</div>'
            f'<div class="kpi-value numeric">{value}</div>' + (f'<div class="kpi-subvalue numeric">{subvalue}</div>' if subvalue else "")
            + f'<div class="kpi-sub">{sub}</div></div>')


def bcol(b):
    return BAND.get(b, BAND["n/a"])[0]


def bars(title, subtitle, series, fmt, color="#11B3E7", ref=None, ref_label="", h=230, pair=None, pair_color="#46BDC6", legend=None):
    """Simple SVG bar chart; current month in black. pair = second series side-by-side."""
    W_, top, bottom = 740, 46, 26
    vals = [series[m] for m in months] + ([pair[m] for m in months] if pair else []) + ([ref] if ref is not None else [])
    vmax, vmin = max(max(vals), 0), min(min(vals), 0)
    span = (vmax - vmin) or 1
    plot_h = h - top - bottom
    y0 = top + plot_h * vmax / span
    n = len(months)
    slot = (W_ - 24) / n
    out = [f'<svg viewBox="0 0 {W_} {h}" xmlns="http://www.w3.org/2000/svg" class="chart">',
           f'<text x="0" y="16" class="ct">{e(title)}</text><text x="0" y="31" class="cs">{e(subtitle)}</text>',
           f'<line x1="12" y1="{y0:.1f}" x2="{W_ - 12}" y2="{y0:.1f}" stroke="#E5E7EB"/>']
    if ref is not None:
        yr = top + plot_h * (vmax - ref) / span
        out.append(f'<line x1="12" y1="{yr:.1f}" x2="{W_ - 12}" y2="{yr:.1f}" stroke="#2BBC62" stroke-dasharray="4,3"/>'
                   f'<text x="{W_ - 12}" y="{yr - 4:.1f}" class="cs" text-anchor="end" fill="#2BBC62">{e(ref_label)}</text>')
    for j, m in enumerate(months):
        x = 12 + j * slot
        groups = [(series[m], color)] + ([(pair[m], pair_color)] if pair else [])
        bw = slot * (0.62 if not pair else 0.36)
        for g, (v, col) in enumerate(groups):
            bx = x + slot * 0.19 + g * bw if not pair else x + slot * 0.12 + g * (bw + 2)
            yv = top + plot_h * (vmax - v) / span
            y, hh = (yv, y0 - yv) if v >= 0 else (y0, yv - y0)
            c = "#0A0A0A" if m == cur else col
            out.append(f'<rect x="{bx:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{max(hh, 0.5):.1f}" fill="{c}" rx="2" opacity="{1 if m == cur else 0.85}"/>')
            ty = y - 4 if v >= 0 else y + hh + 10
            out.append(f'<text x="{bx + bw / 2:.1f}" y="{ty:.1f}" class="cv" text-anchor="middle"{" font-weight=\"700\"" if m == cur else ""}>{e(fmt(v))}</text>')
        if j in (0, n // 2, n - 1):
            out.append(f'<text x="{x + slot / 2:.1f}" y="{h - 8}" class="cs" text-anchor="middle">{labels[j]}</text>')
    if legend:
        lx = W_ - 230
        for t, col in legend:
            out.append(f'<circle cx="{lx}" cy="12" r="4" fill="{col}"/><text x="{lx + 8}" y="15" class="cs">{e(t)}</text>')
            lx += 110
    out.append("</svg>")
    return "".join(out)


# ------------------------------------------------------------------ sections
plt = {r["line"]: r for r in M["pl_table"]}
LE = N.get("line_explanations", {})
gm_col = bcol(K["gross_margin_band"])
r40 = K.get("rule_of_40")
n_warn = I["summary"]["warnings"]
open_items = [c for c in I["checks"] if c["status"] in ("warn", "fail")]
skipped = [c for c in I["checks"] if c["status"] == "skip"]

SO_MAP = {"approved": ("#2BBC62", "APPROVED"), "approved_with_changes": ("#864DFE", "APPROVED*"), "rejected": ("#EC4862", "REJECTED")}
if FB:
    so_col, so_txt = SO_MAP.get(FB.get("signoff"), ("#864DFE", "IN REVIEW"))
    so_sub = f"{e(FB.get('reviewer', 'CFO'))} · {e(FB.get('reviewed_at', ''))} · {sum(1 for d in FB.get('drivers', []) if d.get('verdict') != 'correct')} drivers corrected, {len(FB.get('missed', []))} missed items logged"
else:
    so_col, so_txt, so_sub = "#864DFE", "PENDING", "awaiting CFO review — feedback feeds next month's run"
trust = f"""
<section class="trust">
  <div class="t-item"><div class="t-h">Inputs (intake)</div><div class="t-v" style="color:{'#2BBC62' if not I['blocked'] else '#EC4862'}">{'OK' if not I['blocked'] else 'BLOCKED'}</div>
    <div class="t-s">{I['summary']['passed']} checks passed · {n_warn} warnings · {I['summary']['failed']} failed{(' · ' + str(len(skipped)) + ' skipped (file not provided)') if skipped else ''}</div></div>
  <div class="t-item"><div class="t-h">Explanations (QA)</div><div class="t-v" style="color:{'#2BBC62' if Q['status'] == 'PASS' else '#EC4862'}">{Q['status']}</div>
    <div class="t-s">{sum(c['status'] == 'pass' for c in Q['checks'])}/{len(Q['checks'])} checks · every number traced to source</div></div>
  <div class="t-item"><div class="t-h">Intake warnings to act on</div><div class="t-v" style="color:{'#864DFE' if open_items else '#2BBC62'}">{len(open_items)}</div>
    <div class="t-s">{'; '.join(e(c['check'].split('(')[0].strip()) for c in open_items) or 'none'}</div></div>
  <div class="t-item"><div class="t-h">CFO sign-off</div><div class="t-v" style="color:{so_col}">{so_txt}</div>
    <div class="t-s">{so_sub}</div></div>
  <div class="t-item"><div class="t-h">Context &amp; learned rules</div><div class="t-v" style="font-size:15px">{e(meta['archetype'].upper())} · materiality {meta['materiality']['mom_pct']}% &amp; ${meta['materiality']['mom_abs']:,}</div>
    <div class="t-s">{len(RULES)} CFO-approved rules · {len(Q.get('learned_rules_applied', []))} applied this period · thresholds from 00_context, not the model</div></div>
</section>"""

kpi = f"""
<section class="section-card"><h2 class="block-title">Key metrics &amp; financial health</h2>
<div class="kpi-group-label">P&amp;L</div><div class="kpi-row">
{card('Revenue', money(K['revenue'], True), f"MoM {pc(K['revenue_mom_pct'], True)} · YoY {pc(K['revenue_yoy_pct'], True)}", '#11B3E7')}
{card('Gross margin', pc(K['gross_margin_pct']), f"{bchip(K['gross_margin_band'])} June {pc(K['gross_margin_prev_pct'])}", gm_col)}
{card('EBITDA (reported)', f"{money(K['ebitda'], True)} ({pc(K['ebitda_margin_pct'])})", f"{bchip(K['ebitda_margin_band'])} June {pc(K['ebitda_margin_prev_pct'])}", bcol(K['ebitda_margin_band']))}
{card('EBITDA (normalised)', f"{money(NORM['normalized_ebitda'], True)} ({pc(NORM['normalized_margin_pct'])})", f"excl. {money(NORM['adjustments'])} one-time / temporary / error", '#2BBC62')}
{card('Net income', f"{money(K['net_income'], True)} ({pc(K['net_margin_pct'])})", f"trailing 6-mo avg {money(K['net_income_trailing6_avg'], True)}", '#864DFE')}
</div>
<div class="kpi-group-label">Cash</div><div class="kpi-row">
{card('Cash balance', money(K['cash'], True), f"{money(K['cash_change'], True)} MoM", '#2BBC62')}
{card('Runway', e(C['runway_text'].split(' - ')[0]), e(C['runway_text'].split(' - ')[1]) if ' - ' in C['runway_text'] else C['runway_basis'], bcol(C['runway_band']))}
{card('Operating CF', money(C['cfo'][cur], True), f"trailing 3m {money(C['cfo_trailing3'], True)} · TTM {money(C['cfo_ttm'], True)}", '#46BDC6')}
{card('OCF / EBITDA', f"{C['ocf_to_ebitda']}x", f"{bchip(C['ocf_to_ebitda_band'])} TTM {C['ocf_to_ebitda_ttm']}x", bcol(C['ocf_to_ebitda_band']))}
{card('Cash conversion cycle', f"{A['ccc_days']}d", f"DSO {A['dso_days']} − DPO {A['dpo_days']}", '#11B3E7')}
</div>
<div class="kpi-group-label">Balance sheet</div><div class="kpi-row">
{card('Current ratio', f"{R['current_ratio']}x", bchip(R['current_ratio_band']), bcol(R['current_ratio_band']))}
{card('Debt / equity', f"{R['debt_to_equity']}x", bchip(R['debt_to_equity_band']), bcol(R['debt_to_equity_band']))}
{card('AR', money(A['ar_total']), f"{bchip(A['dso_band'])} " + (f"overdue {money(A['ar_overdue_total'])}" if A.get('ar_overdue_total') is not None else "no aging provided"), bcol(A['dso_band']), f"DSO {A['dso_days']} days")}
{card('AP', money(A['ap_total']), (f"top: {e(A['ap_top'][0]['vendor'])} {pc(A['ap_top'][0]['share_pct'])}" if A['ap_top'] else "from balance sheet"), '#2BBC62', f"DPO {A['dpo_days']} days")}
{card('Working capital', money(R['working_capital']), f"{money(R['working_capital_change'])} MoM · {R['working_capital_x_monthly_rev']}x monthly revenue", '#11B3E7')}
</div>
<div class="headline-row">
""" + (f"""<div class="headline-card"><div class="figure numeric">{r40['value']}</div><div class="figure-label">Rule of 40 — {r40['band']} (Healthy ≥ 40)</div>
<div class="note">= revenue growth YoY {pc(r40['growth'])} + EBITDA margin TTM {pc(r40['margin'])}. Formula fixed in the workflow, not chosen by the model.</div></div>""" if r40 else "") + f"""
<div class="headline-card"><div class="figure numeric">{pc(NORM['normalized_margin_pct'])}</div><div class="figure-label">Normalised EBITDA margin (reported {pc(NORM['reported_margin_pct'])}, June {pc(NORM['prev_margin_pct'])})</div>
<div class="note">Computed by script from QA-approved drivers only. {e(NORM['policy'])}.</div></div>
</div></section>"""

summary = '<section class="section-card"><h2 class="block-title">Executive summary</h2><div class="exec-summary"><ol>' + \
    "".join(f"<li>{e(b)}</li>" for b in N["exec_summary"]) + "</ol></div></section>"

# P&L
def plrow(k):
    s = M["pl_series"][k]
    cls = ' class="total-row"' if plt[k]["total"] else ""
    return f'<tr{cls}><td class="line-name">{e(plt[k]["name"])}</td>' + "".join(
        f'<td class="num{" cur" if m == cur else ""}">{money(s[m], True)}</td>' for m in months) + "</tr>"
pl_hist = '<div class="pl-grid-wrap"><table><thead><tr><th>Line</th>' + "".join(
    f'<th class="num{" cur" if m == cur else ""}">{l}</th>' for m, l in zip(months, labels)) + "</tr></thead><tbody>" + \
    "".join(plrow(k) for k in plt) + "</tbody></table></div>"

mom_rows = ""
for k, r in plt.items():
    expl = LE.get(k) if r["material"] else None
    tag = chip("material", "#EC4862") if r["material"] else ""
    text = e(expl) if expl else f'<span class="muted">Below materiality (±{meta["materiality"]["mom_pct"]}% and ±${meta["materiality"]["mom_abs"]:,}) — not drilled</span>'
    mom_rows += (f'<tr><td class="line-name">{e(r["name"])} {tag}</td><td class="num">{money(r["mom_abs"])}</td><td class="num">{pc(r["mom_pct"], True)}</td>'
                 f'<td class="num muted">{pc(r["trailing6_avg_mom_pct"], True)}</td><td class="num muted">{pc(r["yoy_pct"], True)}</td><td class="cause">{text}</td></tr>')
mom = ('<table><thead><tr><th>Line</th><th class="num">MoM $</th><th class="num">MoM %</th><th class="num">Avg MoM % (prior 6m)</th>'
       '<th class="num">YoY %</th><th>Root cause (QA-checked)</th></tr></thead><tbody>' + mom_rows + "</tbody></table>")

drv_rows = "".join(
    f'<tr><td>{e(d["id"])}</td><td>{e(plt[d["line"]]["name"])}</td><td>{e(d["account"])}</td><td class="num">{money(d["amount"])}</td>'
    f'<td>{chip(d["classification"].replace("_", "-"), CLS[d["classification"]])}</td><td class="cause">{e(d["explanation"])}</td>'
    f'<td class="note">{e("; ".join(d["evidence"]))}</td></tr>' for d in N["drivers"])
drivers = ('<table><thead><tr><th>#</th><th>Line</th><th>Acct</th><th class="num">Amount</th><th>Class</th><th>Driver</th><th>Evidence</th></tr></thead><tbody>'
           + drv_rows + "</tbody></table>")

def _brow(i, sign):
    amt = -i["amount"] if i.get("account") and any(x["id"] == i["id"] and x["line"] == "revenue" for x in N["drivers"]) else i["amount"]
    return (f'<tr><td>{sign} {e(i["explanation"])}</td><td class="num">{money(amt)}</td><td></td>'
            f'<td>{chip(i["classification"].replace("_", "-"), CLS[i["classification"]])}</td></tr>')
norm_rows = (f'<tr><td>Reported EBITDA</td><td class="num">{money(NORM["reported_ebitda"])}</td><td class="num">{pc(NORM["reported_margin_pct"])}</td><td></td></tr>'
             + "".join(_brow(i, "+ correct:") for i in NORM.get("corrections", []))
             + f'<tr class="total-row"><td>Corrected EBITDA (books errors fixed)</td><td class="num">{money(NORM.get("corrected_ebitda", NORM["reported_ebitda"]))}</td><td class="num">{pc(NORM.get("corrected_margin_pct", NORM["reported_margin_pct"]))}</td><td></td></tr>'
             + "".join(_brow(i, "+ normalise:") for i in NORM.get("normalizations", NORM["items"]))
             + f'<tr class="total-row"><td>Normalised EBITDA</td><td class="num">{money(NORM["normalized_ebitda"])}</td><td class="num">{pc(NORM["normalized_margin_pct"])}</td><td></td></tr>')
norm = f'<table><thead><tr><th>Bridge</th><th class="num">$</th><th class="num">Margin</th><th>Class</th></tr></thead><tbody>{norm_rows}</tbody></table>' \
       f'<p class="note wide">Step 1 fixes the books (errors need a correcting entry — reported EBITDA itself is wrong until then). Step 2 removes non-run-rate items. Reconciling items found only by intake (e.g. bank vs books below materiality) are listed under intake warnings with an action, not in the bridge. Recurring and volume-driven items stay in (e.g. new hires, commissions). Policy comes from 00_context/thresholds.json.</p>'

vert = "".join(f'<tr><td class="line-name">{e(v["name"])}</td><td class="num">{pc(v["pct_of_revenue"])}</td><td class="num muted">{pc(v["prev_pct_of_revenue"])}</td>'
               f'<td>{bchip(v["band"])}</td><td class="muted">{e(v["range"])}</td></tr>' for v in M["vertical"])
vert = f'<table><thead><tr><th>Line</th><th class="num">% of revenue</th><th class="num">Prior month</th><th>Band</th><th>Range (context)</th></tr></thead><tbody>{vert}</tbody></table>'
lev_rows = ""
for l in M["operating_leverage"]:
    if l["line"] == "ebitda_margin":
        lev_rows += (f'<tr><td class="line-name">{e(l["name"])}</td><td class="num">{pc(l["margin_pct"])}</td><td class="num">{l["change_mom_pp"]:+.2f}pp</td>'
                     f'<td>{chip(l["chip_mom"], "#EC4862" if "compress" in l["chip_mom"] else "#2BBC62")}</td><td class="num">{l["change_yoy_pp"]:+.2f}pp</td>'
                     f'<td>{chip(l["chip_yoy"], "#EC4862" if "compress" in l["chip_yoy"] else "#2BBC62")}</td></tr>')
    else:
        c = lambda t: chip(t, "#EC4862" if t == "outpacing revenue" else "#2BBC62" if t == "scaling well" else "#6B7280") if t else ""
        lev_rows += (f'<tr><td class="line-name">{e(l["name"])}</td><td class="num">{pc(l["mom_pct"], True)}</td><td class="num">{l["spread_mom_pp"]:+.2f}pp</td>'
                     f'<td>{c(l["chip_mom"])}</td><td class="num">{"n/a" if l["spread_yoy_pp"] is None else format(l["spread_yoy_pp"], "+.2f") + "pp"}</td><td>{c(l["chip_yoy"])}</td></tr>')
lev = ('<table><thead><tr><th>Line</th><th class="num">MoM</th><th class="num">vs revenue (MoM)</th><th>This month</th><th class="num">vs revenue (YoY)</th><th>Structural</th></tr></thead><tbody>'
       + lev_rows + '</tbody></table><p class="note wide">Cost lines: spread = line growth − revenue growth (positive = margin pressure). EBITDA margin: change in margin points (positive = better). Two chips, because a month can be bad while the trend is good.</p>')

em_series = {m: M["pl_series"]["ebitda"][m] / M["pl_series"]["revenue"][m] * 100 for m in months}
charts_pl = '<div class="chart-grid"><div class="chart-card">' + bars(
    f"Revenue {pc(K['revenue_mom_pct'], True)} MoM in {meta['period_label']}", "Monthly revenue · current month in black",
    M["pl_series"]["revenue"], lambda v: money(v, True)) + '</div><div class="chart-card">' + bars(
    f"EBITDA margin {pc(K['ebitda_margin_pct'])} reported, {pc(NORM['normalized_margin_pct'])} normalised", "Monthly EBITDA margin % vs target",
    em_series, lambda v: f"{v:.1f}%", color="#864DFE", ref=meta["cfo_targets"].get("ebitda_margin_pct"),
    ref_label=f"Target {meta['cfo_targets'].get('ebitda_margin_pct')}%") + "</div></div>"

# CF
cf_chart1 = bars(f"Cash {money(K['cash'], True)} at {meta['period_label']} ({money(K['cash_change'], True)} MoM)", "Cash balance, month-end (books)", C["cash"], lambda v: money(v, True), color="#2BBC62")
cf_chart2 = bars("Is profit becoming cash? EBITDA vs operating cash flow", "Annual prepayments make OCF lumpy - read the trailing totals, not one month",
                 C["ebitda"], lambda v: money(v, True), color="#864DFE", pair=C["cfo"], legend=[("EBITDA", "#864DFE"), ("Operating CF", "#46BDC6")], h=250)
bal = "".join(f'<tr><td class="line-name">{e(b["account"])}</td><td class="num">{money(b["opening"])}</td><td class="num">{money(b["change"])}</td>'
              f'<td class="num cur">{money(b["closing"])}</td><td class="num" style="color:{"#EC4862" if b["cash_impact"] < 0 else "#2BBC62"}">{money(b["cash_impact"])}</td></tr>'
              for b in C["balance_changes"])
bridge_txt = " ".join(f'{"+" if b["amount"] >= 0 else "−"} {e(b["item"])} {money(abs(b["amount"]))}' for b in C["bridge"])
cf_tbl = (f'<table><thead><tr><th>Account</th><th class="num">Opening</th><th class="num">Change</th><th class="num">Closing</th><th class="num">Cash impact</th></tr></thead><tbody>{bal}</tbody></table>'
          f'<div class="callout numeric">{bridge_txt} = <b>Operating CF {money(C["cfo"][cur])}</b> {"✓ ties to CF statement" if C["bridge_ties_to_cfo"] else "✗ DOES NOT TIE"}</div>'
          f'<div class="flat-note">Investing: {money(C["cfi"][cur])} (CapEx {money(C["capex_cur"])}). Financing: {money(C["cff"][cur])} (loan repayment).</div>')
CE = N.get("cash_explanations", {})
cf_expl = "".join(f'<div class="callout"><b>{e(k.upper())}:</b> {e(v)}</div>' for k, v in CE.items())
aging = " · ".join(f"{e(k)} {money(v)}" for k, v in sorted(A["ar_buckets"].items())) or "not provided"
debt_rows = "".join(f'<tr><td>{e(t["customer"])}</td><td class="num">{money(t["open"])}</td><td class="num">{pc(t["share_pct"])}</td>'
                    f'<td class="num" style="color:{"#EC4862" if t["overdue"] else "inherit"}">{money(t["overdue"])}</td></tr>' for t in A["ar_top"])
cred_rows = "".join(f'<tr><td>{e(t["vendor"])}</td><td class="num">{money(t["open"])}</td><td class="num">{pc(t["share_pct"])}</td></tr>' for t in A["ap_top"])
ar_note = (f'Over 60 days: {money(A["ar_overdue_60_plus"])} ({pc(A["ar_overdue_60_pct"])}).' if A.get("ar_overdue_60_plus") is not None
           else f'Source: {e(A.get("ar_source", ""))}; aging buckets and overdue detail not available.')
arap = (f'<div class="two"><div><h3 class="sub-title">AR {money(A["ar_total"])} · DSO {A["dso_days"]} days {bchip(A["dso_band"])}</h3><p class="note wide">Aging: {aging}. '
        f'{ar_note}</p>'
        f'<table><thead><tr><th>Top debtors</th><th class="num">Open</th><th class="num">Share</th><th class="num">Overdue</th></tr></thead><tbody>{debt_rows}</tbody></table></div>'
        f'<div><h3 class="sub-title">AP {money(A["ap_total"])} · DPO {A["dpo_days"]} days</h3><p class="note wide">{e(A["dpo_basis"])}.</p>'
        f'<table><thead><tr><th>Top creditors</th><th class="num">Open</th><th class="num">Share</th></tr></thead><tbody>{cred_rows}</tbody></table></div></div>')

ratios = "".join(f'<div class="metric-note-row"><div class="m-label">{l}</div><div class="m-value">{v}</div><div class="m-note">{n}</div></div>' for l, v, n in (
    ("Current ratio", f"{R['current_ratio']}x", bchip(R["current_ratio_band"])), ("Quick ratio", f"{R['quick_ratio']}x", ""),
    ("Cash ratio", f"{R['cash_ratio']}x", ""), ("Debt / equity", f"{R['debt_to_equity']}x", bchip(R["debt_to_equity_band"]) + f" debt {money(R['debt'])}"),
    ("Interest coverage", f"{R['interest_coverage']}x", bchip(R["interest_coverage_band"])),
    ("Working capital", money(R["working_capital"]), f"{money(R['working_capital_change'])} MoM — trend matters more than a fixed benchmark")))

cust = (f'<p class="note wide">Revenue by customer was not provided, so the customer bridge and concentration are not available. Add the file to 01_inputs to enable them.</p>' if CU.get("available") is False else None) or (f'<div class="metric-note-row"><div class="m-label">Customers</div><div class="m-value">{CU["count_cur"]}</div><div class="m-note">new: '
        + ", ".join(f"{e(n['customer'])} {money(n['revenue'])}" for n in CU["new_logos"]) + f'; churned: {len(CU["churned"])}</div></div>'
        f'<div class="metric-note-row"><div class="m-label">Revenue bridge</div><div class="m-value">{money(CU["new_total"] + CU["expansion"] + CU["contraction"] - CU["churn_total"])}</div>'
        f'<div class="m-note">new {money(CU["new_total"])} + expansion {money(CU["expansion"])} − contraction {money(abs(CU["contraction"]))} − churn {money(CU["churn_total"])} {"✓ ties to P&amp;L" if CU["bridge_check"] else "✗ does not tie"}</div></div>'
        f'<div class="metric-note-row"><div class="m-label">Concentration</div><div class="m-value">{pc(CU["top1"]["share_pct"])}</div>'
        f'<div class="m-note">largest: {e(CU["top1"]["customer"])} {bchip(CU["top1_band"])} · top-5 {pc(CU["top5_share_pct"])}</div></div>')

risks = "".join(f'<tr><td class="line-name">{e(r["title"])}</td><td class="cause">{e(r["text"])}</td><td class="cause"><b>{e(r["action"])}</b></td></tr>' for r in N.get("risks", []))
risks = f'<table><thead><tr><th>Risk / issue</th><th>What we see</th><th>Action</th></tr></thead><tbody>{risks}</tbody></table>'

FU_COL = {"done": "#2BBC62", "in_progress": "#11B3E7", "open": "#864DFE", "dropped": "#9AA09A"}
fu_rows = "".join(f'<tr><td class="note">{e(f.get("ref", ""))}</td><td class="cause">{e(f.get("action", ""))}</td>'
                  f'<td>{chip(f.get("status", "?").replace("_", " "), FU_COL.get(f.get("status"), "#EC4862"))}</td><td class="note wide">{e(f.get("evidence", ""))}</td></tr>'
                  for f in N.get("followups", []))
followups = (f'<table><thead><tr><th>Ref</th><th>Action from last month</th><th>Status</th><th>Evidence</th></tr></thead><tbody>{fu_rows}</tbody></table>'
             if fu_rows else f'<p class="note wide">No actions to follow up: no run found for {e(D.get("prior_period", "the previous period"))}. From next month this section tracks every action committed here.</p>')

ST = {"pass": ("#2BBC62", "PASS"), "warn": ("#864DFE", "WARN"), "fail": ("#EC4862", "FAIL"), "skip": ("#9CA3AF", "SKIP")}
ichk = "".join(f'<tr><td>{c["id"]}</td><td>{e(c["check"])}</td><td>{chip(ST[c["status"]][1], ST[c["status"]][0])}</td><td class="note wide">{e(c["detail"])}</td></tr>' for c in I["checks"])
qchk = "".join(f'<tr><td>{c["id"]}</td><td>{e(c["check"])}</td><td>{chip(ST[c["status"]][1], ST[c["status"]][0])}</td><td class="note wide">{e(c["detail"])}</td></tr>' for c in Q["checks"])
steps = [("1. Intake — completeness & integrity", "01_intake_checks.json", "script"), ("2. Statements analysis — P&L, CF, ratios", "02_metrics.json", "script"),
         ("3. Evidence pack — GL / payroll / customers", "03_gl_drill.json", "script"), ("4. Insights — root causes, risks, summary", "04_insights.json", "model"),
         ("5. QA — explanations vs numbers", "05_qa_report.json", "script + gate"), ("6. Report — fixed template", os.path.basename(W.out) + " html", "script"),
         ("7. CFO sign-off & feedback", "06_cfo_feedback.json", "CFO"), ("8. Lessons — proposals, CFO-approved rules", "07_lessons.json → 00_context", "model + CFO")]
step_rows = "".join(f'<tr><td>{e(s)}</td><td class="note">{e(f)}</td><td>{chip(w, "#11B3E7" if w == "script" else "#864DFE" if w.startswith("model") else "#15171A" if w == "CFO" else "#2BBC62")}</td></tr>' for s, f, w in steps)
loops = os.path.isdir(os.path.join(W.work, "_qa_loop"))
checked = (f'<h3 class="sub-title">Workflow steps</h3><table><thead><tr><th>Step</th><th>Output</th><th>Who computes</th></tr></thead><tbody>{step_rows}</tbody></table>'
           + (f'<p class="note wide">QA rejected the first draft of the explanations; the corrected version is shown. Draft and rejection kept in 02_working/{period}/_qa_loop/.</p>' if loops else "")
           + f'<h3 class="sub-title">Intake checks</h3><table><thead><tr><th>#</th><th>Check</th><th>Status</th><th>Detail</th></tr></thead><tbody>{ichk}</tbody></table>'
           f'<h3 class="sub-title">QA checks</h3><table><thead><tr><th>#</th><th>Check</th><th>Status</th><th>Detail</th></tr></thead><tbody>{qchk}</tbody></table>')


# ------------------------------------------------------------------ CFO review form (closed loop)
CLASS_OPTS = ["recurring", "variable", "one_time", "temporary", "timing", "error"]
def _opts(sel=""):
    return "".join(f'<option value="{c}"{" selected" if c == sel else ""}>{c.replace("_", "-")}</option>' for c in CLASS_OPTS)
rv_rows = "".join(
    f'<tr data-id="{e(d["id"])}"><td>{e(d["id"])}</td><td class="cause">{e(d["explanation"][:140])}</td>'
    f'<td class="num">{money(d["amount"])}</td><td>{chip(d["classification"].replace("_", "-"), CLS[d["classification"]])}</td>'
    f'<td><select class="fb-verdict"><option value="correct">correct</option><option value="reclassify">reclassify</option><option value="wrong">wrong</option></select></td>'
    f'<td><select class="fb-class"><option value="">—</option>{_opts()}</select></td>'
    f'<td style="text-align:center"><input type="checkbox" class="fb-rule"></td>'
    f'<td><input type="text" class="fb-comment" placeholder="why (optional)" style="width:100%"></td></tr>'
    for d in N["drivers"])
review = f"""
<div class="fb-wrap">
<p class="note wide">Your review closes the loop: corrections become proposals for <b>00_context</b>, and nothing is written there until you approve each one. Fill this in, then <b>download the file into 02_working/{period}/</b> (or copy it and paste it into the chat). You can also simply answer the questions in the chat instead.</p>
<div class="fb-row"><label>Sign-off <select id="fb-signoff"><option value="approved">approved</option><option value="approved_with_changes">approved with changes</option><option value="rejected">rejected</option></select></label>
<label>Reviewer <input type="text" id="fb-reviewer" value="CFO"></label></div>
<table class="fb-table"><thead><tr><th>#</th><th>Driver</th><th class="num">Amount</th><th>Class now</th><th>Verdict</th><th>New class</th><th>Make it a rule</th><th>Comment</th></tr></thead><tbody>{rv_rows}</tbody></table>
<div class="fb-grid">
<label>Anything material the report missed? <span class="muted">one per line: what | account | amount</span><textarea id="fb-missed" rows="3"></textarea></label>
<label>Known events for next month? <span class="muted">one per line: event | amount | account | class</span><textarea id="fb-events" rows="3"></textarea></label>
<label>Accounts on the wrong line? <span class="muted">one per line: account | correct line (revenue, cogs, sm, rnd, ga)</span><textarea id="fb-mapping" rows="2"></textarea></label>
<label>Other comments<textarea id="fb-comments" rows="2"></textarea></label>
</div>
<div class="fb-actions"><button type="button" onclick="fbDownload()">Download 06_cfo_feedback.json</button><button type="button" onclick="fbCopy()">Copy to clipboard</button><span id="fb-status" class="muted"></span></div>
</div>"""
FB_JS = """<script>
function fbLines(id){return document.getElementById(id).value.split('\\n').map(function(l){return l.trim()}).filter(Boolean).map(function(l){return l.split('|').map(function(x){return x.trim()})})}
function fbNum(x){var n=parseFloat(String(x||'').replace(/[$,]/g,''));return isNaN(n)?x||'':n}
function fbNextPeriod(p){var y=+p.slice(0,4),m=+p.slice(5,7)+1;if(m>12){m=1;y++}return y+'-'+(m<10?'0':'')+m}
function fbBuild(){
 var drivers=[];document.querySelectorAll('.fb-table tbody tr').forEach(function(r){
  var v=r.querySelector('.fb-verdict').value,c=r.querySelector('.fb-class').value,o={id:r.dataset.id,verdict:v};
  if(v==='reclassify'&&c)o.new_classification=c;
  if(r.querySelector('.fb-rule').checked)o.make_rule=true;
  var cm=r.querySelector('.fb-comment').value.trim();if(cm)o.comment=cm;drivers.push(o)});
 var fb={period:'__PERIOD__',reviewer:document.getElementById('fb-reviewer').value||'CFO',reviewed_at:new Date().toISOString().slice(0,10),
  signoff:document.getElementById('fb-signoff').value,drivers:drivers,
  missed:fbLines('fb-missed').map(function(a){return {what:a[0],account:a[1]||'',amount:fbNum(a[2])}}),
  known_events:fbLines('fb-events').map(function(a){return {period:fbNextPeriod('__PERIOD__'),event:a[0],amount:a[1]||'',account:a[2]||'',class:a[3]||''}}),
  account_mapping:fbLines('fb-mapping').map(function(a){return {account:a[0],category:a[1]||''}}),
  comments:document.getElementById('fb-comments').value.trim()?[document.getElementById('fb-comments').value.trim()]:[]};
 return JSON.stringify(fb,null,1)}
function fbDownload(){var b=new Blob([fbBuild()],{type:'application/json'}),a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='06_cfo_feedback.json';a.click();
 document.getElementById('fb-status').textContent='Saved. Move it into 02_working/__PERIOD__/ and tell the chat “feedback is ready”.'}
function fbCopy(){navigator.clipboard.writeText(fbBuild()).then(function(){document.getElementById('fb-status').textContent='Copied. Paste it into the chat.'})}
</script>""".replace("__PERIOD__", period)

CSS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_style.css")).read()
doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(meta['company'])} — Financial analysis {meta['period_label']}</title>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
{'<div class="demo-banner">DRAFT — QA has not passed</div>' if DRAFT and Q['status'] != 'PASS' else ''}
<div class="wrap">
<div class="masthead"><div><h1>Financial Analysis — Monthly Report</h1><p class="sub">{e(meta['company'])} · {e(meta['archetype'].upper())} · Period: {meta['period_label']} · {e(meta['currency'])}</p></div>
<div class="meta">Generated <b>{date.today().isoformat()}</b><br>Data: {labels[0]} – {labels[-1]} ({len(months)} months)<br>Status: <b>{('Approved by CFO' if FB and FB.get('signoff', '').startswith('approved') else 'Awaiting CFO sign-off') if Q['status'] == 'PASS' else 'Draft'}</b></div></div>
{trust}{kpi}{summary}
<section class="section-card"><h2 class="block-title">P&amp;L decomposition</h2>
<h3 class="sub-title">P&amp;L — {len(months)} months</h3>{pl_hist}
<h3 class="sub-title">What moved and why</h3>{mom}
<h3 class="sub-title">Drivers (each with class and evidence)</h3>{drivers}
<h3 class="sub-title">Normalised EBITDA</h3>{norm}
<h3 class="sub-title">Vertical analysis vs benchmarks</h3>{vert}
<h3 class="sub-title">Operating leverage</h3>{lev}{charts_pl}</section>
<section class="section-card"><h2 class="block-title">Cash flow decomposition</h2>
<div class="chart-grid"><div class="chart-card">{cf_chart1}</div><div class="chart-card">{cf_chart2}</div></div>
<h3 class="sub-title">Why operating cash flow moved</h3>{cf_tbl}{cf_expl}
<h3 class="sub-title">Receivables &amp; payables</h3>{arap}</section>
<section class="section-card"><h2 class="block-title">Customers</h2>{cust}</section>
<section class="section-card"><h2 class="block-title">Balance sheet ratios</h2>{ratios}</section>
<section class="section-card"><h2 class="block-title">Follow-ups from last month</h2>{followups}</section>
<section class="section-card"><h2 class="block-title">Risks &amp; actions</h2>{risks}</section>
<section class="section-card cfo-review"><h2 class="block-title">CFO review — your feedback for next month</h2>{review}</section>
<section class="section-card"><h2 class="block-title">How this report was checked</h2>{checked}</section>
<footer>basic-reports-analysis workflow · numbers by script, explanations by model, checked by QA · {e(meta['company'])}</footer>
</div>{FB_JS}</body></html>"""
name = f"{meta['company'].split(',')[0].split()[0]}_Analysis_{period}{'_DRAFT' if DRAFT and Q['status'] != 'PASS' else ''}.html"
p = os.path.join(W.out, name)
open(p, "w").write(doc)
print(f"Report written: 03_outputs/{period}/{name}")
