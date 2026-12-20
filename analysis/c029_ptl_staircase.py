"""C-029: break the pick-to-light value (is3_backtest.py B7) into whole pickers saved, wait value and system cost, for
picking times of 6 to 25 minutes. Same staffing rule (peak hour at most 85% busy), speed-up (30%), wage (GBP 16,000),
system cost (GBP 60,000 over 5 years + GBP 3,000 a year) and wait value (GBP 5 an hour) as the backtest. Needs the
year-2 file path as argv[1]."""
import sys, numpy as np, pandas as pd
from pathlib import Path
ROOT = Path('/home/claude/operations-decision-model')
for s in ("adapters","model","analysis"): sys.path.insert(0, str(ROOT/s))
import online_retail_ii as ORI, opsmodel as M, is3_clean
WAGE=16_000.0
y1 = ORI.load_year1(); y1["fate"] = pd.read_csv(ORI.OUT/"derived"/"row_fate.csv.gz").fate.values
y2 = ORI.load_year2(sys.argv[1]); y2["fate"] = is3_clean.clean(y2).values
T0, T1 = pd.Timestamp("2010-12-06"), pd.Timestamp("2011-11-28")
k = pd.concat([y1,y2],ignore_index=True); k = k[k.fate=="kept"]
inv_all = k.groupby("Invoice").InvoiceDate.first()
it_ = inv_all[(inv_all >= T0) & (inv_all <= T1 + pd.Timedelta(days=6))]
days = pd.date_range(it_.min().normalize(), it_.max().normalize(), freq="D")
df_ = pd.DataFrame({"m": it_.dt.strftime("%Y-%m"), "d": it_.dt.dayofweek, "h": it_.dt.hour})
cnt = df_.groupby(["m","d","h"]).size()
ndays = pd.Series(1, index=days).groupby([days.strftime("%Y-%m"), days.dayofweek]).sum()
slots = [(lam_c / ndays[(m, d)], ndays[(m, d)]) for (m, d, h), lam_c in cnt.items()]
peak = max(s[0] for s in slots)
def wait_hours(svc, c, speed=1.0):
    mu = 60.0/svc*speed
    return sum(l_*M.mmc(l_, mu, c, service_cv=0.8).Wq*n for l_, n in slots)
print("orders/yr", len(it_), "peak orders/hr", round(peak,2), "total order-slots weighted", round(sum(l*n for l,n in slots)))
rows = []
for svc in range(6, 26):
    c0 = next(c for c in range(1,80) if peak*svc/60/c <= 0.85)
    c1 = next(c for c in range(1,80) if peak*svc/60/(1/0.70)/c <= 0.85)
    w0, w1 = wait_hours(svc,c0), wait_hours(svc,c1,1/0.70)
    wait_val=(w0-w1)*5.0; staff=(c0-c1)*WAGE; cost=60000/5+3000
    rows.append(dict(minutes=svc, pickers_before=c0, pickers_after=c1, wait_hours_before=w0, wait_hours_after=w1, wait_value=wait_val, staff_saving=staff, system_cost=cost, net=wait_val+staff-cost))
    print(f"{svc} min: pickers {c0}->{c1}, peak busy {peak*svc/60/c0:.2f}->{peak*svc*0.7/60/c1:.2f}, wait hrs/yr {w0:,.0f}->{w1:,.0f}, wait value {wait_val:,.0f}, staff saving {staff:,.0f}, cost {cost:,.0f}, net {wait_val+staff-cost:,.0f}")
import json
json.dump({"note": "C-029: pick-to-light value broken into parts across picking times (same code and inputs as is3_backtest.py B7; year-2 order times)", "rows": rows},
          open(ROOT / "results" / "c029_ptl_staircase.json", "w"), indent=1, default=float)
