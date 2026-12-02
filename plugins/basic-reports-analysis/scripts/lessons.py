#!/usr/bin/env python3
"""Closed loop: turn the CFO's review of a run into CFO-approved changes for the next run.

Usage:
  python3 lessons.py <company_folder> <YYYY-MM> propose   # 06_cfo_feedback.json -> 07_lessons.json/.md
  python3 lessons.py <company_folder> <YYYY-MM> apply     # approved proposals -> 00_context, history
  python3 lessons.py <company_folder> <YYYY-MM> history   # (re)record this run in 02_working/run_history.json

propose  is deterministic: every structured feedback item becomes one proposal with decision "pending".
         The model may ADD proposals (e.g. from free-text comments) using the same schema; re-running
         propose keeps every decision already taken and every proposal the model added.
apply    applies only proposals with decision "approved" that are not applied yet, and never:
         loosens a threshold, edits a skill or script, or deletes a rule (old rules are superseded).
Exit 0 = ok, 1 = nothing to do / missing file.
"""
import json, os, sys
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fin_io import load_json, dump

CLASSES = {"one_time", "temporary", "recurring", "variable", "timing", "error"}
TODAY = date.today().isoformat()

if len(sys.argv) < 4 or sys.argv[3] not in ("propose", "apply", "history"):
    sys.exit(__doc__)
ws, period, mode = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
ctx = os.path.join(ws, "00_context")
work = os.path.join(ws, "02_working", period)
FB_P = os.path.join(work, "06_cfo_feedback.json")
LS_P = os.path.join(work, "07_lessons.json")


def write_md(L):
    md = [f"# Lessons from the {period} run", "",
          "Each proposal needs a CFO decision (approved / rejected). Nothing reaches 00_context without it.", "",
          "| # | Type | Proposed change | Why (from feedback) | Decision |", "|---|---|---|---|---|"]
    for p in L["proposals"]:
        md.append(f"| {p['id']} | {p['type']} | {p['summary']} | {p['reason']} | {p['decision']}"
                  f"{' (applied)' if p.get('applied') else ''} |")
    open(os.path.join(work, "07_lessons.md"), "w").write("\n".join(md) + "\n")


