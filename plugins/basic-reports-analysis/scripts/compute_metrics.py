#!/usr/bin/env python3
"""Deterministic metrics engine: every number in the report is computed HERE, never by the model.

Usage: python3 compute_metrics.py <company_folder> <YYYY-MM>
Reads: 00_context/{data_map,thresholds}.json, 01_inputs/<period>/*
Writes: 02_working/<period>/02_metrics.json
"""
import calendar, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fin_io import Workspace, args, num, dump, find_named, month_key, short

ws_dir, period = args()
W = Workspace(ws_dir, period)
th, dm = W.th, W.dm
S = W.statements()
months = [m for m in S["months"] if m <= period]
cur, prev = months[-1], months[-2]
ly = f"{int(cur[:4]) - 1}{cur[4:]}"
pm, bm = dm["pl_mapping"], dm["bs_mapping"]
BM = th["benchmarks"]
MAT = th["materiality"]


def cat_sum(cat, m):
    return sum(a["v"].get(m, 0) for c, a in S["pl_acct"].items() if pm.get(c) == cat)


def bs(cat, m):
    return sum(a["v"].get(m, 0) for c, a in S["bs_acct"].items() if bm.get(c) == cat)


def pct(a, b):
    return None if not b else (a - b) / abs(b) * 100


def r2(x):
    return None if x is None else round(x, 2)


def band(key, v):
    b = BM.get(key)
    if b is None or v is None:
        return {"band": "n/a", "range": ""}
    if "healthy_min" in b:
        s = "Healthy" if v >= b["healthy_min"] else "Watch" if v >= b["watch_min"] else "At Risk"
        rng = f"Healthy >= {b['healthy_min']}, Watch >= {b['watch_min']}"
    else:
        s = "Healthy" if v <= b["healthy_max"] else "Watch" if v <= b["watch_max"] else "At Risk"
        rng = f"Healthy <= {b['healthy_max']}, Watch <= {b['watch_max']}"
    return {"band": s, "range": rng}


# ------------------------------------------------------------------ P&L lines
L = defaultdict(dict)
for m in months:
    L["revenue"][m] = cat_sum("revenue", m)
    for c in ("cogs", "sm", "rnd", "ga", "da", "interest", "tax"):
        L[c][m] = cat_sum(c, m)
    L["gross_profit"][m] = L["revenue"][m] - L["cogs"][m]
    L["opex"][m] = L["sm"][m] + L["rnd"][m] + L["ga"][m]
    L["ebitda"][m] = L["gross_profit"][m] - L["opex"][m]
    L["net_income"][m] = L["ebitda"][m] - L["da"][m] - L["interest"][m] - L["tax"][m] - cat_sum("other_income_expense", m)
NAMES = {"revenue": "Revenue", "cogs": "COGS", "gross_profit": "Gross Profit", "sm": "Sales & Marketing", "rnd": "R&D",
         "ga": "G&A", "opex": "Total Opex", "ebitda": "EBITDA", "da": "D&A", "interest": "Interest", "tax": "Income tax",
         "net_income": "Net Income"}
ORDER = ["revenue", "cogs", "gross_profit", "sm", "rnd", "ga", "opex", "ebitda", "da", "interest", "tax", "net_income"]
TOTALS = {"revenue", "gross_profit", "opex", "ebitda", "net_income"}


def is_material(dabs, dpct):
    return dpct is not None and abs(dpct) >= MAT["mom_pct"] and abs(dabs) >= MAT["mom_abs"]


pl_table = []
for k in ORDER:
    s = L[k]
    moms = [pct(s[months[j]], s[months[j - 1]]) for j in range(len(months) - 7, len(months) - 1)]  # 6 MoM % before current
    moms = [x for x in moms if x is not None]
    avg6 = sum(moms) / len(moms) if moms else None
    d = s[cur] - s[prev]
    p = pct(s[cur], s[prev])
    pl_table.append(dict(line=k, name=NAMES[k], total=k in TOTALS, cur=s[cur], prev=s[prev], mom_abs=d, mom_pct=r2(p),
                         trailing6_avg_mom_pct=r2(avg6), yoy_pct=r2(pct(s[cur], s.get(ly))) if ly in s else None,
                         pct_of_revenue=r2(s[cur] / L["revenue"][cur] * 100) if L["revenue"][cur] else None,
                         material=is_material(d, p)))

