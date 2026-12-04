"""export_is3.py: data for the site's IS3 data room page. Run from the repo root:
    python site/export_is3.py
Writes site/is3.json (summary, audit, cleaning log) and site/is3_raw/YYYY-MM.csv (every year-1 row,
unchanged values, plus fate and source_row, one file per month so the page loads one month at a time)."""
import json, sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
import online_retail_ii as ORI  # noqa: E402

A = json.loads((ROOT / "results" / "is3_year1_audit.json").read_text())
man = json.loads((ORI.OUT / "manifest.json").read_text())
df = ORI.load_year1()
df["fate"] = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz").fate.values
df["month"] = df.InvoiceDate.dt.strftime("%Y-%m")
out_dir = ROOT / "site" / "is3_raw"; out_dir.mkdir(exist_ok=True)
cols = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country", "fate", "source_row"]
months = {}
for m, g in df.groupby("month"):
    g = g[cols].copy(); g["InvoiceDate"] = g.InvoiceDate.dt.strftime("%Y-%m-%d %H:%M")
    g["Customer ID"] = g["Customer ID"].astype("Int64")
    g.to_csv(out_dir / f"{m}.csv", index=False)
    months[m] = {"rows": len(g), "fate": g.fate.value_counts().to_dict(), "kept_units": int(g.loc[g.fate == "kept", "Quantity"].sum())}
inv = pd.read_csv(ORI.OUT / "derived" / "invoices.csv.gz", parse_dates=["t"])
wo = pd.read_csv(ORI.OUT / "derived" / "stock_writeoffs.csv")
keep = {k: A[k] for k in A if k not in ("weekly_orders",)}
J = {"manifest": man, "audit": keep, "weekly_orders": A["weekly_orders"], "months": months,
     "hours": {int(k): int(v) for k, v in inv.t.dt.hour.value_counts().sort_index().items()},
     "weekday": inv.t.dt.day_name().value_counts().reindex(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]).fillna(0).astype(int).to_dict(),
     "writeoffs": wo.head(300).fillna("").astype(str).values.tolist(), "writeoff_cols": list(wo.columns)}
d11 = ROOT / "results" / "is3_d11_test.json"
if d11.exists():
    J["d11"] = json.loads(d11.read_text())
    pr = pd.read_csv(ROOT / "results" / "is3_d11_pairs.csv.gz")
    cols_p = ["product", "week", "gated", "demand", "lam"] + [f"{c}_{t}" for t in (0.8, 0.9, 0.95) for c in ("Sc", "Sn")]
    pr["lam"] = pr["lam"].round(3); pr["gated"] = pr["gated"].astype(int)
    pr[cols_p].to_csv(ROOT / "site" / "is3_d11_pairs.csv", index=False)
sys.path.insert(0, str(ROOT / "analysis"))
import is3_scoreboard as SB  # noqa: E402
J["scoreboard"] = SB.scoreboard()
(ROOT / "site" / "is3.json").write_text(json.dumps(J, separators=(",", ":"), default=str))
tot = sum(v["rows"] for v in months.values())
assert tot == A["raw_rows"], tot
print("rows", tot, "is3.json", (ROOT / "site" / "is3.json").stat().st_size)
