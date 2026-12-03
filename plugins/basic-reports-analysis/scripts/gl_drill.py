#!/usr/bin/env python3
"""Evidence pack for root-cause work: breaks every material movement down to account ->
counterparty -> reference, and adds payroll and customer evidence. The model explains;
this script only supplies facts with references.

Usage: python3 gl_drill.py <company_folder> <YYYY-MM>
Reads 02_metrics.json; writes 02_working/<period>/03_gl_drill.json and prints a compact view.
"""
import json, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fin_io import prior_actions, Workspace, args, num, dump, MONTHS

ws_dir, period = args()
W = Workspace(ws_dir, period)
M = json.load(open(os.path.join(W.work, "02_metrics.json")))
cur, prev = period, M["meta"]["prev"]
mat_abs = W.th["materiality"]["mom_abs"]
pm = W.dm["pl_mapping"]

gl = W.csv("gl_detail")
agg = defaultdict(lambda: defaultdict(float))       # (acct) -> (cp, ref-stem, month) -> amt
lines_cur = defaultdict(list)
for r in gl:
    mk = r["Date"][:7]
    if mk not in (cur, prev):
        continue
    amt = num(r.get("Debit")) - num(r.get("Credit"))
    if pm.get(r["Account"]) == "revenue":
        amt = -amt
    agg[r["Account"]][(r["Counterparty"], mk)] += amt
    if mk == cur:
        lines_cur[r["Account"]].append(dict(journal=r["Journal No"], date=r["Date"], counterparty=r["Counterparty"],
                                            reference=r["Reference"], description=r["Description"], amount=amt))

material_lines = {r["line"] for r in M["pl_table"] if r["material"] and r["line"] in ("revenue", "cogs", "sm", "rnd", "ga")}
drill = []
for a in M["account_variance"]:
    if a["line"] not in material_lines or abs(a["delta"]) < max(1000, mat_abs * 0.2):
        continue
    cps = defaultdict(lambda: [0.0, 0.0])
    for (cp, mk), v in agg[a["account"]].items():
        cps[cp][0 if mk == cur else 1] += v
    moves = sorted(({"counterparty": cp, "cur": c, "prev": p, "delta": c - p, "new_counterparty": p == 0 and c != 0}
                    for cp, (c, p) in cps.items() if abs(c - p) >= 1), key=lambda x: -abs(x["delta"]))
    refs = defaultdict(list)
    for l in lines_cur[a["account"]]:
        refs[(l["counterparty"], l["reference"], l["amount"])].append(l["journal"])
    dups = [dict(counterparty=k[0], reference=k[1], amount=k[2], journals=v) for k, v in refs.items()
            if len(v) > 1 and not k[1].startswith(("REV-", "PR-"))]
    drill.append(dict(account=a["account"], name=a["name"], line=a["line"], cur=a["cur"], prev=a["prev"], delta=a["delta"],
                      new_this_month=a["new_this_month"], months_nonzero_last6=a["months_nonzero_last6"], avg_last6=a["avg_last6"],
                      counterparty_moves=moves[:8], duplicate_references=dups,
                      current_month_lines=sorted(lines_cur[a["account"]], key=lambda x: -abs(x["amount"]))[:6] if a["line"] != "revenue" else []))

# payroll evidence
pr = W.csv("payroll") if W.has("payroll") else []   # optional: without it, no headcount evidence
lab = lambda k: f"{MONTHS[int(k[5:]) - 1]} {k[:4]}"
pay = {}
for dep, acct in (W.dm.get("payroll_department_map") or {}).items():
    c = [r for r in pr if r["Pay Month"] == lab(cur) and r["Department"] == dep and r["Employee"] not in ("", "-")]
    p = [r for r in pr if r["Pay Month"] == lab(prev) and r["Department"] == dep and r["Employee"] not in ("", "-")]
    pn = {r["Employee"] for r in p}
    hires = [dict(employee=r["Employee"], start=r["Start Date"], cost=num(r["Fully Loaded Cost"])) for r in c if r["Employee"] not in pn]
    leavers = [r["Employee"] for r in p if r["Employee"] not in {x["Employee"] for x in c}]
    pay[dep] = dict(account=acct, heads_prev=len(p), heads_cur=len(c), cost_prev=sum(num(r["Fully Loaded Cost"]) for r in p),
                    cost_cur=sum(num(r["Fully Loaded Cost"]) for r in c), new_hires=hires, new_hires_cost=sum(h["cost"] for h in hires),
                    leavers=leavers)
notes = [dict(month=r["Pay Month"], department=r["Department"], amount=num(r["Fully Loaded Cost"]), note=r.get("Note", ""))
         for r in pr if r.get("Note") and r["Note"] != "New hire"]

out = dict(period=period, accounts=drill, payroll=pay, payroll_notes=notes,
           customers=dict(new_logos=M["customers"]["new_logos"], churned=M["customers"]["churned"],
                          expansion=M["customers"]["expansion"], contraction=M["customers"]["contraction"]),
           ar_overdue=M["ar_ap"]["overdue_customers"],
           prior_period=prior_actions(W.ws, period)[0], prior_actions=prior_actions(W.ws, period)[1])
dump(out, os.path.join(W.work, "03_gl_drill.json"))

print(f"GL drill for {period} vs {prev} (accounts in material lines, |delta| >= {max(1000, mat_abs * 0.2):,.0f})")
for d in drill:
    tag = " NEW ACCOUNT ACTIVITY" if d["new_this_month"] else f" (non-zero {d['months_nonzero_last6']}/6 prior months, avg {d['avg_last6']:,.0f})"
    print(f"\n{d['account']} {d['name']} [{d['line']}]: {d['prev']:,.0f} -> {d['cur']:,.0f} ({d['delta']:+,.0f}){tag}")
    for mv in d["counterparty_moves"][:5]:
        print(f"   {mv['counterparty']:30} {mv['prev']:>10,.0f} -> {mv['cur']:>10,.0f} ({mv['delta']:+,.0f}){' NEW' if mv['new_counterparty'] else ''}")
    for l in d["current_month_lines"][:4]:
        print(f"     line {l['journal']} {l['date']} ref {l['reference']} {l['description'][:50]} {l['amount']:,.0f}")
    for x in d["duplicate_references"]:
        print(f"   !! DUPLICATE: {x['counterparty']} ref {x['reference']} {x['amount']:,.0f} in {x['journals']}")
print("\nPayroll by department (prev -> cur):")
for dep, p in pay.items():
    print(f"   {dep:20} heads {p['heads_prev']}->{p['heads_cur']}  cost {p['cost_prev']:,.0f}->{p['cost_cur']:,.0f}  new hires {len(p['new_hires'])} ({p['new_hires_cost']:,.0f})")
for n in notes:
    print(f"   NOTE {n['month']} {n['department']} {n['amount']:,.0f}: {n['note']}")
print(f"\nCustomers: new {[(c['customer'], c['revenue']) for c in out['customers']['new_logos']]}, churned {out['customers']['churned']}, expansion {out['customers']['expansion']:,.0f}")
print(f"AR overdue: {out['ar_overdue']}")
if out["prior_actions"]:
    print(f"\nActions from {out['prior_period']} to follow up ({len(out['prior_actions'])}):")
    for a in out["prior_actions"]:
        print(f"   {a['ref']}: {a['action'][:90]}")
print(f"\nFull evidence -> 02_working/{period}/03_gl_drill.json")
