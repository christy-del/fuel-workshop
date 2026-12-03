#!/usr/bin/env python3
"""Intake: are the inputs COMPLETE and INTERNALLY CONSISTENT before anyone analyses them?

Usage: python3 intake_checks.py <company_folder> <YYYY-MM>
Writes 02_working/<period>/01_intake_checks.json and .md
Exit 0 = may proceed (pass/warn only), 2 = BLOCKED (at least one blocking fail).
"""
import os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fin_io import Workspace, args, num, dump, find_named, month_key, short

ws_dir, period = args()
W = Workspace(ws_dir, period)
th, dm = W.th, W.dm
TOL = th.get("reconciliation_tolerance_abs", 1)
MAT = th["materiality"]["mom_abs"]
checks = []


def add(cid, name, status, detail, blocking=False, amount=None, why=""):
    checks.append(dict(id=cid, check=name, status=status, blocking=blocking and status == "fail",
                       detail=detail, amount=amount, why_it_matters=why))


# ---- C1 files present
missing = []
try:
    W.path("gl_detail")
except Exception as e:
    missing.append(str(e))
for kind in ("pl", "bs", "cf"):
    try:
        W._rows(kind)
    except Exception as e:
        missing.append(str(e))
banks = W.bank_paths()
exp_banks = dm["files"].get("bank_statements") or []
if banks and len(banks) != len(exp_banks):
    missing.append(f"bank statements: expected {len(exp_banks)}, found {len(banks)}")
OPT = {r: W.has(r) for r in W.OPTIONAL}
not_provided = [r for r, ok in OPT.items() if not ok]
add("C1", "Required files present (P&L, balance sheet, cash flow, GL)", "fail" if missing else "pass",
    "; ".join(missing) or ("all required files found" + (f"; not provided (checks skipped): {', '.join(not_provided)}" if not_provided else "; all optional files found too")),
    blocking=bool(missing),
    why="An analysis on partial data looks complete but is not. Optional files only add checks; without them the report says what was not checked.")
def skip(cid, name, role):
    checks.append(dict(id=cid, check=name, status="skip", blocking=False,
                       detail=f"not checked: {role} not provided", amount=None, why_it_matters="Provide this file to enable the check."))
if missing:
    dump(dict(period=period, checks=checks, blocked=True), os.path.join(W.work, "01_intake_checks.json"))
    print("BLOCKED: missing files"); sys.exit(2)

S = W.statements()
months = S["months"]
cur = period
if cur not in months:
    add("C2", "Period coverage", "fail", f"{period} not in statements ({months[0]}..{months[-1]})", blocking=True)
else:
    i = months.index(cur)
    hist = i + 1
    gaps = [m for a, m in zip(months, months[1:]) if (int(m[:4]) * 12 + int(m[5:])) - (int(a[:4]) * 12 + int(a[5:])) != 1]
    st = "pass" if hist >= 13 and not gaps else ("warn" if hist >= 7 and not gaps else "fail")
    add("C2", "Period coverage (>=13 months, no gaps)", st,
        f"{short(months[0])}..{short(cur)}: {hist} months" + (f", gaps before {gaps}" if gaps else ""),
        blocking=st == "fail", why="YoY and trailing averages need 13 contiguous months.")
pm = dm["pl_mapping"]; bm = dm["bs_mapping"]
prev = months[months.index(cur) - 1]

# ---- C3 all accounts mapped
unm = [f"{c} {a['name']}" for c, a in S["pl_acct"].items() if c not in pm] + \
      [f"{c} {a['name']}" for c, a in S["bs_acct"].items() if c not in bm]
add("C3", "Every account mapped in context", "fail" if unm else "pass",
    ", ".join(unm) or f"{len(S['pl_acct'])} P&L + {len(S['bs_acct'])} BS accounts mapped", blocking=bool(unm),
    why="An unmapped account silently drops out of a P&L line.")


def bs_sum(cats, m):
    return sum(a["v"].get(m, 0) for c, a in S["bs_acct"].items() if bm.get(c) in cats)


