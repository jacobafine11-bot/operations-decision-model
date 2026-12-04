"""is3_b2.py: Stage B2 (docs/is3/PREREGISTRATION_STAGE_B2.md), run once.
B2-1: fresh lookalike company (seed 20261205), gated. Also the seen Stage B company (seed 20261204), reported.
B2-2: the real case company, year 1, reported."""
from __future__ import annotations

import json, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for sub in ("adapters", "model", "analysis"):
    sys.path.insert(0, str(ROOT / sub))
import compound as CP  # noqa: E402
import online_retail_ii as ORI  # noqa: E402
import is3_pipeline as PL  # noqa: E402

MARGIN, HOLD, NPROD = 0.40, 0.25, 400
VARIANTS = ("old", "v1", "v2", "v3")

df = ORI.load_year1()
df["fate"] = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz").fate.values
k = df[df.fate == "kept"].copy(); k["product"] = k.StockCode.str.upper()
k["week"] = k.InvoiceDate.dt.to_period("W-SUN").dt.start_time
FIRST, LAST = pd.Timestamp("2009-12-07"), pd.Timestamp("2010-11-22")
k = k[(k.week >= FIRST) & (k.week <= LAST)]
ipw = k.groupby("week").Invoice.nunique().reindex(pd.date_range(FIRST, LAST, freq="7D"), fill_value=0)
weeks = [w for w in ipw.index if ipw[w] >= 0.25 * ipw.median()]
NW = len(weeks); wi = {w: i for i, w in enumerate(weeks)}


def lookalike(seed):
    """The T3b generator, unchanged except the seed."""
    rng = np.random.default_rng(seed)
    season = k.groupby("week").Quantity.sum().reindex(weeks).values; season = season / season.mean()
    per = k.groupby("product").agg(lines=("Quantity", "size"), price=("Price", "mean"))
    donors = per[per.lines >= 10].index.values
    qty = k.groupby("product").Quantity.apply(np.array)
    rate_pool = (per.lines / NW).values; rate_pool = rate_pool[rate_pool >= 6 / 12 / 2]
    base = rng.choice(rate_pool, NPROD); donor = rng.choice(donors, NPROD)
    f_true = [CP.size_pmf(qty[d]) for d in donor]; price = per.price[donor].values
    lam_true = base[:, None] * season[None, :]
    U = np.zeros((NPROD, NW)); Lc = np.zeros((NPROD, NW)); lines = defaultdict(list)
    for p in range(NPROD):
        for w in range(NW):
            n = rng.poisson(lam_true[p, w])
            if n:
                q = rng.choice(np.arange(f_true[p].size), n, p=f_true[p])
                U[p, w] = q.sum(); Lc[p, w] = n; lines[(p, w)] = list(q)
    return U, Lc, lines, price, lam_true, f_true


def run_lookalike(seed):
    U, Lc, lines, price, lam_true, f_true = lookalike(seed)
    D = PL.add_f2(PL.features(U, Lc, lines, price, PL.WIN, NW), PL.WIN + 8)
    D = D[D.F2.notna()]
    acc = {v: {"true": 0.0, "model": 0.0, "hit": 0, "pred": 0.0} for v in VARIANTS}
    oracle, n = 0.0, 0
    model_old_under_v3 = 0.0
    for r in D.itertuples():
        pt = CP.pmf_fft(lam_true[r.p, r.i], f_true[r.p]); cr = CP.critical_ratio(price[r.p], MARGIN, HOLD)
        oracle += PL.exp_cost(int(np.searchsorted(np.cumsum(pt), cr - 1e-12)), pt, price[r.p], MARGIN, HOLD); n += 1
        S = {}
        for v in VARIANTS:
            s_, pm = PL.stock(r, v, MARGIN, HOLD); S[v] = (s_, pm)
            acc[v]["true"] += PL.exp_cost(s_, pt, price[r.p], MARGIN, HOLD)
            acc[v]["hit"] += int(r.y <= s_)
            if pm is not None:
                acc[v]["model"] += PL.exp_cost(s_, pm, price[r.p], MARGIN, HOLD)
                acc[v]["pred"] += float(np.cumsum(pm)[min(s_, pm.size - 1)])
        model_old_under_v3 += PL.exp_cost(S["old"][0], S["v3"][1], price[r.p], MARGIN, HOLD)
    out = {"product_weeks": n, "oracle_true_cost": oracle}
    for v in VARIANTS:
        a = acc[v]
        out[v] = {"true_cost": a["true"], "gap_vs_oracle": a["true"] / oracle - 1, "coverage": a["hit"] / n,
                  "predicted_coverage": a["pred"] / n if v != "old" else None}
    vt = acc["old"]["true"] - acc["v3"]["true"]; vm = model_old_under_v3 - acc["v3"]["model"]
    out["value_full_fix"] = {"truth": vt, "model": vm, "rel_err": vm / vt - 1 if vt else None}
    return out


