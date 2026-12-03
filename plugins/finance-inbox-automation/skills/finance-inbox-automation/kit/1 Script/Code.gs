/**
 * AR Remittance Automation - Google track (Gmail + Google Sheets + Claude)
 * ------------------------------------------------------------------------
 * What it does, every 15 minutes:
 *   1. Finds new emails in this Gmail inbox.
 *   2. Sends each email + its attachments (PDF, image, Excel) to Claude, which
 *      reads it as ONE remittance and returns the payment details as JSON.
 *   3. Logs the remittance and every invoice line in this Google Sheet.
 *   4. Matches each line against the "Open Invoices" tab.
 *   5. Labels the email in Gmail: AR/Matched, AR/Short-paid, AR/Needs review,
 *      AR/Duplicate or AR/Other. Matched and Duplicate leave the inbox; the rest
 *      stay there, so the inbox becomes your to-do list.
 *
 * Nothing is posted to your accounting system. A person approves every match.
 *
 * Setup is in the guide. Short version:
 *   Extensions > Apps Script > paste this file > Save > reload the Sheet >
 *   menu "AR Automation" > 1. Set up this sheet > 2. Save my Claude API key >
 *   paste your Open Invoices > 3. Process new emails now.
 */

// ---------------------------------------------------------------- settings
// Default values. After setup, change them on the Settings tab, not here.
const DEFAULTS = {
  'Claude model': 'claude-opus-5-5',
  'Effort (low / medium / high)': 'low',
  'Gmail search': 'in:inbox -label:ar-processed newer_than:60d',
  'Our email domains (comma separated)': 'northwindsupplies.example',
  'Max emails per run': '10',
  'Amount tolerance': '0.01',
  'Alert email (optional)': '',
  // Open invoices: where they come from and how fresh they must be
  'Aging email search (optional)': '',
  'Warn if open invoices older than (days)': '2',
  // Leave blank and the script finds these columns by their usual names (see COLUMN_NAMES)
  'Column for Invoice': '',
  'Column for Open Balance': '',
  'Column for Customer': '',
  'Column for Customer ID': '',
  'Column for PO Number': '',
};

// The names accounting systems use for each column of an open-invoices / AR aging export.
// Compared ignoring case, spaces and punctuation ("Invoice #" = "invoiceno").
const COLUMN_NAMES = {
  invoice: ['invoice', 'invoiceno', 'invoicenumber', 'invoicenum', 'invoiceid', 'num', 'no', 'number',
            'docnumber', 'documentnumber', 'docno', 'documentno', 'transactionnumber', 'transno', 'billno'],
  open: ['openbalance', 'balance', 'balancedue', 'amountdue', 'due', 'amountremaining', 'remaining',
         'outstanding', 'outstandingamount', 'amountoutstanding', 'openamount', 'totaldue', 'owing',
         'amountowing', 'unpaid', 'unpaidamount'],
  customerId: ['customerid', 'customerno', 'customernumber', 'customercode', 'custid', 'custno',
               'accountno', 'accountnumber', 'accountcode', 'clientid', 'clientcode', 'debtorcode', 'contactid'],
  customer: ['customer', 'customername', 'name', 'contact', 'contactname', 'client', 'clientname',
             'accountname', 'billto', 'debtor', 'debtorname', 'company', 'companyname'],
  po: ['ponumber', 'po', 'pono', 'ponum', 'customerpo', 'customerponumber', 'purchaseorder',
       'purchaseordernumber', 'poref', 'pochecknumber', 'reference', 'ref', 'customerreference', 'yourreference'],
};
const COLUMN_SETTING = {
  invoice: 'Column for Invoice', open: 'Column for Open Balance', customer: 'Column for Customer',
  customerId: 'Column for Customer ID', po: 'Column for PO Number',
};
const AGING_LABEL = 'AR/Aging';

const TABS = {
  settings: 'Settings',
  open: 'Open Invoices',
  aliases: 'Customer Aliases',
  rem: 'Remittances',
  lines: 'Remittance Lines',
  log: 'Run Log',
};

const HEADERS = {
  open: ['Customer ID', 'Customer', 'Type', 'Invoice', 'Invoice Date', 'Due Date', 'PO Number',
         'Original Amount', 'Open Balance', 'Days Past Due', 'Aging Bucket'],
  aliases: ['Name as it appears on payments', 'Customer ID', 'Note'],
  rem: ['Received', 'Status', 'Reason', 'Payer (as written)', 'Customer ID', 'Customer',
        'Payment Date', 'Method', 'Payment Ref', 'Total Paid', 'Lines', 'Duplicate Of',
        'From', 'Subject', 'Gmail Link', 'Message-ID', 'Processed At'],
  lines: ['Message-ID', 'Received', 'Customer ID', 'Ref (as written)', 'Matched Item', 'Matched By',
          'Open Balance', 'Amount Paid', 'Difference', 'Line Status', 'Note'],
  log: ['Run At', 'Emails Checked', 'New Logged', 'Errors', 'Seconds', 'Detail'],
};