# ---- C4 balance sheet balances
bad = []
for m in months:
    assets = bs_sum({"cash", "ar", "prepaid", "fixed_assets", "other_current_assets", "other_assets"}, m)
    le = bs_sum({"ap", "accrued", "deferred_revenue", "debt", "other_current_liabilities", "other_liabilities", "equity"}, m)
    if abs(assets - le) > TOL:
        bad.append(f"{short(m)} diff {assets - le:,.0f}")
add("C4", "Balance sheet balances (Assets = Liabilities + Equity), every month", "fail" if bad else "pass",
    "; ".join(bad) or f"all {len(months)} months balance", blocking=bool(bad),
    why="If the BS does not balance, every ratio built on it is wrong.")

# ---- C5 P&L net income = CF net income ; C6 CF end cash = BS cash ; C7 CF net change = delta cash
# revenue rows are positive income, expense rows positive cost -> NI = rev - costs
pl_ni = {m: sum(a["v"].get(m, 0) if pm[c] == "revenue" else -a["v"].get(m, 0) for c, a in S["pl_acct"].items()) for m in months}
cf_ni = find_named(S["cf_named"], "net income")
end_cash = find_named(S["cf_named"], "cash at end")
net_chg = find_named(S["cf_named"], "net cash increase") or find_named(S["cf_named"], "net change")
b5, b6, b7 = [], [], []
for k, m in enumerate(months):
    if cf_ni and abs(cf_ni.get(m, 0) - pl_ni[m]) > TOL:
        b5.append(f"{short(m)}: P&L {pl_ni[m]:,.0f} vs CF {cf_ni.get(m, 0):,.0f}")
    if end_cash and abs(end_cash.get(m, 0) - bs_sum({"cash"}, m)) > TOL:
        b6.append(f"{short(m)}: CF {end_cash.get(m, 0):,.0f} vs BS {bs_sum({'cash'}, m):,.0f}")
    if net_chg and k > 0 and abs(net_chg.get(m, 0) - (bs_sum({"cash"}, m) - bs_sum({"cash"}, months[k - 1]))) > TOL:
        b7.append(short(m))
add("C5", "Net income: P&L = Cash Flow statement", "fail" if b5 or not cf_ni else "pass",
    "; ".join(b5) or ("CF net income row not found" if not cf_ni else "ties every month"), blocking=bool(b5),
    why="Two different net incomes = two different versions of the books.")
add("C6", "Ending cash: Cash Flow statement = Balance Sheet", "fail" if b6 or not end_cash else "pass",
    "; ".join(b6) or ("CF ending cash row not found" if not end_cash else "ties every month"), blocking=bool(b6))
add("C7", "CF net change = change in BS cash", "fail" if b7 else "pass", ", ".join(b7) or "ties every month", blocking=bool(b7))

# ---- C8 retained earnings roll-forward
re_codes = [c for c, a in S["bs_acct"].items() if bm.get(c) == "equity" and "retained" in a["name"].lower()]
if re_codes:
    rc = re_codes[0]; b8 = []
    for k in range(1, len(months)):
        m, p = months[k], months[k - 1]
        d = S["bs_acct"][rc]["v"].get(m, 0) - S["bs_acct"][rc]["v"].get(p, 0)
        if abs(d - pl_ni[m]) > TOL:
            b8.append(f"{short(m)}: dRE {d:,.0f} vs NI {pl_ni[m]:,.0f}")
    add("C8", "Retained earnings move by net income (no unexplained equity entries)", "warn" if b8 else "pass",
        "; ".join(b8) or "rolls forward every month", why="Unexplained equity movements hide P&L entries booked directly to equity.")

# ---- C9 GL detail ties to P&L by account (current and prior month)
gl = W.csv("gl_detail")
gsum = defaultdict(float)
for r in gl:
    mk = r["Date"][:7]
    gsum[(r["Account"], mk)] += num(r.get("Debit")) - num(r.get("Credit"))
