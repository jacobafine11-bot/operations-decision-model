"""is3_t2_forecast.py: Stage B test T2 (docs/is3/PREREGISTRATION_STAGE_B.md), run once.
F0 window mean vs F1 level-adjusted (D12) vs F2 LightGBM, scored in dollars through the D11 stock rule.
Writes results/is3_t2_forecast.json and results/is3_t2_pairs.csv.gz."""
from __future__ import annotations

import json, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for sub in ("adapters", "model"):
    sys.path.insert(0, str(ROOT / sub))
import compound as CP  # noqa: E402
import online_retail_ii as ORI  # noqa: E402
import lightgbm as lgb  # noqa: E402

TAU, WIN, SEED = 0.90, 12, 20261204
FIRST, LAST = pd.Timestamp("2009-12-07"), pd.Timestamp("2010-11-22")
EVAL0 = pd.Timestamp("2010-03-01")
BASE = dict(hold_rate=0.25, margin=0.40)

df = ORI.load_year1()
df["fate"] = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz").fate.values
k = df[df.fate == "kept"].copy()
k["product"] = k.StockCode.str.upper()
k["week"] = k.InvoiceDate.dt.to_period("W-SUN").dt.start_time
k = k[(k.week >= FIRST) & (k.week <= LAST)]
ipw = k.groupby("week").Invoice.nunique().reindex(pd.date_range(FIRST, LAST, freq="7D"), fill_value=0)
weeks = [w for w in ipw.index if ipw[w] >= 0.25 * ipw.median()]
wi = {w: i for i, w in enumerate(weeks)}
k = k[k.week.isin(wi)]; k["wi"] = k.week.map(wi)
NW = len(weeks)
prods = sorted(k["product"].unique()); pi = {p: i for i, p in enumerate(prods)}
U = np.zeros((len(prods), NW)); Lc = np.zeros((len(prods), NW)); PR = np.zeros((len(prods), NW)); PRn = np.zeros((len(prods), NW))
lines = defaultdict(list)
for p, w, q, pr in zip(k["product"].map(pi).values, k.wi.values, k.Quantity.values, k.Price.values):
    U[p, w] += q; Lc[p, w] += 1; PR[p, w] += pr; PRn[p, w] += 1; lines[(p, w)].append(int(q))
C = U.sum(0)

# ------------------------------------------------------------------ build every eligible product-week (forecast origin = start of week i)
rows = []
for i in range(WIN, NW):
    r_i = C[i - 4:i].mean() / C[i - WIN:i].mean()
    for p in range(len(prods)):
        lw = Lc[p, i - WIN:i]
        if lw.sum() < 6 or (U[p, i - WIN:i] > 0).sum() < 4:
            continue
        qs = [q for j in range(i - WIN, i) for q in lines.get((p, j), [])]
        u = U[p, i - WIN:i]
        rows.append({"p": p, "i": i, "y": U[p, i], "F0": u.mean(), "F1": u.mean() * r_i, "F3": U[p, i - 1],
                     "lag1": U[p, i - 1], "lag2": U[p, i - 2], "lag3": U[p, i - 3], "lag4": U[p, i - 4], "m4": U[p, i - 4:i].mean(), "m12": u.mean(),
                     "lines_wk": lw.sum() / WIN, "size_mean": float(np.mean(qs)), "size_med": float(np.median(qs)), "zero_share": float((u == 0).mean()),
                     "price": PR[p, i - WIN:i].sum() / max(PRn[p, i - WIN:i].sum(), 1), "r": r_i, "c_last": C[i - 1], "lam": lw.sum() / WIN, "qs": qs})
