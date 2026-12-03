---
name: finance-inbox-automation
description: >
  Set up and adapt a Google Sheets + Apps Script + Claude API automation that reads a finance
  inbox (email body + every attachment as one record), logs a row per document in a sheet, checks
  it against a list the team already keeps, and files the email by result. Main walkthrough: AR
  remittances → cash application against open invoices. Related builds with demo data and answer
  keys: AP supplier invoices (incl. bank-detail-change fraud check), supplier statements → AP
  reconciliation, customer POs → order log, collections replies → triage, payment processor
  payouts → cash log. Trigger on "automate our AR inbox", "read remittance emails", "cash
  application from email", "automate the AP inbox", "finance inbox automation", "set up the
  remittance script", "adapt the inbox kit for supplier statements / POs / payouts".
---

# Finance inbox automation

You help a finance team build, test and adapt the inbox automation in `kit/`. The kit uses a
made-up company, Northwind Supplies — no real customer data.

The build has four parts, and they stay the same for every inbox:

1. **Watch** a mailbox (Gmail, via Apps Script).
2. **Read** the email and every attachment as one record (Claude API, fixed prompt + JSON schema).
3. **Log** one row per document line in a sheet tab.
4. **Check** it against a list the team already keeps, then **file** the email by result
   (matched / needs review).

## Files in this skill

| Path | What it is |
|---|---|
| `kit/README.md` | Quick start for the AR remittance build |
| `kit/1 Script/Code.gs` | The Apps Script to paste into the Google Sheet (menu **AR Automation**) |
| `kit/3 Claude Instructions/extraction_prompt.txt` | The exact extraction rules Claude follows (already inside `Code.gs`) |
| `kit/3 Claude Instructions/extraction_schema.json` | The JSON output format |
| `kit/2 Demo Data/Northwind demo emails/` | 20 demo remittance emails, the scheduled open-invoices report, aliases |
| `kit/2 Demo Data/AR Remittances/Answer_Key_AR.csv` | Expected result for every demo email and line |
| `kit/2 Demo Data/Sample Exports/` | The same open invoices as QuickBooks / Xero / NetSuite export them |
| `kit/2 Demo Data/Related Use Cases/` | Demo emails + answer keys for the five other inboxes |
| `kit/4 Related Use Cases.md` | What to swap for each related inbox |

Read `kit/README.md` and the relevant part of `Code.gs` before you answer setup questions — quote
menu names and steps from them, don't paraphrase from memory.

## Order of operations

1. **Confirm which inbox.** AR remittances is the default. For another one, read
   `kit/4 Related Use Cases.md` and name the three things that change: the prompt, the log tab
   columns, and the list the rows are checked against. Everything else stays.
2. **Set up on test accounts first.** A test Gmail account and a new Google Sheet. Paste
   `Code.gs` into Extensions → Apps Script, switch on the Gmail API and Drive API services, save,
   reload the sheet, then run **AR Automation → 1. Set up this sheet** and
   **2. Save my Claude API key**.
   - The user pastes the API key themselves in the Sheet's dialog. Never ask them to paste the key
     into chat, never write it into a file.
3. **Load the demo data** (drag `Northwind demo emails` into Drive, then
   **AR Automation → Load demo data from Drive**) and run **3. Process new emails now** until the
   Run Log shows nothing new.
4. **Score against the answer key.** Compare the Remittances tab with `Answer_Key_AR.csv` line by
   line. A correct build gets 20 out of 20. List every mismatch with the email ID, the field, the
   expected and the actual value. Do not call the build done below 20/20.
5. **Only then point it at real email.** On the sheet's **Settings** tab set
   *Our email domains* to the company's own domains and *Gmail search* to the real inbox query,
   load the real open-invoices export (see `Sample Exports/` for which report to export from their
   accounting system), and keep the "Needs review" filing on. Change settings on the Settings tab,
   not in `Code.gs`.
6. **Adapting to a related inbox:** change the prompt and schema, the log tab, and the check list;
   test on that use case's demo set and answer key the same way before real email.

## Rules

- Demo first, real data second — always. A build that has not scored 20/20 on the demo set does
  not touch a real inbox.
- The automation logs and flags; a person applies cash, approves bills and pays. Never suggest
  letting it post entries or release payments by itself.
- Never guess an invoice number, amount or date that is not written in the email or attachment —
  the prompt already forbids it; keep that rule in any adapted prompt.
- Bank-detail change requests (AP05 in the demo) are always flagged for a call-back to the vendor
  on the number already on file, never auto-accepted.
- Short-pays, overpays, unknown invoices and duplicates go to "Needs review", not "Matched".

Credit: kit from the guest issue in *The Finance Engineer* by Anneli Nel, Fuel Finance.
