#!/usr/bin/env python3
"""Scan a company workspace's 01_inputs/<period>/ folder and propose a data map.

Usage:  python3 scan_inputs.py <workspace_dir> <YYYY-MM>
Writes: <workspace>/00_context/_scan.json   and prints a short human summary.

It never guesses silently: every suggestion carries `confidence` (high/low) and every
low-confidence item is listed under `questions_for_cfo`.
"""
import csv, glob, json, os, re, sys
from collections import Counter

MONTH_RE = re.compile(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[ \-']?(\d{2}|\d{4})$", re.I)
ACCT_RE = re.compile(r"^\s*(\d{3,5})\s+(.+?)\s*$")

KEYWORDS = [  # (category, keywords) checked in order
    ("da", ["depreciation", "amortization", "amortisation"]),
    ("interest", ["interest"]),
    ("tax", ["income tax", "corporate tax"]),
    ("revenue", ["revenue", "sales income", "subscription", "fees income"]),
    ("cogs", ["cost of", "cogs", "hosting", "support payroll", "migration"]),
    ("sm", ["sales", "marketing", "advertis", "commission", "events"]),
    ("rnd", ["engineering", "r&d", "research", "dev tools", "development", "product"]),
    ("ga", ["g&a", "rent", "office", "professional fees", "legal", "accounting", "insurance", "payroll tax"]),
]
BS_KEYWORDS = [
    ("cash", ["bank", "cash", "operating", "savings", "checking"]),
    ("ar", ["receivable"]), ("prepaid", ["prepaid"]), ("fixed_assets", ["fixed asset", "equipment", "property"]),
    ("ap", ["payable"]), ("accrued", ["accrued"]), ("deferred_revenue", ["deferred revenue", "unearned"]),
    ("debt", ["loan", "debt", "credit line", "notes payable"]), ("equity", ["capital", "retained", "equity", "stock"]),
]


def pattern(fname):
    p = re.sub(r"\d{4}-\d{2}(-\d{2})?", "*", fname)
    p = re.sub(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\d{2}", "*", p)
    p = re.sub(r"\d{2,4}", "*", p)
    return re.sub(r"\*[-_]*\*", "*", p)


def suggest(name, code, table, ranges):
    low = name.lower()
    for cat, kws in table:
        if any(k in low for k in kws):
            return cat, "high"
    for lo, hi, cat in ranges:
        if lo <= int(code) <= hi:
            return cat, "low"
    return None, "low"


PL_RANGES = [(4000, 4999, "revenue"), (5000, 5999, "cogs"), (6000, 7999, "opex_unknown"), (8000, 8999, "other")]
BS_RANGES = [(1000, 1199, "cash"), (1200, 1299, "ar"), (1300, 1499, "prepaid"), (1500, 1999, "fixed_assets"),
             (2000, 2099, "ap"), (2100, 2199, "accrued"), (2200, 2299, "deferred_revenue"), (2300, 2999, "debt"),
             (3000, 3999, "equity")]


def scan_xlsx(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True, read_only=True)
    out = {"sheets": {}}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hdr_idx, months = None, []
        for k, r in enumerate(rows[:15]):
            ms = [str(c) for c in r if c is not None and MONTH_RE.match(str(c).strip())]
            if len(ms) >= 3:
                hdr_idx, months = k, ms
                break
        accts = []
        for r in rows[(hdr_idx or 0) + 1:]:
            if r and r[0] is not None:
                m = ACCT_RE.match(str(r[0]))
                if m:
                    accts.append((m.group(1), m.group(2)))
        low = ws.title.lower()
        kind = "pl" if ("profit" in low or "p&l" in low or "income" in low) else \
               "bs" if "balance" in low else "cf" if "cash" in low else "unknown"
        out["sheets"][ws.title] = {"kind": kind, "header_row": (hdr_idx + 1) if hdr_idx is not None else None,
                                   "months": months, "first_month": months[0] if months else None,
                                   "last_month": months[-1] if months else None, "n_months": len(months),
                                   "has_total_column": any(str(c).strip().lower() == "total" for c in (rows[hdr_idx] if hdr_idx is not None else [])),
                                   "accounts": accts}
    return out


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f))


def classify_csv(rows):
    h = [c.strip().lower() for c in rows[0]] if rows else []
    s = " | ".join(h)
    if "employee" in s and "department" in s:
        return "payroll"
    if "running balance" in s or ("description" in s and "amount" in s and "date" in s):
        return "bank_statement"
    if "customer" in s and ("days past due" in s or "open balance" in s):
        return "ar_aging"
    if "vendor" in s and "open balance" in s:
        return "ap_aging"
    if "account" in s and ("debit" in s or "credit" in s):
        return "gl_detail"
    if "customer" in s and sum(1 for c in rows[0] if MONTH_RE.match(c.strip())) >= 3:
        return "revenue_by_customer"
    return "unknown"


def main(ws_dir, period):
    inp = os.path.join(ws_dir, "01_inputs", period)
    if not os.path.isdir(inp):
        sys.exit(f"STOP: folder not found: {inp}")
    files = sorted(f for f in os.listdir(inp) if not f.startswith(".") and f.lower() != "readme.md")
    res = {"workspace": os.path.abspath(ws_dir), "period": period, "files": [], "roles": {},
           "pl_accounts": [], "bs_accounts": [], "payroll": {}, "customers": {}, "questions_for_cfo": []}
    for f in files:
        p = os.path.join(inp, f)
        entry = {"file": f, "pattern": pattern(f), "bytes": os.path.getsize(p)}
        if f.lower().endswith((".xlsx", ".xlsm")):
            x = scan_xlsx(p)
            kinds = {v["kind"] for v in x["sheets"].values()}
            entry["role"] = "financial_statements" if {"pl", "bs"} <= kinds else "unknown_workbook"
            entry["sheets"] = {k: {kk: vv for kk, vv in v.items() if kk != "accounts"} for k, v in x["sheets"].items()}
            for sname, v in x["sheets"].items():
                if v["kind"] == "pl":
                    for code, name in v["accounts"]:
                        cat, conf = suggest(name, code, KEYWORDS, PL_RANGES)
                        res["pl_accounts"].append({"code": code, "name": name, "suggested": cat, "confidence": conf})
                elif v["kind"] == "bs":
                    for code, name in v["accounts"]:
                        cat, conf = suggest(name, code, BS_KEYWORDS, BS_RANGES)
                        res["bs_accounts"].append({"code": code, "name": name, "suggested": cat, "confidence": conf})
        elif f.lower().endswith(".csv"):
            rows = read_csv(p)
            top = " ".join(" ".join(r) for r in rows[:6]).lower()
            hdr = next((k for k, r in enumerate(rows[:15]) if sum(1 for c in r if MONTH_RE.match(c.strip())) >= 3), None)
            kind = None
            if hdr is not None:
                kind = "cf" if "cash flow" in top else "pl" if ("profit" in top or "income statement" in top or "p&l" in top) else \
                       "bs" if "balance" in top else None
                if kind in ("pl", "bs") and not any(ACCT_RE.match(r[0]) for r in rows[hdr + 1:] if r):
                    kind = None
            if kind:
                months = [c for c in rows[hdr] if MONTH_RE.match(c.strip())]
                entry.update(role=f"{kind}_statement", header_row=hdr + 1, n_months=len(months),
                             first_month=months[0], last_month=months[-1],
                             has_total_column=any(c.strip().lower() == "total" for c in rows[hdr]))
                for r in rows[hdr + 1:]:
                    m = ACCT_RE.match(r[0]) if r else None
                    if m and kind in ("pl", "bs"):
                        cat, conf = suggest(m.group(2), m.group(1), KEYWORDS if kind == "pl" else BS_KEYWORDS,
                                            PL_RANGES if kind == "pl" else BS_RANGES)
                        res[f"{kind}_accounts"].append({"code": m.group(1), "name": m.group(2), "suggested": cat, "confidence": conf})
                res["files"].append(entry)
                res["roles"].setdefault(entry["role"], []).append(f)
                continue
            role = classify_csv(rows)
            entry.update(role=role, columns=rows[0] if rows else [], data_rows=max(0, len(rows) - 1))
            if role == "payroll":
                hi = {c.lower(): k for k, c in enumerate(rows[0])}
                cnt = Counter((r[hi["pay month"]], r[hi["department"]]) for r in rows[1:] if r[hi["employee"]] not in ("", "-"))
                res["payroll"] = {f"{m} | {d}": n for (m, d), n in sorted(cnt.items())}
                notes = [r[hi["note"]] for r in rows[1:] if "note" in hi and r[hi["note"]]]
                res["payroll_notes"] = sorted(Counter(notes).items())
            if role == "revenue_by_customer":
                hi = {c.lower(): k for k, c in enumerate(rows[0])}
                res["customers"] = {"count_rows": len(rows) - 1,
                                    "billing_types": dict(Counter(r[hi["billing"]] for r in rows[1:])) if "billing" in hi else {}}
            if role == "gl_detail":
                d = [r[0] for r in rows[1:] if r]
                entry["date_range"] = [min(d), max(d)] if d else None
        else:
            entry["role"] = "unsupported_format"
        res["files"].append(entry)
        res["roles"].setdefault(entry.get("role", "unknown"), []).append(f)

    for a in res["pl_accounts"] + res["bs_accounts"]:
        if a["confidence"] == "low" or a["suggested"] in (None, "opex_unknown", "other"):
            res["questions_for_cfo"].append(f"Account {a['code']} {a['name']}: which category? (suggested: {a['suggested']})")
    if "financial_statements" in res["roles"]:
        for k in ("pl", "bs", "cf"):
            res["roles"].setdefault(f"{k}_statement", res["roles"]["financial_statements"])
    for need in ("pl_statement", "bs_statement", "cf_statement", "gl_detail"):
        if need not in res["roles"]:
            res["questions_for_cfo"].append(f"REQUIRED: no file recognised as {need}. Where is it? The analysis cannot run without it.")
    for need in ("revenue_by_customer", "ar_aging", "ap_aging", "payroll", "bank_statement"):
        if need not in res["roles"]:
            res["questions_for_cfo"].append(f"Optional: no file recognised as {need}. Is it somewhere else, or not available? "
                                            f"(If not available, the checks that need it are skipped and the report says so.)")
    for r, fs in res["roles"].items():
        if r == "unknown" or r.startswith("unknown") or r == "unsupported_format":
            res["questions_for_cfo"].append(f"Could not recognise: {fs}. What are they?")

    os.makedirs(os.path.join(ws_dir, "00_context"), exist_ok=True)
    out = os.path.join(ws_dir, "00_context", "_scan.json")
    with open(out, "w") as f:
        json.dump(res, f, indent=1)
    print(f"Scanned {len(files)} files in {inp}")
    for r, fs in sorted(res["roles"].items()):
        print(f"  {r:22} {', '.join(fs)}")
    print(f"P&L accounts: {len(res['pl_accounts'])}, BS accounts: {len(res['bs_accounts'])}")
    print(f"Open questions for CFO: {len(res['questions_for_cfo'])}")
    for q in res["questions_for_cfo"]:
        print("  - " + q)
    print(f"Full scan -> {out}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