b9 = []
for m in (prev, cur):
    for c, a in S["pl_acct"].items():
        stmt = a["v"].get(m, 0) * (-1 if pm.get(c) == "revenue" else 1)
        if abs(gsum.get((c, m), 0) - stmt) > TOL:
            b9.append(f"{c} {short(m)}: GL {gsum.get((c, m), 0):,.0f} vs P&L {stmt:,.0f}")
add("C9", "GL detail = P&L by account (current & prior month)", "fail" if b9 else "pass",
    "; ".join(b9[:8]) or f"{len(S['pl_acct'])} accounts tie for {short(prev)} and {short(cur)}", blocking=bool(b9),
    why="Root-cause analysis drills into the GL; if the GL does not tie, explanations will not add up.")

# ---- C10 revenue by customer = P&L revenue
rbc = W.csv("revenue_by_customer") if OPT["revenue_by_customer"] else []
b10 = []
for m in (months if rbc else []):
    col = [h for h in rbc[0].keys() if month_key(h) == m]
    if not col:
        continue
    tot = sum(num(r[col[0]]) for r in rbc)
    plr = sum(a["v"].get(m, 0) for c, a in S["pl_acct"].items() if pm.get(c) == "revenue")
    if abs(tot - plr) > TOL:
        b10.append(f"{short(m)}: customers {tot:,.0f} vs P&L {plr:,.0f}")
if OPT["revenue_by_customer"]:
    add("C10", "Revenue by customer = P&L revenue, every month", "fail" if b10 else "pass",
        "; ".join(b10) or "ties every month", blocking=False, why="Customer-level explanations must add up to reported revenue.")
else:
    skip("C10", "Revenue by customer = P&L revenue, every month", "revenue_by_customer")

# ---- C11 / C12 aging = BS
ar = W.csv("ar_aging") if OPT["ar_aging"] else []
ap = W.csv("ap_aging") if OPT["ap_aging"] else []
ar_t = sum(num(r["Open Balance"]) for r in ar); ap_t = sum(num(r["Open Balance"]) for r in ap)
for cid, nm, t, cat, role in (("C11", "AR aging total = BS accounts receivable", ar_t, "ar", "ar_aging"),
                              ("C12", "AP aging total = BS accounts payable", ap_t, "ap", "ap_aging")):
    if not OPT[role]:
        skip(cid, nm, role); continue
    d = t - bs_sum({cat}, cur)
    add(cid, nm, "pass" if abs(d) <= TOL else ("warn" if abs(d) < MAT else "fail"),
        f"aging {t:,.0f} vs BS {bs_sum({cat}, cur):,.0f} (diff {d:,.0f})", blocking=abs(d) >= MAT, amount=d)

# ---- C13 bank = book cash (source of truth = bank)
if not banks:
    skip("C13", "Bank statements = book cash at month-end", "bank_statements")
bank_close = 0.0; detail = []
for p in banks:
    rows = W.csv(p)
    close = [r for r in rows if "closing" in r["Description"].lower()]
    v = num(close[-1]["Running Balance"]) if close else num(rows[-1]["Running Balance"])
    bank_close += v; detail.append(f"{os.path.basename(p)} {v:,.0f}")
book = bs_sum({"cash"}, cur)
d = book - bank_close
st = "pass" if abs(d) <= TOL else ("warn" if abs(d) < MAT else "fail")
if banks: add("C13", "Bank statements = book cash at month-end", st,
    f"bank {bank_close:,.0f} vs books {book:,.0f} -> difference {d:,.0f}" + (" (books higher: likely unbooked bank charges / receipts in transit)" if d > TOL else ""),
    blocking=st == "fail", amount=d,
    why="Cash is the source of truth (context). A reconciling difference must be named, not absorbed.")

# ---- C14 payroll register = payroll GL accounts (current month)
pdm = dm.get("payroll_department_map") or {}
if not OPT["payroll"]:
    skip("C14", "Payroll register = payroll accounts in GL (current month)", "payroll")
