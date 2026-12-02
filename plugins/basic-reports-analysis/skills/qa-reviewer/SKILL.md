---
name: qa-reviewer
description: Step 5 of the basic reports analysis — the gate between the model's explanations and the report. Runs deterministic checks on 04_insights.json (coverage, contradictions, amounts vs movements, classification traps, every number traced to source, every warning actioned), computes normalised EBITDA by script, and sends failures back to the insights step. Use when the orchestrator reaches QA or the user asks "check the analysis".
---

# QA Reviewer — the explanations must agree with the numbers

**Principle:** the agent that wrote an explanation is the worst reviewer of it. QA is a separate
step with its own rules, and most of those rules are code, so they cannot be talked around.

## Run

```
python3 <plugin root>/scripts/qa_checks.py "<company folder>" <YYYY-MM>
```

Exit 0 = PASS. Exit 3 = FAIL → go back to **insights-analyst**, fix only what is listed, re-run.
Maximum 2 fix loops; then the orchestrator builds a DRAFT report and lists what is still open.

Before the first fix, copy the failing draft and report into `02_working/<period>/_qa_loop/`
(`04_insights_v1_draft.json`, `05_qa_report_v1_FAIL.md`) — the audit trail shows what QA caught.

## The checks

| # | Check | Catches |
|---|---|---|
| Q0 | Each driver has id, line, account, amount, class, explanation, evidence | unsupported claims |
| Q1 | Drivers explain ≥ 80% of every material line | "revenue grew on new logos" with no amounts |
| Q2 | Material lines have an explanation that does not say "in line" | the "unusual / in line" contradiction |
| Q3 | Driver amounts ≤ the account's actual movement, same sign | invented or double-counted drivers |
| Q4 | New hires ≠ one-time; recurring history ≠ one-time; duplicates recorded as `error` | inflated normalised EBITDA |
| Q5 | Every $ and % in the narrative exists in the computed data | hallucinated or re-rounded numbers |
| Q6 | Every intake WARN, risk and error has an action | issues that silently disappear |
| Q7 | Executive summary 3–5 bullets, ≤ 60 words | walls of text |
| Q8 | Classifications follow the CFO-approved learned rules (`00_context/learned_rules.json`); an explicit `rule_override` with a reason becomes a WARN for the CFO | the same mistake repeated next month |
| Q9 | Every action from last month (`prior_actions`) has a follow-up with status and evidence | actions that silently disappear between months |

The script also computes the **EBITDA bridge in two steps** — the model never computes it:
1. **Reported → corrected:** add back drivers of class `error` (books mistakes). Until a correcting
   entry is booked, reported EBITDA itself is wrong; this is not "normalisation".
2. **Corrected → normalised:** remove the other classes in the context's `normalization_policy.exclude`
   (default `one_time`, `temporary`). Recurring, variable and timing items stay in.
Reconciling items found only by intake (e.g. an unbooked bank fee below materiality) stay in the
intake warnings with an action; they are not in the bridge.

## Your own review (after the script passes)

Read the insights once as a sceptical CFO and answer three questions in one line each:
1. Is any driver classified more favourably than the evidence allows?
2. Is there a material movement in `02_metrics.json` that no driver mentions?
3. Would the summary still be true if the one-time items were wrong?
If any answer is a concern, send it back to insights-analyst as a fix item, even though the script passed.
