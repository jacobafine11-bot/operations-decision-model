"""Pilot intake and backtest checks: known-answer exports in each layout, the privacy rule, and the freeze locks.
Run: python tests/test_pilot.py"""
import csv
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pilot"))
import backtest as BT  # noqa: E402
import intake as IN  # noqa: E402

ok = fail = 0


def check(name, cond, detail=""):
    global ok, fail
    ok += bool(cond); fail += (not cond)
    print(("PASS  " if cond else "FAIL  ") + name + (f"  ({detail})" if detail else ""))


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        csv.writer(f).writerows(rows)


tmp = Path(tempfile.mkdtemp())

# 1. QuickBooks Online layout: title rows, item group rows, totals, a credit memo shown positive, a fee line, a footer.
qbo = [["Acme Supply"], ["Sales by Product/Service Detail"], ["January 1 - December 31, 2025"], [""],
       ["", "Date", "Transaction Type", "Num", "Customer", "Memo/Description", "Qty", "Sales Price", "Amount", "Balance"],
       ["Mop Head"], ["", "01/06/2025", "Invoice", "1001", "Joe's Diner", "Mop", "10", "4.50", "45.00", "45.00"],
       ["", "01/07/2025", "Credit Memo", "1002", "Joe's Diner", "Mop return", "2", "4.50", "-9.00", "36.00"],
       ["Total for Mop Head", "", "", "", "", "", "8", "", "36.00", ""],
       ["Paper Towel (case)"], ["", "01/08/2025", "Sales Receipt", "1003", "City Gym", "", "1,200", "$1.10", "1,320.00", ""],
       ["Total for Paper Towel (case)", "", "", "", "", "", "1200", "", "1320.00", ""],
       ["Delivery Fee"], ["", "01/08/2025", "Invoice", "1003", "City Gym", "", "1", "25.00", "25.00", ""],
       ["Total for Delivery Fee"], ["TOTAL", "", "", "", "", "", "", "", "1381.00", ""], [""],
       ["Monday, Dec 08, 2026 09:00:00 AM GMT-05:00"]]
write_csv(tmp / "qbo.csv", qbo)
L, rep = IN.read_export(tmp / "qbo.csv")
check("QBO: layout detected", rep.layout == "qbo", rep.layout)
check("QBO: every row has a fate", rep.reconciles(), rep.fates)
check("QBO: 3 stock lines kept, fee set aside", len(L) == 3 and rep.nonstock_items == {"Delivery Fee": 1}, f"{len(L)} {rep.nonstock_items}")
check("QBO: credit memo becomes negative", L.loc[L.doc == "1002", "qty"].iloc[0] == -2)
check("QBO: thousands separator and $ parsed", L.loc[L.doc == "1003", "qty"].iloc[0] == 1200 and L.loc[L.doc == "1003", "unit_price"].iloc[0] == 1.10)
check("QBO: item taken from group row", set(L.item) == {"Mop Head", "Paper Towel (case)"})
check("privacy: no customer name in output", not L.astype(str).apply(lambda c: c.str.contains("Diner|Gym")).any().any())
check("privacy: same customer, same key", L.loc[L.doc == "1001", "customer_key"].iloc[0] == L.loc[L.doc == "1002", "customer_key"].iloc[0])

# 2. QuickBooks Desktop layout: nested group headings (type, then item).
qbd = [["Acme Supply"], ["Sales by Item Detail"], ["January 2025"], ["", "", "Type", "Date", "Num", "Memo", "Name", "Qty", "Sales Price", "Amount"],
       ["Inventory"], ["", "Bleach 1gal"], ["", "", "Invoice", "01/02/2025", "77", "", "ABC Co", "6", "3.00", "18.00"],
       ["", "Total Bleach 1gal", "", "", "", "", "", "6", "", "18.00"], ["Total Inventory"]]
write_csv(tmp / "qbd.csv", qbd)
L, rep = IN.read_export(tmp / "qbd.csv")
check("QBD: layout and item from nested group", rep.layout == "qbd" and list(L.item) == ["Bleach 1gal"] and rep.reconciles(), f"{rep.layout} {list(L.item)}")

# 3. NetSuite flat file holding both sales orders and invoices for the same sale.
ns = pd.DataFrame({"Internal ID": [1, 2, 3], "Date": ["1/2/2025"] * 3, "Type": ["Sales Order", "Invoice", "Invoice"],
                   "Document Number": ["SO1", "INV1", "INV2"], "Name": ["A", "A", "B"], "Item": ["X", "X", "Y"],
                   "Quantity": [5, 5, 3], "Item Rate": [2, 2, 7], "Amount": [10, 10, 21]})
ns.to_csv(tmp / "ns.csv", index=False)
L, rep = IN.read_export(tmp / "ns.csv")
check("NetSuite: sales order not double counted", L.qty.sum() == 8 and rep.fates.get("sales_order_duplicate") == 1, rep.fates)

# 4. Generic file with odd column names, mapped by hand.
pd.DataFrame({"Ship Date": ["2025-03-01"], "Part #": ["Z9"], "Ship Qty": [4], "Unit $": [9.5]}).to_csv(tmp / "g.csv", index=False)
L, rep = IN.read_export(tmp / "g.csv", columns={"date": "Ship Date", "item": "Part #", "qty": "Ship Qty", "unit_price": "Unit $"})
check("generic: column map works", len(L) == 1 and L.qty.iloc[0] == 4 and L.unit_price.iloc[0] == 9.5)
check("generic: short history flagged as fatal", rep.fatal)

# 5. Backtest locks, on 60 synthetic weeks of lumpy demand for 12 items.
rng = np.random.default_rng(7)
rows = []
for w in range(60):
    for it in range(12):
        for _ in range(rng.poisson(3 + it % 4)):
            rows.append((pd.Timestamp("2024-01-01") + pd.Timedelta(days=7 * w + int(rng.integers(0, 5))), f"D{w}",
                         f"SKU{it}", float(rng.choice([1, 2, 3, 24], p=[.5, .25, .2, .05])), 10.0 + it, "", "Invoice", 0))
lines = pd.DataFrame(rows, columns=IN.STD_COLUMNS)
d = tmp / "bt"
fz = BT.freeze(lines, d, margin=0.35, hold_rate=0.25, holdout_weeks=20, client="synthetic")
try:
    BT.freeze(lines, d, margin=0.35, hold_rate=0.25); refreeze = False
except FileExistsError:
    refreeze = True
check("freeze: cannot be rewritten in the same folder", refreeze)
res = BT.run(lines, fz, d)
check("backtest: scores held-out weeks only, once", res["held_out_weeks"] > 0 and (d / "BACKTEST_REPORT.md").exists(), res["held_out_weeks"])
check("backtest: costs are finite and coverage in [0,1]",
      all(np.isfinite(b["cost_model_per_year"]) and 0 <= b["coverage_model"] <= 1 for b in res["by_share"].values()))
F = json.loads(fz.read_text()); F["margin"] = 0.9; fz.write_text(json.dumps(F))
try:
    BT.run(lines, fz, d); tamper = False
except ValueError:
    tamper = True
check("freeze: an edited freeze file is refused", tamper)
F["margin"] = 0.35; fz.write_text(json.dumps(F))
try:
    BT.run(lines.assign(qty=lines.qty + (lines.index == 0)), fz, d); changed = False
except ValueError:
    changed = True
check("freeze: changed data is refused", changed)

print(f"\n{ok}/{ok + fail} pilot checks passed")
sys.exit(1 if fail else 0)