elif pdm:
    pr = W.csv("payroll"); bydep = defaultdict(float)
    label_cur = f"{['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(cur[5:])-1]} {cur[:4]}"
    for r in pr:
        if r["Pay Month"] == label_cur and r["Employee"] not in ("", "-"):
            bydep[r["Department"]] += num(r["Fully Loaded Cost"])
    b14 = []
    for dep, acct in pdm.items():
        g = gsum.get((acct, cur), 0)
        if abs(g - bydep.get(dep, 0)) > TOL:
            b14.append(f"{dep}: register {bydep.get(dep, 0):,.0f} vs GL {acct} {g:,.0f}")
    add("C14", "Payroll register = payroll accounts in GL (current month)", "warn" if b14 else "pass",
        "; ".join(b14) or f"{len(pdm)} departments tie", why="Headcount explanations must match booked payroll.")

# ---- C15 duplicate postings in current month GL
seen = defaultdict(list)
for r in gl:
    if r["Date"][:7] == cur and r.get("Reference"):
        key = (r["Counterparty"], r["Reference"], num(r.get("Debit")) - num(r.get("Credit")), r["Account"])
        seen[key].append(r["Journal No"])
dups = [(k, v) for k, v in seen.items() if len(v) > 1 and not k[1].startswith(("REV-", "PR-"))]
amt = sum(k[2] * (len(v) - 1) for k, v in dups)
add("C15", "No duplicate postings (same counterparty + reference + amount) in current month", "warn" if dups else "pass",
    "; ".join(f"{k[0]} ref {k[1]} {k[2]:,.0f} posted {len(v)}x ({', '.join(v)}) acct {k[3]}" for k, v in dups) or "none found",
    amount=amt or None, why="A duplicate is a books error: it inflates cost and AP. Not blocking for analysis, but must be corrected.")

# ---- C16 AR overdue
if not OPT["ar_aging"]:
    skip("C16", "AR overdue profile", "ar_aging")
over = [r for r in ar if num(r.get("Days Past Due")) > 0]
o60 = sum(num(r["Open Balance"]) for r in ar if num(r.get("Days Past Due")) > 60)
by_c = defaultdict(float)
for r in over:
    by_c[r["Customer"]] += num(r["Open Balance"])
top = sorted(by_c.items(), key=lambda x: -x[1])[:3]
if OPT["ar_aging"]: add("C16", "AR overdue profile", "warn" if o60 > 0 else "pass",
    f"overdue {sum(by_c.values()):,.0f}; >60 days {o60:,.0f}; top overdue: " + ", ".join(f"{c} {v:,.0f}" for c, v in top),
    amount=o60, why="Data is fine, but this is a business risk the analysis must address.")

blocked = any(c["blocking"] for c in checks)
res = dict(period=period, blocked=blocked,
           summary=dict(passed=sum(c["status"] == "pass" for c in checks), warnings=sum(c["status"] == "warn" for c in checks),
                        failed=sum(c["status"] == "fail" for c in checks), skipped=sum(c["status"] == "skip" for c in checks)),
           checks=checks)
dump(res, os.path.join(W.work, "01_intake_checks.json"))
icon = {"pass": "PASS", "warn": "WARN", "fail": "FAIL", "skip": "SKIP"}
lines = [f"# Intake checks — {period}", "", f"**Result: {'BLOCKED' if blocked else 'OK to proceed'}** — "
         f"{res['summary']['passed']} pass, {res['summary']['warnings']} warn, {res['summary']['failed']} fail, {res['summary']['skipped']} skipped (file not provided)", "",
         "| # | Check | Status | Detail |", "|---|---|---|---|"]
lines += [f"| {c['id']} | {c['check']} | {icon[c['status']]}{' (blocking)' if c['blocking'] else ''} | {c['detail']} |" for c in checks]
open(os.path.join(W.work, "01_intake_checks.md"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
sys.exit(2 if blocked else 0)