const STATUS = {
  MATCHED: 'Matched', SHORT: 'Short-paid', REVIEW: 'Needs review',
  DUP: 'Duplicate', OTHER: 'Not a remittance',
};
const LABEL_FOR = {
  'Matched': 'AR/Matched', 'Short-paid': 'AR/Short-paid', 'Needs review': 'AR/Needs review',
  'Duplicate': 'AR/Duplicate', 'Not a remittance': 'AR/Other',
};
const ARCHIVE = { 'Matched': true, 'Duplicate': true };   // leave the inbox once logged
const PROCESSED_LABEL = 'AR/Processed';
const MAX_RUN_SECONDS = 270;   // Apps Script stops a run at 6 minutes; finish well before

// ---------------------------------------------------------------- menu
function onOpen() {
  SpreadsheetApp.getUi().createMenu('AR Automation')
    .addItem('1. Set up this sheet', 'setupSheet')
    .addItem('2. Save my Claude API key', 'saveApiKey')
    .addItem('3. Process new emails now', 'processNewEmails')
    .addSeparator()
    .addItem('Turn ON automatic runs (every 15 min)', 'turnOnSchedule')
    .addItem('Turn OFF automatic runs', 'turnOffSchedule')
    .addSeparator()
    .addItem('Load demo data from Drive (testing only)', 'importDemoData')
    .addItem('Reset demo: put emails back, clear results (testing only)', 'resetDemo')
    .addToUi();
}

// ---------------------------------------------------------------- setup
function setupSheet() {
  const ss = SpreadsheetApp.getActive();
  const make = (name, headers) => {
    let sh = ss.getSheetByName(name);
    if (!sh) sh = ss.insertSheet(name);
    if (headers && sh.getLastRow() === 0) {
      sh.getRange(1, 1, 1, headers.length).setValues([headers])
        .setFontWeight('bold').setBackground('#1f3b57').setFontColor('#ffffff');
      sh.setFrozenRows(1);
    }
    return sh;
  };
  const st = make(TABS.settings);
  if (st.getLastRow() === 0) {
    st.getRange(1, 1, 1, 2).setValues([['Setting', 'Value']]).setFontWeight('bold');
    st.setColumnWidth(1, 300); st.setColumnWidth(2, 420);
  }
  // Add any setting that isn't on the tab yet (safe to re-run after updating the script).
  const have = st.getDataRange().getValues().map(r => r[0]);
  const missing = Object.keys(DEFAULTS).filter(k => have.indexOf(k) < 0).map(k => [k, DEFAULTS[k]]);
  ['Open invoices as of', 'Open invoices source', 'Last successful run']
    .filter(k => have.indexOf(k) < 0).forEach(k => missing.push([k, '']));
  if (missing.length) st.getRange(st.getLastRow() + 1, 1, missing.length, 2).setValues(missing);
  make(TABS.open, HEADERS.open);
  make(TABS.aliases, HEADERS.aliases);
  const rem = make(TABS.rem, HEADERS.rem);
  make(TABS.lines, HEADERS.lines);
  make(TABS.log, HEADERS.log);
  colourStatuses_(rem, 2);
  colourStatuses_(ss.getSheetByName(TABS.lines), 10);
  const blank = ss.getSheetByName('Sheet1');
  if (blank && blank.getLastRow() === 0 && ss.getSheets().length > 1) ss.deleteSheet(blank);
  Object.values(LABEL_FOR).concat([PROCESSED_LABEL, AGING_LABEL]).forEach(l => GmailApp.getUserLabelByName(l) || GmailApp.createLabel(l));
  ss.toast('Tabs and Gmail labels are ready. Next: AR Automation > 2. Save my Claude API key.', 'Setup done', 8);
}

function colourStatuses_(sh, col) {
  const range = sh.getRange(2, col, 1000, 1);
  const rule = (text, bg) => SpreadsheetApp.newConditionalFormatRule()
    .whenTextEqualTo(text).setBackground(bg).setRanges([range]).build();
  sh.setConditionalFormatRules([
    rule('Matched', '#d9ead3'), rule('Short-paid', '#fff2cc'), rule('Needs review', '#f4cccc'),
    rule('Duplicate', '#d9d9d9'), rule('Not a remittance', '#eeeeee'),
    rule('Overpaid', '#f4cccc'), rule('Not found', '#f4cccc'),
  ]);
}

function saveApiKey() {
  const ui = SpreadsheetApp.getUi();
  const res = ui.prompt('Claude API key',
    'Paste your key from console.anthropic.com (it starts with sk-ant-). ' +
    'It is stored in this script\'s private properties, not in the sheet.', ui.ButtonSet.OK_CANCEL);
  if (res.getSelectedButton() !== ui.Button.OK) return;
  const key = res.getResponseText().trim();
  if (!/^sk-ant-/.test(key)) { ui.alert('That does not look like a Claude API key (it should start with sk-ant-).'); return; }
  PropertiesService.getScriptProperties().setProperty('ANTHROPIC_API_KEY', key);
  ui.alert('Saved. Next: paste your open invoices into the "Open Invoices" tab, then run step 3.');
}