fresh = run_lookalike(20261205)
seen = run_lookalike(20261204)
v3 = fresh["v3"]; vf = fresh["value_full_fix"]
card = [{"id": "L1", "what": "Coverage vs own prediction (points)", "value": (v3["coverage"] - v3["predicted_coverage"]) * 100,
         "pass": abs(v3["coverage"] - v3["predicted_coverage"]) <= 0.02},
        {"id": "L2", "what": "True cost vs oracle", "value": v3["gap_vs_oracle"], "pass": abs(v3["gap_vs_oracle"]) <= 0.15},
        {"id": "L3", "what": "Value of full fix vs old rule: model vs truth", "value": vf["rel_err"],
         "pass": bool(vf["truth"] != 0 and np.sign(vf["model"]) == np.sign(vf["truth"]) and abs(vf["rel_err"]) <= 0.25)}]

# ------------------------------------------------------------------ B2-2: the real company, year 1 (reported)
k["wi"] = k.week.map(wi); k = k[k.wi.notna()]; k["wi"] = k.wi.astype(int)
prods = sorted(k["product"].unique()); pi = {p: i for i, p in enumerate(prods)}
U = np.zeros((len(prods), NW)); Lc = np.zeros((len(prods), NW)); PRs = np.zeros((len(prods), NW)); PRn = np.zeros((len(prods), NW)); lines = defaultdict(list)
for p, w, q, pr in zip(k["product"].map(pi).values, k.wi.values, k.Quantity.values, k.Price.values):
    U[p, w] += q; Lc[p, w] += 1; PRs[p, w] += pr; PRn[p, w] += 1; lines[(p, w)].append(int(q))
price = np.where(PRn > 0, PRs / np.maximum(PRn, 1), np.nan)
D = PL.add_f2(PL.features(U, Lc, lines, price, PL.WIN, NW), PL.WIN + 8)
D = D[D.F2.notna()]
real = {}
for v in VARIANTS:
    S, pred, cost = [], [], 0.0
    for r in D.itertuples():
        s_, pm = PL.stock(r, v, MARGIN, HOLD); S.append(s_)
        if pm is not None:
            pred.append(float(np.cumsum(pm)[min(s_, pm.size - 1)]))
        cost += PL.realized_cost(s_, r.y, r.price, MARGIN, HOLD)
    S = np.array(S)
    real[v] = {"coverage": float((D.y.values <= S).mean()), "predicted_coverage": float(np.mean(pred)) if pred else None,
               "realized_cost": cost, "avg_stock": float(S.mean())}
real["product_weeks"] = int(len(D))

res = {"fresh_lookalike_seed_20261205": fresh, "seen_lookalike_seed_20261204": seen, "card": card, "passed": int(sum(c["pass"] for c in card)),
       "real_year1_reported": real, "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
(ROOT / "results" / "is3_b2.json").write_text(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
print(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
