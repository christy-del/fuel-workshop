# AR Remittance Email Automation: reader kit

From the guest issue in The Finance Engineer by Anneli Nel, Fuel Finance.
Everything here uses a made-up company, Northwind Supplies. No real customer data.

| Folder | What's in it | When you need it |
|---|---|---|
| `1 Script/Code.gs` | The script you paste into your Google Sheet (Extensions > Apps Script) | Part B of the guide |
| `2 Demo Data/Northwind demo emails/` | 20 demo remittance emails, a scheduled "Open Invoices" report email, the open invoices and customer aliases. Drag this whole folder into Google Drive | Part F: testing |
| `2 Demo Data/AR Remittances/Answer_Key_AR.csv` | The right answer for every demo email and invoice line | Part F: checking your result |
| `2 Demo Data/Sample Exports/` | The same open invoices laid out the way different accounting systems export them | Part H: seeing what to export |
| `2 Demo Data/Related Use Cases/` | Demo emails and answer keys for five other finance inboxes | After you've built the first one |
| `3 Claude Instructions/` | The exact instructions and output format Claude follows when it reads an email (already inside the script) | Only if you want to change them |
| `4 Related Use Cases.md` | How the same setup handles AP invoices, supplier statements, purchase orders, collections replies and card payouts | Your next automation |

## Quick start

1. Create a test Gmail account and a new Google Sheet.
2. Paste `1 Script/Code.gs` into Extensions > Apps Script, switch on the Gmail API and Drive API services, save.
3. Reload the Sheet and use the **AR Automation** menu: 1. Set up this sheet, then 2. Save my Claude API key.
4. Drag `2 Demo Data/Northwind demo emails` into Google Drive, then **AR Automation > Load demo data from Drive**.
5. **AR Automation > 3. Process new emails now**, until the Run Log shows nothing new.
6. Compare the Remittances tab with the answer key. A correct build gets 20 out of 20.

Test with the demo data first; point it at real customer emails only once the demo scores 20 out of 20.