function turnOnSchedule() {
  turnOffSchedule();
  ScriptApp.newTrigger('processNewEmails').timeBased().everyMinutes(15).create();
  SpreadsheetApp.getActive().toast('The automation now runs every 15 minutes.', 'Schedule on', 6);
}
function turnOffSchedule() {
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'processNewEmails')
    .forEach(t => ScriptApp.deleteTrigger(t));
}

// ---------------------------------------------------------------- main run
function processNewEmails() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;                   // a run is already going
  const started = Date.now();
  const cfg = readSettings_();
  const ss = SpreadsheetApp.getActive();
  let checked = 0, logged = 0;
  const errors = [], warnings = [];
  try {
    refreshOpenInvoicesFromEmail_(ss, cfg, warnings);  // a newer aging arrived by email? load it first
    warnings.push(...staleWarning_(cfg));
    cfg._asOf = settingValue_('Open invoices as of');
    const book = loadOpenItems_(ss, cfg);
    const seen = loadSeen_(ss);                      // Message-IDs already logged + duplicate keys
    const max = Number(cfg['Max emails per run']) || 10;

    // Oldest first, so the ORIGINAL of a forwarded copy is always logged before the copy.
    const msgs = [];
    GmailApp.search(cfg['Gmail search'], 0, 50).forEach(th => th.getMessages().forEach(m => msgs.push(m)));
    msgs.sort((a, b) => a.getDate() - b.getDate());

    for (const msg of msgs) {
      if (logged >= max || (Date.now() - started) / 1000 > MAX_RUN_SECONDS) break;
      const id = msg.getHeader('Message-ID') || msg.getId();   // permanent ID, survives moves
      if (seen.ids[id]) continue;
      checked++;
      try {
        const extracted = extractWithClaude_(msg, cfg);
        const result = matchRemittance_(extracted, book, seen, cfg);
        writeRows_(ss, msg, id, extracted, result);
        fileEmail_(msg, result.status);
        seen.ids[id] = true;
        if (result.dupKey && result.status !== STATUS.DUP) seen.dupKeys[result.dupKey] = id;
        logged++;
      } catch (e) {
        errors.push(msg.getSubject() + ': ' + e.message);
        if (e.stopRun) { errors.push('Run stopped: fix this, then run again. No emails were changed.'); break; }
      }
    }
    setSetting_('Last successful run', new Date());
  } catch (e) {
    errors.push('Run failed: ' + e.message);
  } finally {
    const secs = Math.round((Date.now() - started) / 1000);
    const detail = errors.concat(warnings.map(w => 'Warning: ' + w)).join(' | ');
    ss.getSheetByName(TABS.log).appendRow([new Date(), checked, logged, errors.length, secs, detail]);
    if ((errors.length || warnings.length) && cfg['Alert email (optional)']) {
      MailApp.sendEmail(cfg['Alert email (optional)'],
        'AR automation: ' + errors.length + ' error(s), ' + warnings.length + ' warning(s)', detail.split(' | ').join('\n'));
    }
    lock.releaseLock();
  }
}

// ---------------------------------------------------------------- step 2: Claude reads the email
const EXTRACTION_SCHEMA = {
  type: 'object',
  properties: {
    is_remittance: { type: 'boolean' },
    why_not_remittance: { type: 'string' },
    payer_name: { type: 'string' },
    payer_email: { type: 'string' },
    payment_date: { type: 'string' },
    payment_method: { type: 'string' },
    payment_reference: { type: 'string' },
    payment_total: { type: 'number' },
    all_details_readable: { type: 'boolean' },
    lines: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          reference: { type: 'string' },
          reference_type: { type: 'string', enum: ['invoice', 'credit_memo', 'po', 'unknown'] },
          gross_amount: { type: 'number' },
          deduction_amount: { type: 'number' },
          deduction_reason: { type: 'string' },
          amount_paid: { type: 'number' },
        },
        required: ['reference', 'reference_type', 'gross_amount', 'deduction_amount', 'deduction_reason', 'amount_paid'],
        additionalProperties: false,
      },
    },
    notes: { type: 'string' },
  },
  required: ['is_remittance', 'why_not_remittance', 'payer_name', 'payer_email', 'payment_date',
             'payment_method', 'payment_reference', 'payment_total', 'all_details_readable', 'lines', 'notes'],
  additionalProperties: false,
};