acct_var = []
for c, a in sorted(S["pl_acct"].items()):
    v = a["v"]; d = v.get(cur, 0) - v.get(prev, 0); p = pct(v.get(cur, 0), v.get(prev, 0))
    hist = [v.get(m, 0) for m in months[-7:-1]]
    acct_var.append(dict(account=c, name=a["name"], line=pm.get(c), cur=v.get(cur, 0), prev=v.get(prev, 0), delta=d,
                         pct=r2(p), new_this_month=v.get(prev, 0) == 0 and v.get(cur, 0) != 0,
                         months_nonzero_last6=sum(1 for x in hist if x), avg_last6=round(sum(hist) / 6, 2),
                         material=abs(d) >= MAT["mom_abs"]))

rev = L["revenue"]
vertical = []
gm_c, gm_p = L["gross_profit"][cur] / rev[cur] * 100, L["gross_profit"][prev] / rev[prev] * 100
vertical.append(dict(line="gross_margin", name="Gross margin (100% - COGS%)", pct_of_revenue=r2(gm_c), prev_pct_of_revenue=r2(gm_p),
                     **band("gross_margin_pct", gm_c), benchmark_key="gross_margin_pct"))
for k, key in (("opex", "opex_pct_rev"), ("sm", "sm_pct_rev"), ("rnd", "rnd_pct_rev"), ("ga", "ga_pct_rev"),
               ("ebitda", "ebitda_margin_pct")):
    v = L[k][cur] / rev[cur] * 100
    vertical.append(dict(line=k, name=NAMES[k], pct_of_revenue=r2(v), prev_pct_of_revenue=r2(L[k][prev] / rev[prev] * 100),
                         **band(key, v), benchmark_key=key))

rev_mom, rev_yoy = pct(rev[cur], rev[prev]), pct(rev[cur], rev.get(ly))
leverage = []
for k in ("sm", "rnd", "ga", "opex"):
    mo, yo = pct(L[k][cur], L[k][prev]), pct(L[k][cur], L[k].get(ly))
    sp_m, sp_y = mo - rev_mom, (yo - rev_yoy) if yo is not None and rev_yoy is not None else None
    def chip(x): return None if x is None else "outpacing revenue" if x > 2 else "scaling well" if x < -2 else "in line"
    leverage.append(dict(line=k, name=NAMES[k], mom_pct=r2(mo), spread_mom_pp=r2(sp_m), yoy_pct=r2(yo), spread_yoy_pp=r2(sp_y),
                         chip_mom=chip(sp_m), chip_yoy=chip(sp_y),
                         chip_basis="cost line: spread = line growth - revenue growth; positive = margin pressure"))
m_cur, m_prev, m_ly = (L["ebitda"][x] / rev[x] * 100 for x in (cur, prev, ly))
leverage.append(dict(line="ebitda_margin", name="EBITDA margin", margin_pct=r2(m_cur), change_mom_pp=r2(m_cur - m_prev),
                     change_yoy_pp=r2(m_cur - m_ly),
                     chip_mom="margin expanding" if m_cur - m_prev > 2 else "margin compressing" if m_cur - m_prev < -2 else "stable",
                     chip_yoy="margin expanding" if m_cur - m_ly > 2 else "margin compressing" if m_cur - m_ly < -2 else "stable",
                     chip_basis="EBITDA margin vs same month last year (profit line: higher margin = better)"))

# ------------------------------------------------------------------ cash flow
cfn = S["cf_named"]
def cfrow(*n):
    r = find_named(cfn, *n)
    return {m: r.get(m, 0) for m in months} if r else {m: 0 for m in months}
cfo, cfi, cff = cfrow("operating activities", "net cash"), cfrow("investing activities", "net cash"), cfrow("financing activities", "net cash")
cash = {m: bs("cash", m) for m in months}
net_cf = {m: cfo[m] + cfi[m] + cff[m] for m in months}
bridge = []
for lbl, needles in (("Net income", ("net income",)), ("D&A", ("depreciation",)), ("Accounts receivable", ("accounts receivable",)),
                     ("Prepaid expenses", ("prepaid",)), ("Accounts payable", ("accounts payable",)),
                     ("Accrued liabilities", ("accrued",)), ("Deferred revenue", ("deferred revenue",))):
    r = find_named(cfn, *needles)
    if r is not None:
        bridge.append(dict(item=lbl, amount=r.get(cur, 0)))
