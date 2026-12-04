"""is3_t1_olist.py: Stage B test T1 (docs/is3/PREREGISTRATION_STAGE_B.md), run once.
Does real seller handling time grow with weekly volume the way a queue predicts?
Writes results/is3_t1_olist.json and results/is3_t1_seller_weeks.csv.gz."""
from __future__ import annotations

import json, sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
import olist as OL  # noqa: E402

CAL = (pd.Timestamp("2017-01-01"), pd.Timestamp("2017-12-31"))
TEST = (pd.Timestamp("2018-01-01"), pd.Timestamp("2018-08-20"))

o = OL.load("olist_orders_dataset.csv", parse_dates=["order_approved_at", "order_delivered_carrier_date"])
it = OL.load("olist_order_items_dataset.csv")
log = {"orders_total": len(o)}
o = o[o.order_status == "delivered"]; log["delivered"] = len(o)
o = o.dropna(subset=["order_approved_at", "order_delivered_carrier_date"]); log["both_times_present"] = len(o)
ns = it.groupby("order_id").seller_id.agg(["nunique", "first"])
one = ns[ns["nunique"] == 1]["first"]
o = o[o.order_id.isin(one.index)].copy(); log["single_seller"] = len(o)
o["seller"] = o.order_id.map(one)
o["H"] = (o.order_delivered_carrier_date - o.order_approved_at).dt.total_seconds() / 3600
bad = (o.H <= 0) | (o.H > 1440)
log["removed_H_le_0"] = int((o.H <= 0).sum()); log["removed_H_gt_1440"] = int((o.H > 1440).sum())
o = o[~bad]; log["orders_used"] = len(o)
o["week"] = o.order_approved_at.dt.to_period("W-SUN").dt.start_time

sw = o.groupby(["seller", "week"]).agg(lam=("order_id", "size"), H=("H", "mean")).reset_index()
sw["part"] = np.where((sw.week >= CAL[0]) & (sw.week <= CAL[1]), "cal", np.where((sw.week >= TEST[0]) & (sw.week <= TEST[1]), "test", "other"))
tot = o.groupby("seller").size()
cnt = sw.pivot_table(index="seller", columns="part", values="lam", aggfunc="size", fill_value=0)
elig = [s for s in cnt.index if tot[s] >= 100 and cnt.loc[s].get("cal", 0) >= 10 and cnt.loc[s].get("test", 0) >= 10]
log["sellers_scored"] = len(elig)
S = sw[sw.seller.isin(elig) & sw.part.isin(["cal", "test"])].copy()

# O1: direction
rhos = []
for s, g in S.groupby("seller"):
    r = sp.spearmanr(g.lam, g.H).statistic
    if np.isfinite(r):
        rhos.append(r)
rhos = np.array(rhos)
w = sp.wilcoxon(rhos, alternative="greater")
O1 = {"median_spearman": float(np.median(rhos)), "share_positive": float((rhos > 0).mean()), "p": float(w.pvalue), "n": len(rhos)}
O1["pass"] = O1["p"] < 0.05

# O2: shape (terciles of each seller's own volume)
parts = []
for s, g in S.groupby("seller"):
    g = g.copy(); g["rel"] = g.H / g.H.median()
    g["terc"] = pd.qcut(g.lam.rank(method="first"), 3, labels=[1, 2, 3])
    parts.append(g)
T = pd.concat(parts)
med = T.groupby("terc", observed=True).rel.median()
O2 = {"T1": float(med[1]), "T2": float(med[2]), "T3": float(med[3])}
O2["pass"] = bool(O2["T3"] > O2["T1"] and (O2["T3"] - O2["T2"]) > (O2["T2"] - O2["T1"]))

# O3: per-seller queue curve vs constant, fit on 2017, predict 2018
rows, capped = [], 0
for s, g in S.groupby("seller"):
    c, t = g[g.part == "cal"], g[g.part == "test"]
    lmax = c.lam.max()
    best = None
    for kap in np.exp(np.linspace(np.log(1.01 * lmax), np.log(50 * lmax), 200)):
        gg = 1.0 / (1.0 - c.lam.values / kap)
        sh = float((c.H.values * gg).sum() / (gg * gg).sum())
        sse = float(((c.H.values - sh * gg) ** 2).sum())
        if best is None or sse < best[0]:
            best = (sse, kap, sh)
    _, kap, sh = best
    rho = t.lam.values / kap
    capped += int((rho >= 0.95).sum())
    pred = sh / (1.0 - np.minimum(rho, 0.95))
    base = c.H.mean()
    mq, mb = float(np.abs(t.H.values - pred).mean()), float(np.abs(t.H.values - base).mean())
    rows.append({"seller": s, "kappa": kap, "s": sh, "max_cal_rho": float(lmax / kap), "mae_queue": mq, "mae_const": mb, "ratio": mq / mb if mb > 0 else np.nan})
F = pd.DataFrame(rows)
O3 = {"median_ratio": float(F.ratio.median()), "share_queue_wins": float((F.ratio < 1).mean()), "test_weeks_capped": capped,
      "median_fitted_peak_utilization_2017": float(F.max_cal_rho.median())}
O3["pass"] = bool(O3["median_ratio"] < 1 and O3["share_queue_wins"] >= 0.5)

pct = lambda x: {f"p{q}": float(np.percentile(x, q)) for q in (10, 50, 90)}  # noqa: E731
res = {"log": log, "O1": O1, "O2": O2, "O3": O3, "passed": int(O1["pass"]) + int(O2["pass"]) + int(O3["pass"]),
       "handling_hours_all_orders": pct(o.H), "handling_hours_scored_sellers": pct(o[o.seller.isin(elig)].H),
       "seller_median_H_hours": pct(o[o.seller.isin(elig)].groupby("seller").H.median()),
       "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
(ROOT / "results" / "is3_t1_olist.json").write_text(json.dumps(res, indent=1))
S.merge(F[["seller", "kappa", "s"]], on="seller").to_csv(ROOT / "results" / "is3_t1_seller_weeks.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
print(json.dumps(res, indent=1))