function systemPrompt_(cfg) {
  return [
    'You read emails that arrive in a company\'s accounts receivable inbox and extract customer payment',
    '(remittance) details. The email body and every attachment together are ONE remittance: read all of them.',
    '',
    'Rules:',
    '- is_remittance is true only if a customer is telling us about a payment to us. Statement requests,',
    '  questions and marketing are false; explain in why_not_remittance.',
    '- The payer is the customer who paid, never us. Our own email domains are: ' + cfg['Our email domains (comma separated)'] + '.',
    '  If one of our colleagues forwarded the email, the payer is the original sender in the quoted "From:" line.',
    '  If a bank sent the notice, the payer is the originator named in it.',
    '- One line per invoice, credit memo or PO the payment covers. Copy each reference exactly as written.',
    '  reference_type is "po" when the document calls it a PO/purchase order, "credit_memo" for credits.',
    '- Credit memos and credits are negative amounts. deduction_amount is a positive number (0 if none).',
    '- amount_paid is the cash applied to that line after any deduction or discount.',
    '- If the email states a payment amount but lists no invoices, return an empty lines list.',
    '- payment_date as YYYY-MM-DD. Use "" for any text you cannot find and 0 for any amount you cannot find.',
    '- all_details_readable is false if any attachment or part of it could not be read.',
    '- Never guess an invoice number that is not written in the email or attachments.',
  ].join('\n');
}

function extractWithClaude_(msg, cfg) {
  const key = PropertiesService.getScriptProperties().getProperty('ANTHROPIC_API_KEY');
  if (!key) throw new Error('No Claude API key saved. Use AR Automation > 2. Save my Claude API key.');

  const content = [];
  const skipped = [];
  msg.getAttachments({ includeInlineImages: false }).forEach(att => {
    const type = (att.getContentType() || '').toLowerCase();
    const name = att.getName();
    if (type === 'application/pdf' || /\.pdf$/i.test(name)) {
      content.push({ type: 'document', source: { type: 'base64', media_type: 'application/pdf',
                     data: Utilities.base64Encode(att.getBytes()) } });
    } else if (/^image\/(png|jpeg|gif|webp)$/.test(type)) {
      content.push({ type: 'image', source: { type: 'base64', media_type: type,
                     data: Utilities.base64Encode(att.getBytes()) } });
    } else if (/\.(xlsx|xls|csv)$/i.test(name)) {
      content.push({ type: 'text', text: 'Attachment "' + name + '" (spreadsheet, as CSV):\n' + spreadsheetToCsv_(att) });
    } else {
      skipped.push(name);
    }
  });
  content.push({ type: 'text', text: [
    'From: ' + msg.getFrom(),
    'Date: ' + msg.getDate(),
    'Subject: ' + msg.getSubject(),
    skipped.length ? 'Attachments that could not be opened: ' + skipped.join(', ') : '',
    '',
    msg.getPlainBody().slice(0, 30000),
  ].join('\n') });

  const body = {
    model: cfg['Claude model'],
    max_tokens: 16000,
    system: systemPrompt_(cfg),
    messages: [{ role: 'user', content: content }],
    output_config: { effort: cfg['Effort (low / medium / high)'] || 'low',
                     format: { type: 'json_schema', schema: EXTRACTION_SCHEMA } },
    fallbacks: 'default',   // if this model declines, Claude retries on a fallback model in the same call
  };
  const res = UrlFetchApp.fetch('https://api.anthropic.com/v1/messages', {
    method: 'post',
    contentType: 'application/json',
    headers: { 'x-api-key': key, 'anthropic-version': '2023-06-01', 'anthropic-beta': 'server-side-fallback-2026-07-01' },
    payload: JSON.stringify(body),
    muteHttpExceptions: true,
  });
  const code = res.getResponseCode();
  const json = JSON.parse(res.getContentText());
  if (code !== 200) {
    const err = new Error('Claude API ' + code + ': ' + (json.error ? json.error.message : res.getContentText()));
    // A bad key, no credit or a wrong model name fails for every email: stop the run instead of repeating it.
    err.stopRun = code === 401 || code === 403 || code === 404 || /credit balance|billing/i.test(err.message);
    throw err;
  }
  if (json.stop_reason === 'refusal') throw new Error('Claude declined to read this email.');
  if (json.stop_reason === 'max_tokens') throw new Error('Reply was cut off (too many lines). Raise max_tokens.');
  const text = json.content.filter(b => b.type === 'text').map(b => b.text).join('');
  const out = JSON.parse(text);
  if (skipped.length) out.all_details_readable = false;
  return out;
}

// Excel attachments: let Google convert the file to a temporary Sheet, read it, delete it.
// Needs the "Drive API" service (Apps Script editor > Services > + > Drive API).
function spreadsheetToCsv_(att) {
  if (/\.csv$/i.test(att.getName())) return att.getDataAsString();
  const file = Drive.Files.create({ name: 'tmp-remittance-' + Date.now(), mimeType: MimeType.GOOGLE_SHEETS }, att.copyBlob());
  try {
    return SpreadsheetApp.openById(file.id).getSheets()
      .map(s => s.getDataRange().getDisplayValues().map(r => r.join(',')).join('\n')).join('\n\n');
  } finally {
    Drive.Files.remove(file.id);
  }
}