bridge_sum = sum(b["amount"] for b in bridge)
bal_lines = []
for lbl, cat, sign in (("Accounts receivable", "ar", -1), ("Prepaid expenses", "prepaid", -1), ("Accounts payable", "ap", 1),
                       ("Accrued liabilities", "accrued", 1), ("Deferred revenue", "deferred_revenue", 1)):
    o, c_ = bs(cat, prev), bs(cat, cur)
    bal_lines.append(dict(account=lbl, opening=o, change=c_ - o, closing=c_, cash_impact=sign * (c_ - o)))
capex = find_named(cfn, "purchase of fixed") or find_named(cfn, "capex") or {}
basis = {"trailing_3m": 3, "trailing_6m": 6, "trailing_12m": 12}[th["runway_basis"]]
def trail(series, n): return sum(series[m] for m in months[-n:])
burn_basis = trail(net_cf, basis)
runway = None if burn_basis >= 0 else cash[cur] / (-burn_basis / basis)
cash_block = dict(
    cash=cash, cfo=cfo, cfi=cfi, cff=cff, net_cash_flow=net_cf, ebitda=L["ebitda"],
    bridge=bridge, bridge_sum=bridge_sum, bridge_ties_to_cfo=abs(bridge_sum - cfo[cur]) < 1,
    balance_changes=bal_lines, capex_cur=-capex.get(cur, 0),
    cfo_trailing3=trail(cfo, 3), cfo_ttm=trail(cfo, 12), net_cf_trailing3=trail(net_cf, 3), net_cf_ttm=trail(net_cf, 12),
    runway_basis=th["runway_basis"], runway_months=r2(runway),
    runway_text=(f"{runway:.1f} months" if runway else
                 f"n/a - cash-generative on {th['runway_basis'].replace('_', ' ')} basis (net cash flow {burn_basis:+,.0f})"),
    ocf_to_ebitda=r2(cfo[cur] / L["ebitda"][cur]) if L["ebitda"][cur] else None,
    ocf_to_ebitda_ttm=r2(trail(cfo, 12) / trail(L["ebitda"], 12)) if trail(L["ebitda"], 12) else None,
)
cash_block["runway_band"] = band("runway_months", runway)["band"] if runway else "Healthy"
cash_block["ocf_to_ebitda_band"] = band("ocf_to_ebitda", cash_block["ocf_to_ebitda"])["band"]

# ------------------------------------------------------------------ AR / AP / customers
days = calendar.monthrange(int(cur[:4]), int(cur[5:]))[1]
HAS_AR, HAS_AP = W.has("ar_aging"), W.has("ap_aging")
ar_rows = W.csv("ar_aging") if HAS_AR else []
ap_rows = W.csv("ap_aging") if HAS_AP else []
# without aging files, AR / AP come from the balance sheet; aging buckets and debtor detail are unavailable
ar_t = sum(num(r["Open Balance"]) for r in ar_rows) if HAS_AR else sum(bs(c, cur) for c in ("ar",))
ap_t = sum(num(r["Open Balance"]) for r in ap_rows) if HAS_AP else sum(bs(c, cur) for c in ("ap",))
bkt = defaultdict(float)
for r in ar_rows:
    bkt[r.get("Bucket") or "n/a"] += num(r["Open Balance"])
by_cust = defaultdict(float)
for r in ar_rows:
    by_cust[r["Customer"]] += num(r["Open Balance"])
by_vend = defaultdict(float)
for r in ap_rows:
    by_vend[r["Vendor"]] += num(r["Open Balance"])
payroll_accts = set((dm.get("payroll_department_map") or {}).values())
non_payroll_cost = sum(a["v"].get(cur, 0) for c, a in S["pl_acct"].items()
                       if pm.get(c) in ("cogs", "sm", "rnd", "ga") and c not in payroll_accts)
