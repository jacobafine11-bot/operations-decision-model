"""
intake.py: turn a distributor's sales export, exactly as their system produces it, into the standard
order-lines table, plus a data health report. Nothing is fixed silently: every row read gets a fate.

Supported layouts
  qbo       QuickBooks Online  "Sales by Product/Service Detail" (Excel or CSV export)
  qbd       QuickBooks Desktop "Sales by Item Detail" (Excel or CSV export)
  netsuite  NetSuite saved search or Transaction Detail export (CSV or XLS), one row per line
  generic   any flat file with one row per line sold; columns found by name, or given in `columns`

Standard order-lines table (one row per line sold)
  date (datetime64), doc (str), item (str), qty (float, credits negative), unit_price (float),
  customer_key (str: salted SHA-256 of the customer name, never the name), txn_type (str), source_row (int)

Privacy: customer names are hashed on read and never written out. Raw files stay where the client put them.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

STD_COLUMNS = ["date", "doc", "item", "qty", "unit_price", "customer_key", "txn_type", "source_row"]

# Header names each field may appear under, lowercased and stripped of punctuation.
SYNONYMS = {
    "date": ["date", "transaction date", "trandate", "invoice date", "order date", "txn date", "posting date", "ship date"],
    "doc": ["num", "no", "document number", "document no", "invoice", "invoice number", "invoice no", "order", "order number",
            "transaction number", "tran id", "ref no", "number", "internal id"],
    "item": ["product service", "productservice", "item", "item code", "sku", "item name", "product", "part number", "stock code",
             "stockcode", "item number"],
    "qty": ["qty", "quantity", "units", "qty sold", "quantity sold", "ship qty", "qty shipped"],
    "unit_price": ["sales price", "rate", "unit price", "price", "item rate", "unit sales price"],
    "amount": ["amount", "line amount", "extended price", "net amount", "total"],
    "customer": ["customer", "name", "customer name", "source name", "bill to", "customer id", "entity", "customerjob", "customer job"],
    "txn_type": ["transaction type", "type", "trans type", "document type"],
}

# Transaction types that are sales lines; credit types flip sign if the export shows them positive.
SALE_TYPES = {"invoice", "sales receipt", "cash sale", "cashsale", "custinvc", "sales order", "salesord", "credit memo", "creditmemo",
              "refund receipt", "cash refund", "custcred", "return authorization", "rtnauth", ""}
CREDIT_TYPES = {"credit memo", "creditmemo", "refund receipt", "cash refund", "custcred", "return authorization", "rtnauth"}
# Line items that usually are not physical stock. Flagged, kept out of stock analysis, listed in the report.
NONSTOCK_WORDS = re.compile(r"\b(delivery|freight|shipping|fuel|surcharge|discount|deposit|tax|service charge|labor|labour|"
                            r"restocking|handling|fee|gift card|credit card|rounding|misc)\b", re.I)


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9 ]", "", str(s).strip().lower()).strip()


@dataclass
class HealthReport:
    source: str
    layout: str
    rows_read: int = 0
    fates: dict = field(default_factory=dict)          # fate -> count
    nonstock_items: dict = field(default_factory=dict)  # item -> lines
    findings: list = field(default_factory=list)
    fatal: bool = False

    def count(self, fate: str, n: int = 1):
        self.fates[fate] = self.fates.get(fate, 0) + n

    def add(self, msg: str, fatal: bool = False):
        self.findings.append(("FATAL: " if fatal else "") + msg)
        self.fatal = self.fatal or fatal

    def reconciles(self) -> bool:
        return sum(self.fates.values()) == self.rows_read

    def to_dict(self) -> dict:
        return {"source": self.source, "layout": self.layout, "rows_read": self.rows_read, "fates": self.fates,
                "reconciles": self.reconciles(), "nonstock_items": self.nonstock_items, "findings": self.findings, "fatal": self.fatal}

    def summary(self) -> str:
        status = "REJECTED" if self.fatal else "PASSED"
        out = [f"[{self.layout}] {Path(self.source).name}: {self.rows_read:,} rows read, {status}",
               "  fates: " + ", ".join(f"{k} {v:,}" for k, v in sorted(self.fates.items())),
               f"  every row accounted for: {self.reconciles()}"]
        out += [f"  - {f}" for f in self.findings]
        return "\n".join(out)


def _read_raw(path: Path) -> pd.DataFrame:
    """Read every cell as text, no header, so report title rows and group rows survive."""
    if path.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        df = pd.read_excel(path, header=None, dtype=str)
    else:
        import csv
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
            rows = list(csv.reader(fh))     # report exports have ragged rows (title lines, totals)
        width = max((len(r) for r in rows), default=0)
        df = pd.DataFrame([r + [""] * (width - len(r)) for r in rows], dtype=str)
    return df.fillna("").astype(str).apply(lambda c: c.str.strip())


def _find_header(raw: pd.DataFrame, need=("date", "qty")) -> int:
    for r in range(min(len(raw), 40)):
        cells = {_norm(v) for v in raw.iloc[r].tolist() if v}
        hits = {f for f in need if any(s in cells for s in SYNONYMS[f])}
        if len(hits) == len(need):
            return r
    raise ValueError("could not find a header row with a date column and a quantity column in the first 40 rows")


def _map_columns(header: list, given: dict | None) -> dict:
    """field -> column index. `given` (field -> header text) wins over automatic matching."""
    normed = [_norm(h) for h in header]
    out = {}
    for f, syn in SYNONYMS.items():
        if given and f in given:
            want = _norm(given[f])
            if want not in normed:
                raise ValueError(f"column '{given[f]}' for {f} not found; columns are {header}")
            out[f] = normed.index(want)
            continue
        for s in syn:  # synonyms are in priority order
            if s in normed and normed.index(s) not in out.values():
                out[f] = normed.index(s)
                break
    return out


def _num(s: str) -> float:
    s = str(s).strip().replace(",", "").replace("$", "").replace("£", "").replace("€", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    try:
        return float(s)
    except ValueError:
        return np.nan


def _hash(name: str, salt: str) -> str:
    return "" if not name else hashlib.sha256((salt + "|" + name.strip().lower()).encode()).hexdigest()[:16]


def read_export(path, layout: str = "auto", columns: dict | None = None, salt: str = "pilot",
                date_format: str | None = None) -> tuple[pd.DataFrame, HealthReport]:
    path = Path(path)
    raw = _read_raw(path)
    rep = HealthReport(str(path), layout)
    h = _find_header(raw)
    header = raw.iloc[h].tolist()
    cols = _map_columns(header, columns)
    if layout == "auto":
        title = " ".join(raw.iloc[:h].values.ravel()).lower()
        layout = ("qbo" if "product/service" in title or "product service" in title else
                  "qbd" if "sales by item detail" in title else "generic")
        rep.layout = layout
    missing = [f for f in ("date", "qty") if f not in cols]
    if missing:
        rep.add(f"missing required columns {missing}; header was {header}", fatal=True)
        return pd.DataFrame(columns=STD_COLUMNS), rep
    grouped = "item" not in cols          # QuickBooks reports put the item on its own group row
    if grouped and layout == "generic":
        layout = rep.layout = "grouped"

    body = raw.iloc[h + 1:]
    rep.rows_read = len(body)
    out, current_item = [], None
    # If both sales orders and invoices are present, the same sale is in the file twice: keep invoices only.
    drop_orders = False
    if "txn_type" in cols:
        types = {_norm(v) for v in body.iloc[:, cols["txn_type"]].tolist() if v}
        if types & {"sales order", "salesord"} and types & {"invoice", "custinvc", "cash sale", "cashsale", "sales receipt"}:
            drop_orders = True
            rep.add("file holds both sales orders and invoices; sales orders set aside so no sale is counted twice")
    for idx, row in body.iterrows():
        vals = row.tolist()
        nonempty = [v for v in vals if v]
        lead = next((v for v in vals if v), "")
        if not nonempty:
            rep.count("blank"); continue
        if re.match(r"^(total|totals|grand total)\b", lead, re.I):
            rep.count("total_row"); continue
        date_s = vals[cols["date"]]
        qty = _num(vals[cols["qty"]])
        if not date_s and grouped and len(nonempty) <= 2 and np.isnan(qty):
            current_item = lead                # a group heading such as "Widget A" or "Inventory"
            rep.count("group_heading"); continue
        if not date_s or re.search(r"(gmt|am|pm)\s*$", date_s.lower()) and len(nonempty) == 1:
            rep.count("footer_or_note"); continue
        d = pd.to_datetime(date_s, format=date_format, errors="coerce")
        if pd.isna(d):
            rep.count("bad_date"); continue
        item = vals[cols["item"]] if "item" in cols else current_item
        if not item:
            rep.count("no_item"); continue
        ttype = vals[cols["txn_type"]] if "txn_type" in cols else ""
        tnorm = _norm(ttype)
        if tnorm not in SALE_TYPES:
            rep.count(f"not_a_sale:{ttype}"); continue
        if drop_orders and tnorm in ("sales order", "salesord"):
            rep.count("sales_order_duplicate"); continue
        price = _num(vals[cols["unit_price"]]) if "unit_price" in cols else np.nan
        amount = _num(vals[cols["amount"]]) if "amount" in cols else np.nan
        if np.isnan(qty):
            rep.count("no_quantity"); continue
        if tnorm in CREDIT_TYPES and qty > 0:
            qty = -qty
        if np.isnan(price) and not np.isnan(amount) and qty:
            price = abs(amount / qty)
        if NONSTOCK_WORDS.search(item):
            rep.nonstock_items[item] = rep.nonstock_items.get(item, 0) + 1
            rep.count("nonstock_item"); continue
        cust = vals[cols["customer"]] if "customer" in cols else ""
        doc = vals[cols["doc"]] if "doc" in cols else ""
        out.append((d, doc, item.strip(), qty, price, _hash(cust, salt), ttype, int(idx)))
        rep.count("kept")
    df = pd.DataFrame(out, columns=STD_COLUMNS)
    _health_checks(df, rep)
    return df, rep


def _health_checks(df: pd.DataFrame, rep: HealthReport) -> None:
    if df.empty:
        rep.add("no sales lines were found", fatal=True); return
    rep.add(f"{len(df):,} sales lines, {df['item'].nunique():,} items, {df['date'].min().date()} to {df['date'].max().date()}")
    span_w = (df["date"].max() - df["date"].min()).days / 7
    if span_w < 40:
        rep.add(f"only {span_w:.0f} weeks of history; a backtest needs at least 40 (12 to learn, 8 to train, 20 to test)", fatal=True)
    wk = df.groupby(df["date"].dt.to_period("W-SUN")).size()
    full = pd.period_range(wk.index.min(), wk.index.max(), freq="W-SUN")
    wk = wk.reindex(full, fill_value=0)
    low = wk[wk < 0.25 * wk.median()]
    if len(low):
        rep.add(f"{len(low)} weeks with under a quarter of the usual lines (closures or missing data): "
                + ", ".join(str(p.start_time.date()) for p in low.index[:12]) + (" ..." if len(low) > 12 else ""))
    if wk.iloc[-1] < 0.6 * wk.median():
        rep.add(f"the last week ({wk.index[-1].start_time.date()}) looks partial ({wk.iloc[-1]} lines vs median {wk.median():.0f}); "
                "it will be dropped")
    neg = (df["qty"] < 0).sum()
    if neg:
        rep.add(f"{neg:,} credit or return lines ({neg / len(df):.1%}); kept as negative quantities")
    if df["date"].dt.hour.eq(0).all() and df["date"].dt.minute.eq(0).all():
        rep.add("dates carry no time of day: weekly stock analysis works; order arrival timing cannot be measured from this file")
    zero = (df["unit_price"].fillna(0) <= 0).sum()
    if zero:
        rep.add(f"{zero:,} lines with no or zero price (samples, replacements or missing data)")
    dup = df.duplicated(subset=["date", "doc", "item", "qty", "unit_price"]).sum()
    if dup:
        rep.add(f"{dup:,} exact repeat lines; kept, since one invoice can list the same item twice")
    if rep.nonstock_items:
        top = sorted(rep.nonstock_items.items(), key=lambda kv: -kv[1])[:8]
        rep.add("set aside as non-stock charges: " + ", ".join(f"{k} ({v})" for k, v in top))
