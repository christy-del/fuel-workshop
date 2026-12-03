"""Shared I/O for the basic-reports-analysis workflow.

Reads ONLY through 00_context/data_map.json, so no file name, sheet name or account
mapping is ever hard-coded in a script.
"""
import csv, glob, json, os, re, sys
from datetime import date

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ACCT_RE = re.compile(r"^\s*(\d{3,5})\s+(.+?)\s*$")


def month_key(label):
    """'Jul 2026' / 'Jul-26' / 'July 2026' -> '2026-07'"""
    s = str(label).strip()
    m = re.match(r"^([A-Za-z]{3})[a-z]*[ \-']?(\d{2}|\d{4})$", s)
    if not m:
        return None
    mon = MONTHS.index(m.group(1).title()) + 1
    y = int(m.group(2))
    y = y + 2000 if y < 100 else y
    return f"{y:04d}-{mon:02d}"


def short(key):
    y, m = key.split("-")
    return f"{MONTHS[int(m) - 1]}-{y[2:]}"


class Workspace:
    def __init__(self, ws, period):
        self.ws, self.period = os.path.abspath(ws), period
        self.ctx = os.path.join(self.ws, "00_context")
        self.inp = os.path.join(self.ws, "01_inputs", period)
        self.work = os.path.join(self.ws, "02_working", period)
        self.out = os.path.join(self.ws, "03_outputs", period)
        os.makedirs(self.work, exist_ok=True)
        os.makedirs(self.out, exist_ok=True)
        self.dm = json.load(open(os.path.join(self.ctx, "data_map.json")))
        self.th = json.load(open(os.path.join(self.ctx, "thresholds.json")))

    # ---------- files
    def path(self, role):
        pat = self.dm["files"][role]
        hits = glob.glob(os.path.join(self.inp, pat))
        if len(hits) != 1:
            raise FileNotFoundError(f"{role}: pattern {pat} matched {len(hits)} files")
        return hits[0]

    def bank_paths(self):
        return [p for pat in (self.dm["files"].get("bank_statements") or []) for p in glob.glob(os.path.join(self.inp, pat))]

    # Required: the three statements + GL. Everything else is optional: when a file is not
    # provided (data_map.files[role] is null / missing, or the pattern finds nothing), the checks
    # and metrics that need it are SKIPPED and the report says so - the run is not blocked.
    OPTIONAL = ("revenue_by_customer", "ar_aging", "ap_aging", "payroll", "bank_statements")

    def has(self, role):
        if role == "bank_statements":
            return bool(self.bank_paths())
        pat = self.dm["files"].get(role)
        return bool(pat) and len(glob.glob(os.path.join(self.inp, pat))) == 1

    def csv(self, role_or_path):
        p = role_or_path if os.path.exists(str(role_or_path)) else self.path(role_or_path)
        with open(p, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    # ---------- statements
    def _rows(self, kind):
        """Rows of one statement. Two layouts are supported, both declared in data_map.json:
        files.statements = {"pl": "*ProfitAndLoss*.csv", "bs": ..., "cf": ...}   (one CSV per statement)
        files.financial_statements = "*.xlsx" + sheets = {"pl": "...", "bs": ..., "cf": ...}"""
        st = self.dm["files"].get("statements")
        if st:
            hits = glob.glob(os.path.join(self.inp, st[kind]))
            if len(hits) != 1:
                raise FileNotFoundError(f"statement {kind}: pattern {st[kind]} matched {len(hits)} files")
            out = []
            with open(hits[0], newline="", encoding="utf-8-sig") as f:
                for r in csv.reader(f):
                    row = []
                    for c in r:
                        c2 = c.replace(",", "").replace("$", "").strip()
                        try:
                            row.append(float(c2) if c2 and re.match(r"^-?\d+(\.\d+)?$", c2) else (c if c != "" else None))
                        except ValueError:
                            row.append(c)
                    out.append(row)
            return out
        from openpyxl import load_workbook
        wb = load_workbook(self.path("financial_statements"), data_only=True, read_only=True)
        return [list(r) for r in wb[self.dm["sheets"][kind]].iter_rows(values_only=True)]

    def _sheet(self, kind):
        rows = self._rows(kind)
        hdr = None
        for k, r in enumerate(rows[:20]):
            if sum(1 for c in r if c is not None and month_key(c)) >= 3:
                hdr = k
                break
        if hdr is None:
            raise ValueError(f"no month header found in statement {kind}")
        cols = {j: month_key(c) for j, c in enumerate(rows[hdr]) if c is not None and month_key(c)}
        return rows[hdr + 1:], cols

    def statements(self):
        """Returns dict with months (sorted keys), pl_acct, bs_acct, pl_named, bs_named, cf_named."""
        res = {}
        for kind in ("pl", "bs", "cf"):
            rows, cols = self._sheet(kind)
            acct, named = {}, {}
            for r in rows:
                if not r or r[0] is None:
                    continue
                vals = {mk: float(r[j] or 0) for j, mk in cols.items() if j < len(r)}
                if all(v == 0 for v in vals.values()) and not any(isinstance(r[j], (int, float)) for j in cols if j < len(r)):
                    continue
                m = ACCT_RE.match(str(r[0]))
                if m:
                    acct[m.group(1)] = {"name": m.group(2), "v": vals}
                else:
                    named[str(r[0]).strip()] = vals
            res[f"{kind}_acct"], res[f"{kind}_named"] = acct, named
            res.setdefault("months", sorted(set(cols.values())))
        return res


def find_named(named, *needles):
    """Find a named (non-account) row by case-insensitive substring."""
    for k, v in named.items():
        lk = k.lower()
        if all(n.lower() in lk for n in needles):
            return v
    return None


def num(x):
    try:
        return float(str(x).replace(",", "").replace("$", "")) if str(x).strip() != "" else 0.0
    except ValueError:
        return 0.0


def dump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=str)


