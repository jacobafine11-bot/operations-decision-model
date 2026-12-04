"""is3_backtest.py: the pre-registered year-2 backtest (docs/is3/PREREGISTRATION_STAGE_C.md, B1-B7).

  python analysis/is3_backtest.py --dry            exercises every step on year 1 only (history Dec-May,
                                                   "target" Jun-Nov). Numbers mean nothing; checks the code.
  python analysis/is3_backtest.py <original xlsx>  THE REAL RUN. Needs the seal lifted (UNSEAL_APPROVED.txt). Run once.
"""
from __future__ import annotations

import json, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sp

ROOT = Path(__file__).resolve().parents[1]
for sub in ("adapters", "model", "analysis"):
    sys.path.insert(0, str(ROOT / sub))
import compound as CP  # noqa: E402
import online_retail_ii as ORI  # noqa: E402
import opsmodel as M  # noqa: E402
import is3_clean  # noqa: E402
import is3_pipeline as PL  # noqa: E402

DRY = sys.argv[1] == "--dry"
MARGIN, HOLD, PROMISE, WAGE = 0.40, 0.25, 816_632.0, 16_000.0

y1 = ORI.load_year1()
y1["fate"] = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz").fate.values
if DRY:
    cut = pd.Timestamp("2010-06-07")
    hist, tgt = y1[y1.InvoiceDate < cut].copy(), y1[y1.InvoiceDate >= cut].copy()
    T0, T1 = cut, pd.Timestamp("2010-11-22")
else:
    y2 = ORI.load_year2(sys.argv[1])
    y2["fate"] = is3_clean.clean(y2).values
    hist, tgt = y1, y2
    T0, T1 = pd.Timestamp("2010-12-06"), pd.Timestamp("2011-11-28")
allrows = pd.concat([hist, tgt], ignore_index=True)
k = allrows[allrows.fate == "kept"].copy(); k["product"] = k.StockCode.str.upper()
k["week"] = k.InvoiceDate.dt.to_period("W-SUN").dt.start_time
W0 = pd.Timestamp("2009-12-07")
k = k[(k.week >= W0) & (k.week <= T1)]
ipw = k.groupby("week").Invoice.nunique().reindex(pd.date_range(W0, T1, freq="7D"), fill_value=0)
weeks = [w for w in ipw.index if ipw[w] >= 0.25 * ipw.median()]
wi = {w: i for i, w in enumerate(weeks)}; NW = len(weeks)
k = k[k.week.isin(wi)]; k["wi"] = k.week.map(wi)
start = next(i for i, w in enumerate(weeks) if w >= T0)
prods = sorted(k["product"].unique()); pi = {p: i for i, p in enumerate(prods)}
U = np.zeros((len(prods), NW)); Lc = np.zeros_like(U); PRs = np.zeros_like(U); PRn = np.zeros_like(U); lines = defaultdict(list)
for p, w, q, pr in zip(k["product"].map(pi).values, k.wi.values, k.Quantity.values, k.Price.values):
    U[p, w] += q; Lc[p, w] += 1; PRs[p, w] += pr; PRn[p, w] += 1; lines[(p, w)].append(int(q))
price = np.where(PRn > 0, PRs / np.maximum(PRn, 1), np.nan)

hist_rows = PL.features(U, Lc, lines, price, PL.WIN, start)
D = PL.features(U, Lc, lines, price, start, NW)
D = PL.add_f2(D, start, train_rows=hist_rows)
D["F1"] = D.F0 * D.r
D = D[D.F2.notna()].reset_index(drop=True)

# ---------------------------------------------------------------- B1-B3 (v3 vs old, base costs)
rec = []
for r in D.itertuples():
    so, _ = PL.stock(r, "old", MARGIN, HOLD); sn, pm = PL.stock(r, "v3", MARGIN, HOLD)
    rec.append({"i": r.i, "y": r.y, "S_old": so, "S_v3": sn, "pred": float(np.cumsum(pm)[min(sn, pm.size - 1)]),
                "c_old": PL.realized_cost(so, r.y, r.price, MARGIN, HOLD), "c_v3": PL.realized_cost(sn, r.y, r.price, MARGIN, HOLD)})
R = pd.DataFrame(rec); nweeks = R.i.nunique()
cov, pred = float((R.y <= R.S_v3).mean()), float(R.pred.mean())
saving_py = (R.c_old.sum() - R.c_v3.sum()) * 52 / nweeks


# ---------------------------------------------------------------- B4 (the T2 rule: window sizes, Poisson, tau 0.90)
def s_t2(r, F):
    f_ = getattr(r, F); ratio = f_ / r.F0 if r.F0 > 0 else 0
    if not np.isfinite(ratio) or ratio <= 0:
        return 0
    return int(np.searchsorted(np.cumsum(CP.pmf_fft(r.lam * ratio, CP.size_pmf(r.qs))), 0.90 - 1e-12))


t2 = {F: 0.0 for F in ("F0", "F1", "F2")}
for r in D.itertuples():
    for F in t2:
        t2[F] += PL.realized_cost(s_t2(r, F), r.y, r.price, MARGIN, HOLD)
best_simple = min(t2["F0"], t2["F1"]); ml_saving = 1 - t2["F2"] / best_simple