dso = ar_t / rev[cur] * days
dpo = ap_t / non_payroll_cost * days if non_payroll_cost else None
overdue = {c: sum(num(r["Open Balance"]) for r in ar_rows if r["Customer"] == c and num(r.get("Days Past Due")) > 0) for c in by_cust}
o60 = sum(num(r["Open Balance"]) for r in ar_rows if num(r.get("Days Past Due")) > 60)
arap = dict(ar_total=ar_t, ar_buckets=dict(bkt), dso_days=r2(dso), dso_band=band("dso_days", dso)["band"], dso_range=band("dso_days", dso)["range"],
            ar_top=[dict(customer=c, open=v, overdue=overdue[c], share_pct=r2(v / ar_t * 100)) for c, v in sorted(by_cust.items(), key=lambda x: -x[1])[:5]],
            ar_overdue_total=sum(overdue.values()) if HAS_AR else None, ar_overdue_60_plus=o60 if HAS_AR else None,
            ar_overdue_60_pct=r2(o60 / ar_t * 100) if HAS_AR and ar_t else None,
            ar_overdue_60_band=band("ar_overdue_60_pct", o60 / ar_t * 100)["band"] if HAS_AR and ar_t else None,
            ar_source="AR aging" if HAS_AR else "balance sheet (AR aging not provided)",
            ap_source="AP aging" if HAS_AP else "balance sheet (AP aging not provided)",
            overdue_customers=[dict(customer=c, overdue=v, total_open=by_cust[c]) for c, v in sorted(overdue.items(), key=lambda x: -x[1]) if v > 0],
            ap_total=ap_t, dpo_days=r2(dpo), dpo_basis="AP / non-payroll COGS+opex of the month x days",
            ap_top=[dict(vendor=c, open=v, share_pct=r2(v / ap_t * 100)) for c, v in sorted(by_vend.items(), key=lambda x: -x[1])[:5]] if ap_t else [],
            ccc_days=r2(dso - dpo) if dpo is not None else None)

HAS_RBC = W.has("revenue_by_customer")
rbc = W.csv("revenue_by_customer") if HAS_RBC else [{"Customer": "n/a"}]
hdr = list(rbc[0].keys())
col = {month_key(h): h for h in hdr if month_key(h)}
def cv(r, m): return num(r[col[m]]) if m in col else 0
new = [(r["Customer"], cv(r, cur)) for r in rbc if cv(r, prev) == 0 and cv(r, cur) > 0]
churn = [(r["Customer"], cv(r, prev)) for r in rbc if cv(r, prev) > 0 and cv(r, cur) == 0]
exp = sum(max(0, cv(r, cur) - cv(r, prev)) for r in rbc if cv(r, prev) > 0 and cv(r, cur) > 0)
con = sum(min(0, cv(r, cur) - cv(r, prev)) for r in rbc if cv(r, prev) > 0 and cv(r, cur) > 0)
ranked = sorted(((r["Customer"], cv(r, cur)) for r in rbc), key=lambda x: -x[1])
customers = dict(available=HAS_RBC, count_cur=sum(1 for r in rbc if cv(r, cur) > 0 and "various" not in r["Customer"].lower()),
                 new_logos=[dict(customer=c, revenue=v) for c, v in new], new_total=sum(v for _, v in new),
                 churned=[dict(customer=c, prev_revenue=v) for c, v in churn], churn_total=sum(v for _, v in churn),
                 expansion=exp, contraction=con,
                 bridge_check=abs(rev[prev] + sum(v for _, v in new) - sum(v for _, v in churn) + exp + con - rev[cur]) < 1,
                 top1=dict(customer=ranked[0][0], share_pct=r2(ranked[0][1] / rev[cur] * 100)),
                 top5_share_pct=r2(sum(v for _, v in ranked[:5]) / rev[cur] * 100),
                 top1_band=band("top1_customer_pct", ranked[0][1] / rev[cur] * 100)["band"])

if not HAS_RBC:
    customers = dict(available=False, count_cur=None, new_logos=[], new_total=0, churned=[], churn_total=0, expansion=0,
                     contraction=0, bridge_check=None, top1=None, top5_share_pct=None, top1_band=None,
                     note="revenue by customer not provided: customer bridge and concentration not available")

