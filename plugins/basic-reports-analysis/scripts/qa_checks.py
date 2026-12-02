#!/usr/bin/env python3
"""QA gate: checks the model's explanations against the numbers BEFORE anything reaches the report.

Usage: python3 qa_checks.py <company_folder> <YYYY-MM>
Reads 01_intake_checks.json, 02_metrics.json, 03_gl_drill.json, 04_insights.json, 00_context/*
Writes 02_working/<period>/05_qa_report.json and .md ; exit 0 = PASS, 3 = FAIL (fix insights and re-run).
Also computes normalised EBITDA from the drivers' classes (the model never computes it).
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fin_io import Workspace, args, dump

ws_dir, period = args()
W = Workspace(ws_dir, period)
J = lambda f: json.load(open(os.path.join(W.work, f)))
I, M, D, N = J("01_intake_checks.json"), J("02_metrics.json"), J("03_gl_drill.json"), J("04_insights.json")
th = W.th
pol = th["normalization_policy"]
cov_min = th.get("explained_coverage_min_pct", 80)
checks = []


def add(cid, name, ok, detail, level="fail"):
    checks.append(dict(id=cid, check=name, status="pass" if ok else level, detail=detail))


drivers = N.get("drivers", [])
acct = {a["account"]: a for a in M["account_variance"]}
pl = {r["line"]: r for r in M["pl_table"]}
CLASSES = {"one_time", "temporary", "recurring", "variable", "timing", "error"}

# Q0 schema
bad = [d.get("id", "?") for d in drivers if not {"id", "line", "account", "amount", "classification", "explanation", "evidence"} <= set(d)
       or d["classification"] not in CLASSES or not d["evidence"]]
add("Q0", "Every driver has id/line/account/amount/class/explanation/evidence", not bad, ", ".join(bad) or f"{len(drivers)} drivers well-formed")

# Q1 coverage of material component lines
gaps = []
for k in ("revenue", "cogs", "sm", "rnd", "ga"):
    r = pl[k]
    if not r["material"]:
        continue
    same = sum(d["amount"] for d in drivers if d["line"] == k and (d["amount"] > 0) == (r["mom_abs"] > 0))
    cov = same / r["mom_abs"] * 100 if r["mom_abs"] else 100
    if cov < cov_min:
        gaps.append(f"{r['name']}: {cov:.0f}% of {r['mom_abs']:+,.0f} explained")
add("Q1", f"Each material line explained >= {cov_min}% by drivers", not gaps, "; ".join(gaps) or "all material lines covered")

# Q2 explanation present & not contradictory
le = N.get("line_explanations", {})
miss, contra = [], []
for k, r in pl.items():
    if r["material"]:
        t = le.get(k, "")
        if not t.strip():
            miss.append(r["name"])
        elif re.search(r"in line with|no (separate )?drill|not unusual|nothing unusual", t, re.I):
            contra.append(r["name"])
add("Q2", "Every material line has an explanation that does not call it 'in line'", not (miss or contra),
    (f"missing: {miss}. " if miss else "") + (f"flagged material but described as in line: {contra}" if contra else "") or "ok")

# Q3 amounts vs account movement & sign
over = []
for d in drivers:
    a = acct.get(d["account"])
    if not a:
        over.append(f"{d['id']}: account {d['account']} unknown"); continue
    tot = sum(x["amount"] for x in drivers if x["account"] == d["account"] and (x["amount"] > 0) == (a["delta"] > 0))
    if (d["amount"] > 0) != (a["delta"] > 0) and abs(a["delta"]) > 1:
        over.append(f"{d['id']}: sign {d['amount']:+,.0f} vs account move {a['delta']:+,.0f}")
    if abs(tot) > abs(a["delta"]) + 1:
        over.append(f"account {d['account']}: drivers {tot:,.0f} > movement {a['delta']:,.0f}")
add("Q3", "Driver amounts do not exceed (or contradict) the account's actual movement", not over, "; ".join(sorted(set(over))) or "ok")

# Q4 classification sanity
issues = []
pay_by_acct = {p["account"]: (dep, p) for dep, p in D["payroll"].items()}
for d in drivers:
    a = acct.get(d["account"], {})
    if d["account"] in pay_by_acct and d["classification"] in ("one_time", "temporary"):
        dep, p = pay_by_acct[d["account"]]
        if p["new_hires_cost"] > 0:
            issues.append(f"{d['id']}: {dep} payroll has {len(p['new_hires'])} new hires (+{p['new_hires_cost']:,.0f}) - new headcount is recurring, not {d['classification']}")
    if d["classification"] == "one_time" and a.get("months_nonzero_last6", 0) >= 4 and a.get("avg_last6", 0) >= 0.5 * abs(d["amount"]):
        issues.append(f"{d['id']}: account {d['account']} had similar amounts in {a['months_nonzero_last6']}/6 prior months - not one_time")
dup_refs = [(x["reference"], x["amount"]) for acc in D["accounts"] for x in acc["duplicate_references"]]
for ref, amt in dup_refs:
    if not any(d["classification"] == "error" and abs(abs(d["amount"]) - abs(amt)) < 1 for d in drivers):
        issues.append(f"duplicate posting ref {ref} ({amt:,.0f}) is not recorded as an 'error' driver")
add("Q4", "Classifications consistent with evidence (new hires, recurring history, duplicates)", not issues, "; ".join(issues) or "ok")

# Normalisation (script-computed)
ex = [d for d in drivers if d["classification"] in pol["exclude"] and d["line"] in ("cogs", "sm", "rnd", "ga")]
ex_rev = [d for d in drivers if d["classification"] in pol["exclude"] and d["line"] == "revenue"]
adj = sum(d["amount"] for d in ex) - sum(d["amount"] for d in ex_rev)
rev = M["kpis"]["revenue"] - sum(d["amount"] for d in ex_rev)
ebitda = M["kpis"]["ebitda"]
norm = dict(reported_ebitda=ebitda, reported_margin_pct=M["kpis"]["ebitda_margin_pct"], adjustments=adj,
            items=[dict(id=d["id"], account=d["account"], amount=d["amount"], classification=d["classification"],
                        explanation=d["explanation"]) for d in ex + ex_rev],
            normalized_ebitda=ebitda + adj, normalized_margin_pct=round((ebitda + adj) / rev * 100, 2),
            prev_margin_pct=M["kpis"]["ebitda_margin_prev_pct"],
            policy=f"excluded classes: {', '.join(pol['exclude'])}; kept: {', '.join(pol['include'])}")


# Q5 numeric grounding of narrative
known = set()
def collect(o):
    if isinstance(o, bool):
        return
    if isinstance(o, (int, float)):
        known.add(round(abs(o), 2))
    elif isinstance(o, dict):
        for v in o.values(): collect(v)
    elif isinstance(o, list):
        for v in o: collect(v)
for src in (M, D, I, drivers, norm, th.get("cfo_targets", {}), th.get("benchmarks", {}), th.get("materiality", {})):
    collect(src)
derived = {round(abs(d["amount"]) / abs(pl[d["line"]]["mom_abs"]) * 100, 2) for d in drivers if pl.get(d["line"], {}).get("mom_abs")}
known |= derived
def grounded(val, is_pct, unit):
    cands = [val * {"K": 1e3, "M": 1e6}.get(unit, 1)]
    for k in known:
        for c in cands:
            tol = 0.01 if is_pct else (500 if unit == "K" else 50000 if unit == "M" else 1)
            if abs(k - c) <= tol + 1e-9:
                return True
    return False
tok = re.compile(r"(\$\s?-?[\d,]+(?:\.\d+)?(?:\s?[KM](?![A-Za-z]))?|-?[\d,]+(?:\.\d+)?\s?%|-?\d+(?:\.\d+)?\s?pp)")
ungrounded = []
texts = list(N.get("exec_summary", [])) + list(le.values()) + [r.get("text", "") for r in N.get("risks", [])] + \
        list(N.get("cash_explanations", {}).values())
for t in texts:
    for m in tok.findall(t):
        s = m.replace("$", "").replace(",", "").replace(" ", "")
        unit = s[-1] if s[-1] in "KM" else ""
        is_pct = s.endswith("%") or s.endswith("pp")
        v = abs(float(s.rstrip("%KMp")))
        if v in (0, 1, 2, 3, 4, 5, 6, 12, 13, 30, 45, 60, 90) and not unit:   # small counts, day buckets
            continue
        if not grounded(v, is_pct, unit):
            ungrounded.append(m.strip())
add("Q5", "Every $ / % in the narrative traces to computed data", not ungrounded,
    ("not found in metrics/drill/drivers: " + ", ".join(sorted(set(ungrounded)))) if ungrounded else "all numbers grounded")

# Q6 intake warnings and risks addressed
blob = json.dumps(N).lower()
unaddr = []
for c in I["checks"]:
    if c["status"] in ("warn", "fail"):
        hints = {"C13": ["bank"], "C15": ["duplicate"], "C16": ["overdue", "collection"]}.get(c["id"], [c["check"].split()[0].lower()])
        if not any(h in blob for h in hints):
            unaddr.append(f"{c['id']} {c['check']}")
no_action = [r.get("title", "?") for r in N.get("risks", []) if not r.get("action")]
no_action += [d["id"] for d in drivers if d["classification"] == "error" and not any(d["id"] == a.get("driver_id") for a in N.get("actions", []))]
add("Q6", "Every intake warning, risk and error is addressed with an action", not (unaddr or no_action),
    (f"unaddressed intake items: {unaddr}. " if unaddr else "") + (f"no action for: {no_action}" if no_action else "") or "ok")

# Q7 exec summary shape
es = N.get("exec_summary", [])
long_ = [k + 1 for k, b in enumerate(es) if len(b.split()) > 60]
add("Q7", "Executive summary: 3-5 bullets, <= 60 words each", 3 <= len(es) <= 5 and not long_,
    f"{len(es)} bullets" + (f"; too long: {long_}" if long_ else ""), level="warn")

fails = [c for c in checks if c["status"] == "fail"]
res = dict(period=period, status="PASS" if not fails else "FAIL", checks=checks, normalization=norm)
dump(res, os.path.join(W.work, "05_qa_report.json"))
md = [f"# QA report — {period}: **{res['status']}**", "", "| # | Check | Status | Detail |", "|---|---|---|---|"]
md += [f"| {c['id']} | {c['check']} | {c['status'].upper()} | {c['detail']} |" for c in checks]
md += ["", f"Normalised EBITDA (script): reported {ebitda:,.0f} + adjustments {adj:,.0f} = **{ebitda + adj:,.0f} ({norm['normalized_margin_pct']}%)**"]
open(os.path.join(W.work, "05_qa_report.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md))
sys.exit(0 if not fails else 3)
