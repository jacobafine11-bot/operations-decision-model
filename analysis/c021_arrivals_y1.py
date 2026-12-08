"""C-021 A3: Ca,1^2 of the case company's outside orders, Year 1 only. Writes results/c021_arrivals_y1.json."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for s in ("adapters", "analysis", "pipeline"):
    sys.path.insert(0, str(ROOT / s))
import pandas as pd  # noqa: E402
import online_retail_ii as ORI, is3_clean as CL, arrivals as AR  # noqa: E402

df = ORI.load_year1()
df["fate"] = CL.clean(df)
t = df[df.fate == "kept"].groupby("Invoice").InvoiceDate.first()
out = {}
for cells in ("month_weekday_month", "month_weekday", "month"):
    r = AR.measure_arrival_scv(t, seed=20261208, cells=cells)
    out[cells] = r.__dict__
print(json.dumps(out, indent=1))
(ROOT / "results" / "c021_arrivals_y1.json").write_text(json.dumps(out, indent=1))