# ------------------------------------------------------------------ BS ratios
ca = sum(bs(c, cur) for c in ("cash", "ar", "prepaid", "other_current_assets"))
cl = sum(bs(c, cur) for c in ("ap", "accrued", "deferred_revenue", "other_current_liabilities"))
ca_p = sum(bs(c, prev) for c in ("cash", "ar", "prepaid", "other_current_assets"))
cl_p = sum(bs(c, prev) for c in ("ap", "accrued", "deferred_revenue", "other_current_liabilities"))
equity = bs("equity", cur); debt = bs("debt", cur)
ratios = dict(current_ratio=r2(ca / cl), quick_ratio=r2((bs("cash", cur) + bs("ar", cur)) / cl), cash_ratio=r2(bs("cash", cur) / cl),
              debt_to_equity=r2(debt / equity) if equity else None, debt=debt, equity=equity,
              interest_coverage=r2(L["ebitda"][cur] / L["interest"][cur]) if L["interest"][cur] else None,
              working_capital=ca - cl, working_capital_prev=ca_p - cl_p, working_capital_change=(ca - cl) - (ca_p - cl_p),
              working_capital_x_monthly_rev=r2((ca - cl) / rev[cur]))
for k in ("current_ratio", "debt_to_equity", "interest_coverage"):
    ratios[k + "_band"] = band(k, ratios[k])["band"]

# ------------------------------------------------------------------ headline KPIs
gm = L["gross_profit"][cur] / rev[cur] * 100
em = L["ebitda"][cur] / rev[cur] * 100
ttm = months[-12:]
em_ttm = sum(L["ebitda"][m] for m in ttm) / sum(rev[m] for m in ttm) * 100
kpis = dict(revenue=rev[cur], revenue_mom_pct=r2(rev_mom), revenue_yoy_pct=r2(rev_yoy),
            gross_margin_pct=r2(gm), gross_margin_band=band("gross_margin_pct", gm)["band"],
            gross_margin_prev_pct=r2(L["gross_profit"][prev] / rev[prev] * 100),
            ebitda=L["ebitda"][cur], ebitda_margin_pct=r2(em), ebitda_margin_band=band("ebitda_margin_pct", em)["band"],
            ebitda_prev=L["ebitda"][prev], ebitda_margin_prev_pct=r2(L["ebitda"][prev] / rev[prev] * 100),
            ebitda_margin_ttm_pct=r2(em_ttm),
            net_income=L["net_income"][cur], net_margin_pct=r2(L["net_income"][cur] / rev[cur] * 100),
            net_income_trailing6_avg=round(sum(L["net_income"][m] for m in months[-7:-1]) / 6, 2),
            cash=cash[cur], cash_change=cash[cur] - cash[prev])
if th["archetype"] == "saas":
    r40 = rev_yoy + em_ttm
    kpis["rule_of_40"] = dict(value=r2(r40), formula="Revenue growth YoY % (month vs same month LY) + EBITDA margin % (trailing 12 months)",
                             growth=r2(rev_yoy), margin=r2(em_ttm), band=band("rule_of_40", r40)["band"])

out = dict(meta=dict(company=dm["company"], currency=dm.get("currency", "USD"), period=period, period_label=short(cur),
                     prev=prev, months=months, month_labels=[short(m) for m in months], archetype=th["archetype"],
                     materiality=MAT, cfo_targets=th.get("cfo_targets", {})),
           pl_series={k: L[k] for k in ORDER}, pl_table=pl_table, account_variance=acct_var, vertical=vertical,
           operating_leverage=leverage, cash=cash_block, ar_ap=arap, customers=customers, ratios=ratios, kpis=kpis)
dump(out, os.path.join(W.work, "02_metrics.json"))
mat = [r["name"] for r in pl_table if r["material"]]
print(f"Metrics written: 02_working/{period}/02_metrics.json")
print(f"Revenue {rev[cur]:,.0f} ({rev_mom:+.2f}% MoM) | EBITDA {L['ebitda'][cur]:,.0f} ({em:.2f}%) | cash {cash[cur]:,.0f} | runway {cash_block['runway_text']}")
print(f"Material lines (>= {MAT['mom_pct']}% and >= {MAT['mom_abs']:,}): {', '.join(mat) or 'none'}")
print(f"Material accounts: {', '.join(a['account'] + ' ' + a['name'] for a in acct_var if a['material'])}")
print(f"Checks: CF bridge ties to CFO: {cash_block['bridge_ties_to_cfo']} | MRR bridge ties: {customers['bridge_check']}")
