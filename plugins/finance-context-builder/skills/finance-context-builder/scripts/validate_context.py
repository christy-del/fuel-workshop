#!/usr/bin/env python3
"""Validate 00_context/ before any workflow is allowed to use it.

Usage:  python3 validate_context.py <workspace_dir> <YYYY-MM>
Exit code 0 = valid, 1 = invalid (problems printed). Writes nothing.
"""
import glob, json, os, sys

PL_CATS = {"revenue", "cogs", "sm", "rnd", "ga", "da", "interest", "tax", "other_income_expense"}
BS_CATS = {"cash", "ar", "prepaid", "fixed_assets", "other_current_assets", "other_assets", "ap", "accrued",
           "deferred_revenue", "debt", "other_current_liabilities", "other_liabilities", "equity"}
ROLES_SINGLE = ["gl_detail", "revenue_by_customer", "ar_aging", "ap_aging", "payroll"]
OPTIONAL = {"revenue_by_customer", "ar_aging", "ap_aging", "payroll", "bank_statements"}   # GL + statements are required
NORM_CLASSES = {"one_time", "temporary", "error", "recurring", "variable", "timing"}


def main(ws, period):
    ctx = os.path.join(ws, "00_context")
    errs, warns = [], []
    need = ["company_profile.md", "data_map.json", "thresholds.json", "known_events.md", "context_log.md"]
    for f in need:
        if not os.path.exists(os.path.join(ctx, f)):
            errs.append(f"missing 00_context/{f}")
    if errs:
        return report(errs, warns)
    dm = json.load(open(os.path.join(ctx, "data_map.json")))
    th = json.load(open(os.path.join(ctx, "thresholds.json")))
    inp = os.path.join(ws, "01_inputs", period)

    files = dm.get("files", {})
    unavailable = dm.get("unavailable") or {}
    for role in ROLES_SINGLE:
        pat = files.get(role)
        if not pat:
            if role in OPTIONAL and role in unavailable:
                warns.append(f"{role} not provided ({unavailable[role]}) - the checks that need it will be skipped")
            elif role in OPTIONAL:
                errs.append(f"data_map.files.{role} not set: give a pattern, or null + a reason in data_map.unavailable.{role}")
            else:
                errs.append(f"data_map.files.{role} not set - required")
            continue
        hits = glob.glob(os.path.join(inp, pat))
        if len(hits) != 1:
            errs.append(f"data_map.files.{role} pattern '{pat}' matches {len(hits)} files in 01_inputs/{period} (need exactly 1)")
    banks = files.get("bank_statements") or []
    if not banks:
        if "bank_statements" in unavailable:
            warns.append(f"bank_statements not provided ({unavailable['bank_statements']}) - bank vs books check will be skipped")
        else:
            errs.append("data_map.files.bank_statements: list at least one pattern, or [] + a reason in data_map.unavailable.bank_statements")
    for pat in banks:
        if len(glob.glob(os.path.join(inp, pat))) != 1:
            errs.append(f"bank pattern '{pat}' does not match exactly 1 file")
    st = files.get("statements")
    if st:
        for k in ("pl", "bs", "cf"):
            if not st.get(k) or len(glob.glob(os.path.join(inp, st[k]))) != 1:
                errs.append(f"data_map.files.statements.{k} must match exactly 1 file")
    else:
        if not files.get("financial_statements") or len(glob.glob(os.path.join(inp, files["financial_statements"]))) != 1:
            errs.append("set data_map.files.statements {pl,bs,cf} (CSV) or files.financial_statements (xlsx) + sheets")
        for k in ("pl", "bs", "cf"):
            if not dm.get("sheets", {}).get(k):
                errs.append(f"data_map.sheets.{k} missing")

    plm, bsm = dm.get("pl_mapping", {}), dm.get("bs_mapping", {})
    for code, cat in plm.items():
        if cat not in PL_CATS:
            errs.append(f"pl_mapping {code} -> '{cat}' is not one of {sorted(PL_CATS)}")
    for code, cat in bsm.items():
        if cat not in BS_CATS:
            errs.append(f"bs_mapping {code} -> '{cat}' is not one of {sorted(BS_CATS)}")
    scan_p = os.path.join(ctx, "_scan.json")
    if os.path.exists(scan_p):
        scan = json.load(open(scan_p))
        for a in scan.get("pl_accounts", []):
            if a["code"] not in plm:
                errs.append(f"P&L account {a['code']} {a['name']} is not mapped")
        for a in scan.get("bs_accounts", []):
            if a["code"] not in bsm:
                errs.append(f"BS account {a['code']} {a['name']} is not mapped")
    else:
        warns.append("_scan.json not found - cannot confirm every account is mapped")
    if not dm.get("payroll_department_map"):
        warns.append("payroll_department_map missing - payroll tie-out will be skipped")
    sot = dm.get("source_of_truth", {})
    for k in ("cash", "pl_bs"):
        if k not in sot:
            errs.append(f"data_map.source_of_truth.{k} missing")

    m = th.get("materiality", {})
    for k in ("mom_pct", "mom_abs"):
        if not isinstance(m.get(k), (int, float)):
            errs.append(f"thresholds.materiality.{k} must be a number")
    if th.get("archetype") not in ("saas", "services", "ecommerce", "marketplace", "other"):
        errs.append("thresholds.archetype must be saas|services|ecommerce|marketplace|other")
    pol = th.get("normalization_policy", {})
    for k in ("exclude", "include"):
        bad = set(pol.get(k, [])) - NORM_CLASSES
        if bad or not pol.get(k):
            errs.append(f"thresholds.normalization_policy.{k} invalid: {bad or 'empty'}")
    if th.get("runway_basis") not in ("trailing_3m", "trailing_6m", "trailing_12m"):
        errs.append("thresholds.runway_basis must be trailing_3m|trailing_6m|trailing_12m")
    bm = th.get("benchmarks", {})
    for key in ("gross_margin_pct", "ebitda_margin_pct", "opex_pct_rev", "dso_days", "current_ratio", "debt_to_equity", "runway_months"):
        if key not in bm:
            errs.append(f"thresholds.benchmarks.{key} missing")
    # closed loop: CFO-approved learned rules (optional file)
    lr_p = os.path.join(ctx, "learned_rules.json")
    if os.path.exists(lr_p):
        try:
            lr = json.load(open(lr_p))
        except json.JSONDecodeError as ex:
            errs.append(f"learned_rules.json is not valid JSON: {ex}")
            lr = {"rules": []}
        known_accts = set(dm.get("pl_mapping", {})) | set(dm.get("bs_mapping", {}))
        ids = set()
        for r in lr.get("rules", []):
            rid = r.get("id", "?")
            if rid in ids:
                errs.append(f"learned_rules: duplicate id {rid}")
            ids.add(rid)
            if r.get("classification") not in NORM_CLASSES:
                errs.append(f"learned_rules {rid}: classification '{r.get('classification')}' invalid")
            acct = str(r.get("scope", {}).get("account", ""))
            if not acct:
                errs.append(f"learned_rules {rid}: scope.account missing")
            elif acct not in known_accts:
                warns.append(f"learned_rules {rid}: account {acct} is not in data_map (renamed or retired?)")
            if not r.get("source") or not r.get("approved_at"):
                errs.append(f"learned_rules {rid}: source and approved_at are required (CFO approval trail)")
    log = open(os.path.join(ctx, "context_log.md")).read()
    if period not in log and period.replace("-", "") not in log:
        warns.append(f"context_log.md has no entry mentioning {period}")
    return report(errs, warns)


def report(errs, warns):
    for w in warns:
        print("WARN  " + w)
    for e in errs:
        print("ERROR " + e)
    print("CONTEXT VALID" if not errs else f"CONTEXT INVALID ({len(errs)} errors)")
    return 0 if not errs else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
