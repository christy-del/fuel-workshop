# Northwind Supplies: demo data

Everything in this folder is **fictional**. Northwind Supplies Inc. is a made-up industrial
supplies distributor in Columbus, Ohio. Every email address uses a reserved `.example` domain,
so nothing here can reach a real inbox.

Use it to build and test the automation before you point it at your own mailbox. Every email
comes with an **answer key**, so you can check your build against the expected result.

## What's here

| File / folder | What it is |
|---|---|
| `Northwind demo emails/` | **Drag this whole folder into Google Drive**, then use **AR Automation → Load demo data from Drive** in your Sheet. It holds the 20 remittance emails, a scheduled "Open Invoices" report email, the open invoices and the customer aliases |
| `Northwind_Open_Invoices.xlsx` / `.csv` | The AR aging as of 2 Oct 2026: 61 open items, $1.05M. This is the list remittances are matched against |
| `Customer_Aliases.csv` | Other names and email domains customers pay under |
| `AR Remittances/emails/` | The same 20 remittance emails (`R01.eml` … `R20.eml`), to open and read |
| `AR Remittances/attachments/` | The PDF and Excel remittances inside those emails |
| `AR Remittances/Answer_Key_AR.csv` | One row per remittance line, with the expected match, status and why |
| `Sample Exports/` | The same open invoices laid out the way different accounting systems export them. The script reads all of them as they are |
| `Related Use Cases/` | Demo emails and answer keys for five other finance inboxes |
| `Inbox_Index.csv` | Every demo email in one list: use case, sender, subject, date, attachments |

## The 20 remittances: what each one tests

Statuses: **Matched** · **Short-paid** (less than the open balance, with a reason) ·
**Needs review** (a person decides) · **Duplicate** (already logged) · **Not a remittance**.

| # | Scenario | Expected |
|---|---|---|
| R01 | One invoice, paid in full, PDF attached | Matched |
| R02 | Three invoices in one wire | Matched |
| R03 | No attachment; the details are in the email body | Matched |
| R04 | Customer deducted 6% for damaged goods | Short-paid |
| R05 | 2% early-pay discount taken (terms 2/10 net 30) | Short-paid |
| R06 | Customer paid $500 too much | Needs review |
| R07 | Invoice numbers written without the `INV-` prefix; payer shows as "HPL" | Matched (after cleanup + alias) |
| R08 | Customer quotes *their* PO numbers instead of our invoice numbers | Matched (via PO) |
| R09 | Pays an April invoice that was already settled in May | Needs review |
| R10 | Our own sales rep forwards R02 to the AR inbox | Duplicate |
| R11 | Parent company pays on behalf of the customer | Matched (via alias) |
| R12 | Credit memo netted against an invoice | Matched |
| R13 | Phone scan of a cheque stub, image only, no text | Matched |
| R14 | Remittance sent as an Excel file | Matched |
| R15 | Bank's automated ACH alert with the invoice buried in the addenda | Matched |
| R16 | Twelve invoices in one payment | Matched |
| R17 | Customer asks for a statement: not a payment | Not a remittance |
| R18 | "We sent $34,221.27" with no invoice detail | Needs review (with a suggested pair of invoices) |
| R19 | Agreed instalment, 1 of 2 | Short-paid |
| R20 | Payment meant for a *different* company called Northwind | Needs review |

A correct build gets **20 out of 20**.

> Use a **test** Gmail account, never your live AR inbox, until the build scores 20/20.