// ---------------------------------------------------------------- step 4: match against Open Invoices
function loadOpenItems_(ss, cfg) {
  const items = openItemsFromRows_(ss.getSheetByName(TABS.open).getDataRange().getValues(), cfg);
  if (!items.length) throw new Error('The Open Invoices tab has no invoices. Paste your open AR aging, or set up the aging email.');
  const byRef = {}, byDigits = {}, byPo = {}, byName = {};
  items.forEach(it => {
    byRef[norm_(it.invoice)] = it;
    const d = digits_(it.invoice);
    if (d) (byDigits[d] = byDigits[d] || []).push(it);
    if (it.po) byPo[norm_(it.po)] = it;
    byName[norm_(it.customer)] = it.customerId;
  });
  const names = {};
  items.forEach(it => { names[it.customerId] = it.customer; });
  // The second column of Customer Aliases can hold a Customer ID or a customer name, whichever
  // your export uses to identify customers.
  const idFor = {};
  items.forEach(it => { idFor[norm_(it.customerId)] = it.customerId; idFor[norm_(it.customer)] = it.customerId; });
  ss.getSheetByName(TABS.aliases).getDataRange().getValues().slice(1)
    .filter(r => r[0] && r[1]).forEach(r => { byName[norm_(r[0])] = idFor[norm_(r[1])] || String(r[1]); });
  return { items, byRef, byDigits, byPo, byName, names };
}

// Turn any open-invoices export into invoice records. Works with the header row anywhere in
// the first 20 rows (exports often start with a title and a date), finds the columns by their
// usual names (or the "Column for ..." settings), and skips subtotal and total rows.
function openItemsFromRows_(rows, cfg) {
  let hi = -1, cols = null;
  for (let i = 0; i < Math.min(rows.length, 20) && hi < 0; i++) {
    const c = findColumns_(rows[i], cfg);
    if (c.invoice >= 0 && c.open >= 0 && (c.customer >= 0 || c.customerId >= 0)) { hi = i; cols = c; }
  }
  if (hi < 0) throw new Error('Open Invoices: no header row with an invoice number, an open balance and a customer ' +
    'column in the first 20 rows. Rename the columns, or fill in the "Column for ..." settings.');
  return rows.slice(hi + 1).map(r => {
    const invoice = String(r[cols.invoice] === undefined ? '' : r[cols.invoice]).trim();
    const open = amount_(r[cols.open]);
    const name = cols.customer >= 0 ? String(r[cols.customer]).trim() : '';
    const id = cols.customerId >= 0 ? String(r[cols.customerId]).trim() : '';
    return { invoice, open, customer: name || id, customerId: id || name,
             po: cols.po >= 0 ? String(r[cols.po]).trim() : '' };
  }).filter(it => it.invoice && !/^total/i.test(it.invoice) && !isNaN(it.open) && it.customerId);
}

