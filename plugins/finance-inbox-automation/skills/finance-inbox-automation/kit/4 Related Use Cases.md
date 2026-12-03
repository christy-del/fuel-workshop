# One machine, six finance inboxes

The AR remittance build has four parts:

1. **Watch** a mailbox.
2. **Read** each email and its attachment as one record.
3. **Log** a row in a sheet.
4. **Check** it against a list you already keep, then **file** the email by result.

Change the prompt, the sheet columns and the "list you already keep", and the same build handles
the five jobs below. Each one has a demo set in `01 Demo Data/Related Use Cases/` with its own
answer key.

| # | Use case | Inbox | What the AI pulls out | Checked against | What gets flagged | Who it helps most |
|---|---|---|---|---|---|---|
| ★ | **AR remittances → cash application** *(main walkthrough)* | ar@ | Payer, payment date, ref, amount, invoice lines | Open AR aging | Short-pays, overpays, unknown invoices, duplicates | AR clerks, controllers at 50+ remittances/month |
| 1 | **AP supplier invoices → AP log** | ap@ / invoices@ | Vendor, invoice no., date, PO, lines, tax, total | Vendor list + open POs | Duplicate invoices, price variance vs PO, no PO, **bank-detail change requests** | AP teams, anyone paying 100+ bills/month |
| 2 | **Supplier statements → AP reconciliation** | ap@ | Every line on the statement | AP ledger | Invoices on their statement but not in your books; timing differences | Month-end close, auditors' favourite question |
| 3 | **Customer POs → sales order log** | orders@ | Customer, PO no., lines, ship-to, required-by date | Customer list | Orders with no prices (amount pending), rush orders | Ops + finance at distributors and manufacturers |
| 4 | **Collections replies → triage** | ar@ (replies to dunning) | Category + promised date / dispute reason | Open AR aging + remittance log | Disputes (stop dunning), "already paid" (check the log), invoice-copy requests | Collections, credit control |
| 5 | **Payment processor payouts → cash log** | finance@ | Payout ID, gross, fees, refunds, net, arrival date | Bank deposits | Fees netted off revenue, payouts that never landed | E-commerce, SaaS, anyone on Stripe/Square-type processors |

## What changes per use case (the "swap 3 things" box)

| Swap this | AR remittances | AP invoices | Statements | Customer POs | Collections replies | Payouts |
|---|---|---|---|---|---|---|
| **1. The prompt asks for…** | invoice lines paid | invoice header + lines | every statement line | order lines | one category + date | gross / fees / net |
| **2. The log tab columns** | Remittance Log | AP Invoice Log | Statement Lines | Order Log | Reply Log | Payout Log |
| **3. The list you check against** | Open Invoices | Vendors + Open POs | AP Ledger | Customers | Open Invoices | Bank deposits |

The mailbox watcher, the filing step and the "Needs review" habit stay exactly the same.

## The demo sets

**1. AP supplier invoices** (5 emails, `Northwind_Vendors_and_POs.xlsx`)

| Email | Scenario | Expected |
|---|---|---|
| AP01 | Clean invoice; qty and price match the PO | Ready to approve |
| AP02 | Same invoice re-sent as a "reminder" | Duplicate, never pay twice |
| AP03 | Invoice price $104.00 vs PO $96.00 | Needs review ($200 variance) |
| AP04 | Service invoice with no PO | Needs review (budget owner) |
| AP05 | "URGENT: updated bank details" from a look-alike domain | **Fraud check**: call the vendor on the number on file |

> AP05 is the one to screenshot. Fake bank-change emails are one of the most expensive frauds
> in finance, and an automation that reads every AP email is well placed to catch them. It
> compares the sender's domain to the vendor list and flags any mention of bank details.

**2. Supplier statements** (2 emails, `Northwind_AP_Ledger.xlsx`)
- Brightline lists invoice BP-6755 ($2,980.00) that isn't in our AP ledger. The invoice is
  probably stuck in someone's inbox.
- Prairie Freight still shows PF-10870 as open. We paid it on 10/01, after their 09/30
  statement date, so it's a timing difference rather than a real one.

**3. Customer POs** (3 emails)
- A standard PDF PO.
- An order typed in the email body with no prices. It's logged with the amount *pending*, so
  the order total is a floor until it's priced.
- A rush PO needed 2 days after it was placed, flagged as rush.

**4. Collections replies** (4 emails). Each is sorted into one of four categories:
- **Promise to pay:** capture the date.
- **Dispute:** stop the reminders.
- **Invoice copy requested.**
- **Says already paid:** this one points to R02, and the remittance log proves it.

**5. Payment processor payouts** (2 emails). Logs gross, fees and net separately, so fees post
to expense instead of being netted off revenue.

## Pick your first one

- **Lots of customer payments and a backlog of unapplied cash?** Start with AR remittances.
- **Worried about paying the wrong account?** Start with AP invoices. The fraud check alone
  justifies it.
- **Month-end always waits on statement recs?** Start with supplier statements.
- **Spending mornings reading "when will you pay?" replies?** Start with collections triage.

Build one, get it to 100% on the demo answer key, then copy it for the next inbox.