def args():
    if len(sys.argv) < 3:
        sys.exit("usage: <script> <company_folder> <YYYY-MM>")
    return sys.argv[1], sys.argv[2]


# ---------- closed loop (learned rules, prior actions, feedback)
def prev_period(period):
    y, m = map(int, period.split("-"))
    y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return f"{y:04d}-{m:02d}"


def load_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def learned_rules(ctx_dir):
    """Active rules approved by the CFO (00_context/learned_rules.json). Missing file = no rules."""
    data = load_json(os.path.join(ctx_dir, "learned_rules.json"), {"rules": []})
    return [r for r in data.get("rules", []) if r.get("status", "active") == "active"]


def rule_matches(rule, driver):
    """A rule matches a driver when the account matches and, if the rule names a counterparty,
    that counterparty appears in the driver's explanation or evidence."""
    sc = rule.get("scope", {})
    if sc.get("account") and str(sc["account"]) != str(driver.get("account")):
        return False
    cp = (sc.get("counterparty") or "").lower()
    if cp:
        blob = (driver.get("explanation", "") + " " + " ".join(driver.get("evidence", []))).lower()
        return cp in blob
    return bool(sc.get("account"))


def prior_actions(ws, period):
    """Actions the previous period's run committed to, each with a stable ref '<period>#A<n>'."""
    pp = prev_period(period)
    ins = load_json(os.path.join(ws, "02_working", pp, "04_insights.json"))
    if not ins:
        return pp, []
    out = []
    for i, a in enumerate(ins.get("actions", []), 1):
        out.append(dict(ref=f"{pp}#A{i}", action=a.get("action", ""), owner=a.get("owner", ""),
                        driver_id=a.get("driver_id", "")))
    # actions still open in the previous period's own follow-ups carry forward
    for f in ins.get("followups", []):
        if f.get("status") in ("open", "in_progress"):
            out.append(dict(ref=f["ref"], action=f.get("action", ""), owner=f.get("owner", ""), driver_id="",
                            carried_from=f["ref"].split("#")[0]))
    return pp, out