# ------------------------------------------------------------------ propose
def propose():
    fb = load_json(FB_P)
    if not fb:
        sys.exit(f"no {os.path.relpath(FB_P, ws)} - collect the CFO review first")
    ins = load_json(os.path.join(work, "04_insights.json"), {})
    drv = {d["id"]: d for d in ins.get("drivers", [])}
    old = load_json(LS_P, {"proposals": []})
    keep = {p["key"]: p for p in old["proposals"]}
    props = []

    def add(key, ptype, summary, reason, change):
        p = keep.pop(key, None) or dict(key=key, decision="pending")
        p.update(type=ptype, summary=summary, reason=reason, change=change)
        props.append(p)

    for f in fb.get("drivers", []):
        d = drv.get(f.get("id"), {})
        if f.get("verdict") in ("reclassify", "correct") and (f.get("verdict") == "reclassify" or f.get("make_rule")):
            nc = f.get("new_classification") or d.get("classification")
            if nc not in CLASSES:
                continue
            scope = {"account": str(d.get("account", f.get("account", "")))}
            if f.get("counterparty"):
                scope["counterparty"] = f["counterparty"]
            if f.get("make_rule", f.get("verdict") == "reclassify"):
                who = f" / {scope['counterparty']}" if "counterparty" in scope else ""
                add(f"rule:{scope['account']}:{scope.get('counterparty', '')}", "learned_rule",
                    f"Account {scope['account']}{who}: always classify as {nc}",
                    (f"{f['id']} was {d.get('classification', '?')}, CFO: {f.get('comment', 'reclassify')}" if f["verdict"] == "reclassify"
                     else f"{f['id']} confirmed by CFO as a standing rule: {f.get('comment', '')}"),
                    dict(scope=scope, classification=nc, note=f.get("comment", "")))
        elif f.get("verdict") == "wrong":
            add(f"qa:{f.get('id')}", "qa_check_candidate",
                f"New QA check so a driver like {f.get('id')} cannot pass again",
                f"CFO marked {f.get('id')} wrong: {f.get('comment', '')}",
                dict(text=f"{f.get('id')} ({d.get('account', '?')}, {d.get('classification', '?')}): {f.get('comment', '')}"))
    for i, m in enumerate(fb.get("missed", []), 1):
        add(f"missed:{m.get('account', '')}:{m.get('what', '')[:40]}", "qa_check_candidate",
            f"Catch '{m.get('what', '')}' automatically next time",
            f"CFO found it, the workflow did not: {m.get('comment', '')}",
            dict(text=f"Missed in {period}: {m.get('what', '')} (account {m.get('account', '?')}, {m.get('amount', '?')})"))
        if m.get("classification") in CLASSES and m.get("account") and m.get("make_rule"):
            scope = {"account": str(m["account"])}
            if m.get("counterparty"):
                scope["counterparty"] = m["counterparty"]
            add(f"rule:{scope['account']}:{scope.get('counterparty', '')}", "learned_rule",
                f"Account {scope['account']}: classify as {m['classification']}", f"missed item: {m.get('what', '')}",
                dict(scope=scope, classification=m["classification"], note=m.get("comment", "")))
    for a in fb.get("account_mapping", []):
        add(f"map:{a['account']}", "account_mapping", f"Map account {a['account']} to {a['category']}",
            a.get("comment", "CFO correction"), dict(account=str(a["account"]), category=a["category"]))
    for k in fb.get("known_events", []):
        add(f"event:{k.get('event', '')[:40]}", "known_event",
            f"Known event for {k.get('period', 'next period')}: {k.get('event', '')} ({k.get('class', '?')})",
            "CFO told us at sign-off", dict(k))
    # proposals the model added by hand (no deterministic key match) are kept as they are
    props += [p for p in keep.values() if p.get("added_by") == "model" or p.get("decision") != "pending"]
    for i, p in enumerate(props, 1):
        p["id"] = f"P{i}"
    L = dict(period=period, created=old.get("created", TODAY), proposals=props)
    dump(L, LS_P)
    write_md(L)
    print(f"{len(props)} proposals -> 02_working/{period}/07_lessons.json/.md (decision: pending)")
    for p in props:
        print(f"  {p['id']} [{p['type']}] {p['summary']}  <- {p['reason']}")