# ---------------------------------------------------------------- B5, B6 (busy months, busy hours) from kept invoices
inv_all = k.groupby("Invoice").InvoiceDate.first()
ih, it_ = inv_all[inv_all < T0], inv_all[(inv_all >= T0) & (inv_all <= T1 + pd.Timedelta(days=6))]
mh = ih.groupby(ih.dt.month).size(); mt = it_.groupby(it_.dt.strftime("%Y-%m")).size()
pairs = [(mh.get(int(m[5:]), np.nan), v) for m, v in mt.items()]
pairs = [(a, b) for a, b in pairs if np.isfinite(a)]
rho_m = float(sp.spearmanr([a for a, _ in pairs], [b for _, b in pairs]).statistic) if len(pairs) >= 3 else float("nan")
busiest_actual = mt.idxmax()
share = lambda s: float(((s.dt.hour >= 10) & (s.dt.hour <= 14)).mean())  # noqa: E731
b6 = {"share_hist": share(ih), "share_target": share(it_), "peak_hist": int(ih.dt.hour.mode()[0]), "peak_target": int(it_.dt.hour.mode()[0])}

# ---------------------------------------------------------------- B7 (flow sweep on the target period's arrival pattern)
days = pd.date_range(it_.min().normalize(), it_.max().normalize(), freq="D")
df_ = pd.DataFrame({"m": it_.dt.strftime("%Y-%m"), "d": it_.dt.dayofweek, "h": it_.dt.hour})
cnt = df_.groupby(["m", "d", "h"]).size()
ndays = pd.Series(1, index=days).groupby([days.strftime("%Y-%m"), days.dayofweek]).sum()
slots = [(lam_c / ndays[(m, d)], ndays[(m, d)]) for (m, d, h), lam_c in cnt.items()]
peak = max(s[0] for s in slots)


def wait_hours(svc, c, speed=1.0):
    mu = 60.0 / svc * speed
    return sum(l_ * M.mmc(l_, mu, c, service_cv=0.8).Wq * n for l_, n in slots) if all(l_ / (mu * c) < 0.999 for l_, _ in slots) else float("inf")


def ptl(svc, cw=5.0):
    c0 = next(c for c in range(1, 80) if peak * svc / 60 / c <= 0.85)
    c1 = next(c for c in range(1, 80) if peak * svc / 60 / (1 / 0.70) / c <= 0.85)
    return (wait_hours(svc, c0) - wait_hours(svc, c1, 1 / 0.70)) * cw + (c0 - c1) * WAGE - (60000 / 5 + 3000)


def reslot(svc, cw=5.0):
    sp_ = 1 / (1 - 0.15 * 0.78)
    c0 = next(c for c in range(1, 80) if peak * svc / 60 / c <= 0.85)
    c1 = next(c for c in range(1, 80) if peak * svc / 60 / sp_ / c <= 0.85)
    return (wait_hours(svc, c0) - wait_hours(svc, c1, sp_)) * cw + (c0 - c1) * WAGE - 600


p10, p15 = ptl(10), ptl(15)
best_flow = max(p10, reslot(10))

card = [
    {"id": "B1", "what": "v3 coverage minus its prediction (points)", "value": (cov - pred) * 100, "pass": abs(cov - pred) <= 0.025},
    {"id": "B2", "what": "v3 realized cost vs old rule", "value": R.c_v3.sum() / R.c_old.sum() - 1, "pass": R.c_v3.sum() <= 0.8 * R.c_old.sum()},
    {"id": "B3", "what": "Realized saving per year vs promise 816,632", "value": saving_py, "pass": saving_py > 0 and saving_py >= 0.4 * PROMISE},
    {"id": "B4", "what": "F2 cost below the better simple method (share)", "value": ml_saving, "pass": ml_saving >= 0.02},
    {"id": "B5", "what": "Monthly orders: Spearman vs same month last year; busiest month", "value": [rho_m, busiest_actual],
     "pass": bool(rho_m >= 0.6 and busiest_actual.endswith("-11"))},
    {"id": "B6", "what": "Share of orders 10:00-14:59 and peak hour", "value": b6,
     "pass": abs(b6["share_target"] - b6["share_hist"]) <= 0.03 and b6["peak_target"] == b6["peak_hist"]},
    {"id": "B7", "what": "Inventory still first; pick-to-light below 5k at 10 min and above 5k at 15 min", "value": {"saving_per_year": saving_py, "ptl_10": p10, "ptl_15": p15, "best_flow": best_flow},
     "pass": bool(saving_py > best_flow and p10 < 5000 and p15 > 5000)}]
res = {"mode": "DRY RUN on year 1 (numbers mean nothing)" if DRY else "REAL: year 2, run once", "product_weeks": int(len(R)), "weeks": int(nweeks),
       "card": card, "passed": int(sum(bool(c["pass"]) for c in card)), "t2_costs": t2, "coverage": cov, "predicted": pred,
       "cost_old": float(R.c_old.sum()), "cost_v3": float(R.c_v3.sum()), "monthly_target": {m: int(v) for m, v in mt.items()},
       "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
out = ROOT / "results" / ("is3_backtest_DRYRUN.json" if DRY else "is3_backtest.json")
out.write_text(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
print(json.dumps({k_: res[k_] for k_ in ("mode", "product_weeks", "weeks", "passed")}, indent=1))
for c in card:
    print(c["id"], "PASS" if c["pass"] else "FAIL", c["value"] if not isinstance(c["value"], float) else round(c["value"], 4))