function findColumns_(header, cfg) {
  const keys = header.map(h => String(h).toLowerCase().replace(/#/g, 'no').replace(/[^a-z0-9]/g, ''));
  const used = {}, cols = {};
  ['invoice', 'open', 'customerId', 'customer', 'po'].forEach(field => {
    const forced = String((cfg && cfg[COLUMN_SETTING[field]]) || '').trim().toLowerCase();
    let idx = -1;
    if (forced) idx = header.findIndex(h => String(h).trim().toLowerCase() === forced);
    else idx = keys.findIndex((k, i) => !used[i] && COLUMN_NAMES[field].indexOf(k) >= 0);
    if (idx >= 0) used[idx] = true;
    cols[field] = idx;
  });
  return cols;
}

// "1,234.56", "$1,234.56", "(640.00)" and "-640" all become numbers.
function amount_(v) {
  if (typeof v === 'number') return v;
  let s = String(v === undefined || v === null ? '' : v).trim();
  if (!s) return NaN;
  const neg = /^\(.*\)$/.test(s) || /-/.test(s);
  s = s.replace(/[^0-9.]/g, '');
  return s ? (neg ? -1 : 1) * Number(s) : NaN;
}

// ---------------------------------------------------------------- open invoices: refresh + freshness
// If "Aging email search" is filled in, the newest matching email's CSV or Excel attachment
// replaces the Open Invoices tab. The email is then labelled AR/Aging so it is never read as a remittance.
function refreshOpenInvoicesFromEmail_(ss, cfg, warnings) {
  const q = String(cfg['Aging email search (optional)'] || '').trim();
  if (!q) return;
  const msgs = [];
  GmailApp.search(q + ' -label:ar-processed', 0, 10).forEach(t => t.getMessages().forEach(m => msgs.push(m)));
  if (!msgs.length) return;
  msgs.sort((a, b) => b.getDate() - a.getDate());               // newest first
  const newest = msgs[0];
  const att = newest.getAttachments().find(a => /\.(csv|xlsx|xls)$/i.test(a.getName()));
  if (!att) { warnings.push('Aging email "' + newest.getSubject() + '" has no CSV or Excel attachment.'); return; }
  const rows = attachmentRows_(att);
  if (!openItemsFromRows_(rows, cfg).length) {
    warnings.push('Aging email "' + newest.getSubject() + '": no invoices found in ' + att.getName() + '. Open Invoices not changed.');
    return;
  }
  const width = Math.max.apply(null, rows.map(r => r.length));
  const sh = ss.getSheetByName(TABS.open);
  sh.clearContents();
  sh.getRange(1, 1, rows.length, width).setValues(rows.map(r => r.concat(Array(width - r.length).fill(''))));
  setSetting_('Open invoices as of', newest.getDate());
  setSetting_('Open invoices source', 'Email: ' + newest.getSubject() + ' (' + att.getName() + ')');
  const aging = GmailApp.getUserLabelByName(AGING_LABEL) || GmailApp.createLabel(AGING_LABEL);
  const done = GmailApp.getUserLabelByName(PROCESSED_LABEL) || GmailApp.createLabel(PROCESSED_LABEL);
  msgs.forEach(m => m.getThread().addLabel(aging).addLabel(done).moveToArchive());   // older copies too
}

function attachmentRows_(att) {
  if (/\.csv$/i.test(att.getName())) return Utilities.parseCsv(att.getDataAsString());
  const file = Drive.Files.create({ name: 'tmp-aging-' + Date.now(), mimeType: MimeType.GOOGLE_SHEETS }, att.copyBlob());
  try {
    return SpreadsheetApp.openById(file.id).getSheets()[0].getDataRange().getValues();
  } finally {
    Drive.Files.remove(file.id);
  }
}

function staleWarning_(cfg) {
  const asOf = settingValue_('Open invoices as of');
  const days = Number(cfg['Warn if open invoices older than (days)']) || 2;
  if (!(asOf instanceof Date)) return ['Open invoices date unknown. Paste a fresh aging or set up the aging email.'];
  const age = (Date.now() - asOf.getTime()) / 86400000;
  return age > days ? ['Open invoices are ' + Math.floor(age) + ' days old (from ' +
    Utilities.formatDate(asOf, Session.getScriptTimeZone(), 'd MMM yyyy') + '). Matches may be wrong until you refresh them.'] : [];
}

// Pasting into Open Invoices by hand stamps the date, so the freshness check knows.
function onEdit(e) {
  if (e && e.range && e.range.getSheet().getName() === TABS.open) {
    setSetting_('Open invoices as of', new Date());
    setSetting_('Open invoices source', 'Pasted by hand');
  }
}

function loadSeen_(ss) {
  const rows = ss.getSheetByName(TABS.rem).getDataRange().getValues();
  const h = rows.shift();
  const ids = {}, dupKeys = {};
  rows.forEach(r => {
    const id = r[h.indexOf('Message-ID')];
    ids[id] = true;
    if (r[h.indexOf('Status')] !== STATUS.DUP && r[h.indexOf('Status')] !== STATUS.OTHER) {
      dupKeys[dupKey_(r[h.indexOf('Customer ID')] || r[h.indexOf('Payer (as written)')],
                      r[h.indexOf('Payment Ref')], r[h.indexOf('Total Paid')])] = id;
    }
  });
  return { ids, dupKeys };
}

function matchRemittance_(x, book, seen, cfg) {
  const tol = Number(cfg['Amount tolerance']) || 0.01;
  if (!x.is_remittance) return { status: STATUS.OTHER, reason: x.why_not_remittance, lines: [] };

  // Each line: exact invoice no. -> same digits (e.g. "10008" = "INV-10008") -> PO number.
  const lines = x.lines.map(l => {
    let it = book.byRef[norm_(l.reference)], how = 'Invoice no.';
    if (!it) {
      const hits = book.byDigits[digits_(l.reference)] || [];
      if (hits.length === 1) { it = hits[0]; how = 'Invoice no. (cleaned)'; }
    }
    if (!it && book.byPo[norm_(l.reference)]) { it = book.byPo[norm_(l.reference)]; how = 'PO number'; }
    const out = { ref: l.reference, item: it, how: it ? how : '', paid: l.amount_paid, note: l.deduction_reason || '' };
    if (!it) {
      out.status = 'Not found';
      out.note = 'Not on Open Invoices (already paid, or not ours?)' + (cfg._asOf instanceof Date
        ? ' List dated ' + cfg._asOf.toISOString().slice(0, 10) + '.' : '');
      return out;
    }
    out.diff = round2_(l.amount_paid - it.open);
    out.status = Math.abs(out.diff) <= tol ? STATUS.MATCHED : (out.diff < 0 ? STATUS.SHORT : 'Overpaid');
    return out;
  });

  // Who paid: the matched invoices say it best; otherwise the payer name or email domain (alias list).
  const custIds = [...new Set(lines.filter(l => l.item).map(l => l.item.customerId))];
  const custId = custIds.length === 1 ? custIds[0]
    : (book.byName[norm_(x.payer_name)] || book.byName[norm_(domain_(x.payer_email))] || '');
  const total = round2_(x.payment_total);
  const key = dupKey_(custId || x.payer_name, x.payment_reference, total);

  let status, reason;
  const linesTotal = round2_(lines.reduce((s, l) => s + (Number(l.paid) || 0), 0));
  if (seen.dupKeys[key] && x.payment_reference) {
    status = STATUS.DUP; reason = 'Same payer, payment ref and amount as an earlier email.';
    return { status, reason, lines, custId, dupOf: seen.dupKeys[key], dupKey: key, name: book.names[custId] || '' };
  }
  if (!x.all_details_readable) {
    status = STATUS.REVIEW; reason = 'Part of the remittance could not be read. Totals here may be incomplete.';
  } else if (!lines.length) {
    status = STATUS.REVIEW; reason = 'Payment amount only, no invoice detail.' + suggest_(total, custId, book, tol);
  } else if (custIds.length > 1) {
    status = STATUS.REVIEW; reason = 'Lines belong to more than one customer.';
  } else if (lines.some(l => l.status === 'Not found')) {
    status = STATUS.REVIEW; reason = lines.filter(l => l.status === 'Not found').map(l => l.ref).join(', ') + ' not on Open Invoices.';
  } else if (lines.some(l => l.status === 'Overpaid')) {
    status = STATUS.REVIEW; reason = 'Paid more than the open balance. Refund, hold as credit or apply elsewhere?';
  } else if (total && Math.abs(linesTotal - total) > tol) {
    status = STATUS.REVIEW; reason = 'Lines add up to ' + linesTotal + ' but the payment total is ' + total + '.';
  } else if (lines.some(l => l.status === STATUS.SHORT)) {
    status = STATUS.SHORT;
    reason = lines.filter(l => l.status === STATUS.SHORT).map(l => l.ref + ' short by ' + (-l.diff).toFixed(2) + (l.note ? ' (' + l.note + ')' : '')).join('; ');
  } else {
    status = STATUS.MATCHED; reason = lines.some(l => l.how === 'PO number') ? 'Matched (some lines via PO number).' : '';
  }
  return { status, reason, lines, custId, dupKey: key, name: book.names[custId] || '' };
}

// "We sent $X" with no detail: show which 1-3 open invoices add up to X, as a hint only.
function suggest_(total, custId, book, tol) {
  if (!custId || !total) return '';
  const open = book.items.filter(i => i.customerId === custId && i.open > 0);
  for (let a = 0; a < open.length; a++) {
    if (Math.abs(open[a].open - total) <= tol) return ' Suggestion: ' + open[a].invoice + '.';
    for (let b = a + 1; b < open.length; b++) {
      if (Math.abs(open[a].open + open[b].open - total) <= tol) return ' Suggestion: ' + open[a].invoice + ' + ' + open[b].invoice + '.';
      for (let c = b + 1; c < open.length; c++) {
        if (Math.abs(open[a].open + open[b].open + open[c].open - total) <= tol)
          return ' Suggestion: ' + [open[a], open[b], open[c]].map(i => i.invoice).join(' + ') + '.';
      }
    }
  }
  return ' No combination of open invoices adds up to it.';
}

// ---------------------------------------------------------------- step 3 + 5: log and file
function writeRows_(ss, msg, id, x, r) {
  const link = 'https://mail.google.com/mail/u/0/#all/' + msg.getId();
  ss.getSheetByName(TABS.rem).appendRow([
    msg.getDate(), r.status, r.reason, x.payer_name, r.custId || '', r.name || '',
    x.payment_date, x.payment_method, x.payment_reference, x.payment_total, r.lines.length, r.dupOf || '',
    msg.getFrom(), msg.getSubject(), link, id, new Date(),
  ]);
  if (r.status === STATUS.OTHER || r.status === STATUS.DUP) return;   // never apply a copy twice
  const rows = r.lines.map(l => [
    id, msg.getDate(), l.item ? l.item.customerId : '', l.ref, l.item ? l.item.invoice : '', l.how,
    l.item ? l.item.open : '', l.paid, l.item ? l.diff : '', l.status, l.note,
  ]);
  if (rows.length) {
    const sh = ss.getSheetByName(TABS.lines);
    sh.getRange(sh.getLastRow() + 1, 1, rows.length, rows[0].length).setValues(rows);
  }
}

function fileEmail_(msg, status) {
  const thread = msg.getThread();
  thread.addLabel(GmailApp.getUserLabelByName(LABEL_FOR[status]) || GmailApp.createLabel(LABEL_FOR[status]));
  thread.addLabel(GmailApp.getUserLabelByName(PROCESSED_LABEL) || GmailApp.createLabel(PROCESSED_LABEL));
  if (ARCHIVE[status]) thread.moveToArchive();
}

// ---------------------------------------------------------------- testing: load the demo data
// Drag the "Northwind demo emails" folder into Google Drive, then run this from the menu.
// It copies the .eml files straight into this inbox (nothing is sent) and fills the
// Open Invoices and Customer Aliases tabs from the two CSVs. Needs the "Gmail API" service.
function importDemoData() {
  const folders = DriveApp.getFoldersByName('Northwind demo emails');
  if (!folders.hasNext()) throw new Error('No Google Drive folder named "Northwind demo emails".');
  const files = folders.next().getFiles();
  const ss = SpreadsheetApp.getActive();
  let n = 0;
  while (files.hasNext()) {
    const f = files.next();
    const name = f.getName();
    if (/\.eml$/i.test(name)) {
      Gmail.Users.Messages.insert(
        { raw: Utilities.base64EncodeWebSafe(f.getBlob().getBytes()), labelIds: ['INBOX', 'UNREAD'] },
        'me', null, { internalDateSource: 'dateHeader' });
      n++;
    } else if (/Open_Invoices\.csv$/i.test(name)) {
      fillFromCsv_(ss.getSheetByName(TABS.open), f);
      setSetting_('Open invoices as of', new Date());
      setSetting_('Open invoices source', 'Demo data (' + name + ')');
    } else if (/Aliases\.csv$/i.test(name)) {
      fillFromCsv_(ss.getSheetByName(TABS.aliases), f);
    }
  }
  ss.toast(n + ' demo emails added to the inbox; Open Invoices and Customer Aliases filled.', 'Demo data loaded', 8);
}

// Undo a test run: every AR-labelled email goes back to the inbox as unread, the labels come
// off, and the Remittances, Remittance Lines and Run Log tabs are emptied. Open Invoices and
// Customer Aliases are kept. Use it to run the 20 demo emails again from a clean start.
function resetDemo() {
  const ui = SpreadsheetApp.getUi();
  if (ui.alert('Reset demo', 'Move all AR-labelled emails back to the inbox and clear the results tabs?',
               ui.ButtonSet.OK_CANCEL) !== ui.Button.OK) return;
  Object.values(LABEL_FOR).concat([PROCESSED_LABEL]).forEach(name => {
    const label = GmailApp.getUserLabelByName(name);
    if (!label) return;
    label.getThreads(0, 500).forEach(t => {
      t.moveToInbox().markUnread();
      t.getMessages().forEach(m => { if (m.isStarred()) m.unstar(); });
      t.removeLabel(label);
    });
  });
  const ss = SpreadsheetApp.getActive();
  [TABS.rem, TABS.lines, TABS.log].forEach(name => {
    const sh = ss.getSheetByName(name);
    if (sh.getLastRow() > 1) sh.getRange(2, 1, sh.getLastRow() - 1, sh.getLastColumn()).clearContent();
  });
  setSetting_('Last successful run', '');
  ss.toast('Demo reset. Run AR Automation > 3. Process new emails now.', 'Reset done', 8);
}

function fillFromCsv_(sh, file) {
  const rows = Utilities.parseCsv(file.getBlob().getDataAsString());
  sh.clearContents();
  sh.getRange(1, 1, rows.length, rows[0].length).setValues(rows);
}

// ---------------------------------------------------------------- helpers
function readSettings_() {
  const cfg = Object.assign({}, DEFAULTS);
  const sh = SpreadsheetApp.getActive().getSheetByName(TABS.settings);
  if (sh) sh.getDataRange().getValues().slice(1).forEach(r => { if (r[0] && r[1] !== '') cfg[r[0]] = String(r[1]); });
  return cfg;
}
function settingValue_(name) {
  const sh = SpreadsheetApp.getActive().getSheetByName(TABS.settings);
  const row = sh ? sh.getDataRange().getValues().find(r => r[0] === name) : null;
  return row ? row[1] : '';
}
function setSetting_(name, value) {
  const sh = SpreadsheetApp.getActive().getSheetByName(TABS.settings);
  const rows = sh.getDataRange().getValues();
  for (let i = 1; i < rows.length; i++) if (rows[i][0] === name) { sh.getRange(i + 1, 2).setValue(value); return; }
  sh.appendRow([name, value]);
}
function norm_(s) { return String(s || '').toUpperCase().replace(/[^A-Z0-9]/g, ''); }
function domain_(email) { return String(email || '').split('@')[1] || ''; }
function digits_(s) { return String(s || '').replace(/\D/g, ''); }
function round2_(n) { return Math.round((Number(n) || 0) * 100) / 100; }
function dupKey_(who, ref, total) { return [norm_(who), norm_(ref), round2_(total).toFixed(2)].join('|'); }