# ------------------------------------------------------------------ apply
def apply():
    L = load_json(LS_P)
    if not L:
        sys.exit("no 07_lessons.json - run propose first")
    todo = [p for p in L["proposals"] if p["decision"] == "approved" and not p.get("applied")]
    rej = [p for p in L["proposals"] if p["decision"] == "rejected" and not p.get("logged")]
    pend = [p for p in L["proposals"] if p["decision"] == "pending"]
    rules_p = os.path.join(ctx, "learned_rules.json")
    R = load_json(rules_p, {"rules": []})
    changed = []
    for p in todo:
        c = p["change"]
        if p["type"] == "learned_rule":
            for r in R["rules"]:
                if r.get("status", "active") == "active" and r["scope"] == c["scope"]:
                    r["status"], r["superseded_on"] = "superseded", TODAY
            rid = f"R{len(R['rules']) + 1}"
            R["rules"].append(dict(id=rid, scope=c["scope"], classification=c["classification"], note=c.get("note", ""),
                                   source=f"CFO feedback {period} ({p['id']})", approved_at=TODAY, status="active"))
            changed.append(f"learned_rules.json: {rid} {p['summary']}")
        elif p["type"] == "account_mapping":
            dmp = os.path.join(ctx, "data_map.json")
            dm = load_json(dmp)
            kind = "pl_mapping" if c["account"] in dm.get("pl_mapping", {}) or c["category"] in (
                "revenue", "cogs", "sm", "rnd", "ga", "da", "interest", "tax", "other_income") else "bs_mapping"
            old = dm.setdefault(kind, {}).get(c["account"])
            dm[kind][c["account"]] = c["category"]
            dump(dm, dmp)
            changed.append(f"data_map.json: {kind} {c['account']} {old} -> {c['category']}")
        elif p["type"] == "known_event":
            kp = os.path.join(ctx, "known_events.md")
            txt = open(kp).read() if os.path.exists(kp) else "# Known events\n"
            head = "## Upcoming / standing events (from lessons)"
            if head not in txt:
                txt += f"\n{head}\n\n| Period | Event | Amount | Account(s) | Class | Source |\n|---|---|---|---|---|---|\n"
            txt += (f"| {c.get('period', '')} | {c.get('event', '')} | {c.get('amount', '')} | {c.get('account', '')} | "
                    f"{c.get('class', '')} | CFO at {period} sign-off ({p['id']}) |\n")
            open(kp, "w").write(txt)
            changed.append(f"known_events.md: {p['summary']}")
        elif p["type"] == "qa_check_candidate":
            bp = os.path.join(ctx, "improvement_backlog.md")
            txt = open(bp).read() if os.path.exists(bp) else (
                "# Improvement backlog\nCandidates for new QA / intake checks. The skill owner implements them in code "
                "and re-runs the golden dataset; agents never change checks themselves.\n\n"
                "| Added | From | Candidate | Status |\n|---|---|---|---|\n")
            txt += f"| {TODAY} | {period} {p['id']} | {c['text']} | open |\n"
            open(bp, "w").write(txt)
            changed.append(f"improvement_backlog.md: {p['summary']}")
        p["applied"], p["applied_at"] = True, TODAY
    dump(R, rules_p) if any(p["type"] == "learned_rule" for p in todo) or not os.path.exists(rules_p) else None
    for p in rej:
        p["logged"] = True
    log = [f"\n## {TODAY} — lessons from the {period} run (CFO-approved)"]
    log += [f"- {x}" for x in changed] or ["- no approved changes"]
    log += [f"- rejected by CFO: {p['id']} {p['summary']}" for p in rej]
    log += [f"- OPEN (no decision yet): {p['id']} {p['summary']}" for p in pend]
    if changed or rej:   # re-running apply with nothing new must not add empty log entries
        with open(os.path.join(ctx, "context_log.md"), "a") as f:
            f.write("\n".join(log) + "\n")
    dump(L, LS_P)
    write_md(L)
    print(f"applied {len(todo)}, rejected {len(rej)}, pending {len(pend)}")
    for x in changed:
        print("  " + x)
    history()


# ------------------------------------------------------------------ history
def history():
    J = lambda f, d=None: load_json(os.path.join(work, f), d)
    I, Q, N, FB, L = J("01_intake_checks.json", {}), J("05_qa_report.json", {}), J("04_insights.json", {}), J("06_cfo_feedback.json", {}), J("07_lessons.json", {"proposals": []})
    loops_dir = os.path.join(work, "_qa_loop")
    loops = len([f for f in os.listdir(loops_dir) if "FAIL" in f and f.endswith(".json")]) if os.path.isdir(loops_dir) else 0
    R = load_json(os.path.join(ctx, "learned_rules.json"), {"rules": []})
    row = dict(period=period, recorded=TODAY,
               intake=I.get("summary", {}), qa_status=Q.get("status"), qa_fix_loops=loops,
               drivers=len(N.get("drivers", [])),
               cfo_corrections=sum(1 for d in FB.get("drivers", []) if d.get("verdict") in ("reclassify", "wrong")),
               cfo_missed=len(FB.get("missed", [])), signoff=FB.get("signoff", "pending"),
               learned_rules_applied=len(Q.get("learned_rules_applied", [])),
               proposals_approved=sum(p["decision"] == "approved" for p in L["proposals"]),
               proposals_rejected=sum(p["decision"] == "rejected" for p in L["proposals"]),
               active_rules=sum(r.get("status", "active") == "active" for r in R["rules"]))
    hp = os.path.join(ws, "02_working", "run_history.json")
    H = load_json(hp, {"runs": []})
    H["runs"] = [r for r in H["runs"] if r["period"] != period] + [row]
    H["runs"].sort(key=lambda r: r["period"])
    dump(H, hp)
    print(f"run_history.json: {period} -> corrections {row['cfo_corrections']}, missed {row['cfo_missed']}, "
          f"QA loops {loops}, active rules {row['active_rules']}")


{"propose": propose, "apply": apply, "history": history}[mode]()
