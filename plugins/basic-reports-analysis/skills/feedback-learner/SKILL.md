---
name: feedback-learner
description: Step 8 of the basic reports analysis — closes the loop. Turns the CFO's sign-off feedback (06_cfo_feedback.json) into numbered proposals (learned classification rules, account-mapping fixes, known events for next month, candidates for new QA checks), asks the CFO to approve or reject each one, and writes only the approved ones into 00_context so the next run uses them. Also records the run in run_history.json. Use after the CFO has reviewed a report, or when the user says "apply the lessons", "learn from this month", "what did we learn", "update the rules".
---

# Feedback Learner — the model does not learn, the system does

**Principle:** a language model's weights never change between runs. What makes month 2 better
than month 1 is **written, approved memory**: the CFO's corrections become rules and context that the
next run reads, and QA enforces them (check Q8). Three things keep it safe:
1. **Proposals, not edits.** Nothing reaches `00_context/` without an explicit CFO decision.
2. **No silent loosening.** You never change a threshold, delete a rule, or edit a skill or script.
   Old rules are superseded, not deleted; new checks go to a backlog for the skill owner.
3. **Data beats rules.** A learned rule fixes a *classification*, never an amount. If the GL
   contradicts a rule next month, insights must say so (`rule_override` with a reason) and the CFO decides.

## Run

```
python3 <plugin root>/scripts/lessons.py "<company folder>" <YYYY-MM> propose
```
It reads `02_working/<period>/06_cfo_feedback.json` and writes `07_lessons.json` and `07_lessons.md`:
one proposal per structured feedback item, each with `decision: "pending"`.

| Feedback item | Proposal type | Lands in (after approval) |
|---|---|---|
| driver reclassified, or confirmed with "make it a rule" | `learned_rule` (account [+ counterparty] → class) | `00_context/learned_rules.json` |
| driver marked wrong, or something material missed | `qa_check_candidate` | `00_context/improvement_backlog.md` |
| account on the wrong P&L line | `account_mapping` | `00_context/data_map.json` |
| event expected next month | `known_event` | `00_context/known_events.md` |

## Your part (the model)

1. Read the free-text `comments` in the feedback. If one implies a lasting change not covered by a
   structured item, **add** a proposal to `07_lessons.json` with the same fields
   (`key`, `type`, `summary`, `reason`, `change`, `decision: "pending"`, `added_by: "model"`).
   Do not invent proposals the CFO did not ask for.
2. Sanity-check each `learned_rule` before showing it:
   - Is the scope too broad? If the account mixes counterparties (see `03_gl_drill.json`
     `counterparty_moves`) and the CFO talked about one of them, narrow the scope with `counterparty`.
   - Does it contradict another active rule or the intake evidence? Say so next to the proposal.
3. Show `07_lessons.md` to the CFO and ask for a decision **per proposal** in one message
   ("P1 yes, P2 no, P3 yes…"). Write each answer into `decision` (`approved` / `rejected`).
   No answer = stays `pending` (it is logged as OPEN, nothing is applied).
4. Apply:
   ```
   python3 <plugin root>/scripts/lessons.py "<company folder>" <YYYY-MM> apply
   ```
   It writes the approved changes, a dated entry in `00_context/context_log.md` (applied, rejected,
   open), and updates `02_working/run_history.json`.
5. Run the context validator from **finance-context-builder** (`validate_context.py`). It must print
   `CONTEXT VALID`; if a new rule names an unknown account, tell the CFO.

## Tell the user (at most 5 lines)

What was approved and where it was written, what was rejected, what stays open, and the learning
trend from `run_history.json` (CFO corrections, missed items and QA loops per month). Remind them
that the next run will enforce the new rules (QA Q8) and follow up last month's actions (QA Q9).

## Regression after a change

If a `qa_check_candidate` is implemented in code by the skill owner, re-run the golden dataset
(the demo company) and confirm it still finds every planted item and no new false findings appear.