D = pd.DataFrame(rows)
FEAT = ["lag1", "lag2", "lag3", "lag4", "m4", "m12", "lines_wk", "size_mean", "size_med", "zero_share", "price", "r", "c_last"]
D["F2"] = np.nan
first_ml = WIN + 8
for k0 in range(first_ml, NW, 4):
    tr = D[D.i < k0]
    if tr.i.nunique() < 8:
        continue
    m = lgb.LGBMRegressor(objective="tweedie", tweedie_variance_power=1.3, n_estimators=300, learning_rate=0.05, num_leaves=31,
                          min_child_samples=50, random_state=SEED, verbose=-1, deterministic=True, force_row_wise=True)
    m.fit(tr[FEAT], tr.y)
    sel = (D.i >= k0) & (D.i < k0 + 4)
    D.loc[sel, "F2"] = m.predict(D.loc[sel, FEAT])
D["week"] = [str(weeks[i].date()) for i in D.i]
D = D[pd.to_datetime(D.week) >= EVAL0].reset_index(drop=True)


def stock(lam, qs, ratio):
    if not np.isfinite(ratio) or ratio <= 0:
        return 0
    cdf = np.cumsum(CP.pmf_fft(lam * ratio, CP.size_pmf(qs)))
    return int(np.searchsorted(cdf, TAU - 1e-12))


for F in ("F0", "F1", "F2"):
    D[f"S_{F}"] = [stock(l, q, f / m) if np.isfinite(f) else -1 for l, q, f, m in zip(D.lam, D.qs, D[F], D.F0)]


def costs(d, F, hold_rate, margin):
    S, y, pr = d[f"S_{F}"].values, d.y.values, d.price.values
    h = hold_rate * (1 - margin) * pr / 52
    return float((h * np.clip(S - y, 0, None)).sum()), float((margin * pr * np.clip(y - S, 0, None)).sum())


def score(d, F):
    hc, sc = costs(d, F, **BASE)
    e = np.abs(d.y - d[F]).sum()
    return {"pairs": int(len(d)), "total_cost": hc + sc, "holding_cost": hc, "shortage_cost": sc, "coverage": float((d.y <= d[f"S_{F}"]).mean()),
            "WAPE": float(e / d.y.sum()), "MASE": float(e / np.abs(d.y - d.F3).sum()), "avg_stock": float(d[f"S_{F}"].mean())}


common = D[D.F2.notna()]
res = {"common": {F: score(common, F) for F in ("F0", "F1", "F2")},
       "all_mar_nov_simple": {F: score(D, F) for F in ("F0", "F1")}, "common_weeks": [common.week.min(), common.week.max()]}
c = res["common"]; best_simple = min(("F0", "F1"), key=lambda F: c[F]["total_cost"])
ml_margin = 1 - c["F2"]["total_cost"] / c[best_simple]["total_cost"]
winner = "F2" if ml_margin >= 0.02 else best_simple
res["selection"] = {"best_simple": best_simple, "ml_saving_vs_best_simple": ml_margin, "ml_clears_2pct": bool(ml_margin >= 0.02),
                    "selected": winner, "selected_coverage_ok": bool(0.85 <= c[winner]["coverage"] <= 0.95)}
sweep = []
for hr in (0.15, 0.25, 0.40):
    for mg in (0.20, 0.40, 0.50):
        tc = {F: sum(costs(common, F, hr, mg)) for F in ("F0", "F1", "F2")}
        bs = min(("F0", "F1"), key=tc.get)
        sweep.append({"hold_rate": hr, "margin": mg, **{f"cost_{F}": v for F, v in tc.items()}, "winner": "F2" if 1 - tc["F2"] / tc[bs] >= 0.02 else bs})
res["sweep"] = sweep
res["by_month_common"] = {m: {F: float((g.y <= g[f"S_{F}"]).mean()) for F in ("F0", "F1", "F2")} for m, g in common.groupby(common.week.str[:7])}
res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
(ROOT / "results" / "is3_t2_forecast.json").write_text(json.dumps(res, indent=1))
D.drop(columns=["qs"]).assign(product=[prods[p] for p in D.p]).to_csv(ROOT / "results" / "is3_t2_pairs.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
print(json.dumps({k_: res[k_] for k_ in ("common", "selection", "common_weeks")}, indent=1))
print([(s["hold_rate"], s["margin"], s["winner"]) for s in sweep])
print(json.dumps(res["by_month_common"], indent=0))
