"""is3_t3b_lookalike.py: Stage B test T3b (PREREGISTRATION_STAGE_B.md), run once.
A made-up company shaped like the case company, with a known answer key, run through the full
inventory pipeline (T2-selected forecast F2 -> D11 compound stock rule)."""
from __future__ import annotations

import json, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sp

ROOT = Path(__file__).resolve().parents[1]
for sub in ("adapters", "model"):
    sys.path.insert(0, str(ROOT / sub))
import compound as CP  # noqa: E402
import online_retail_ii as ORI  # noqa: E402
import lightgbm as lgb  # noqa: E402

SEED, NPROD, TAU, WIN = 20261204, 400, 0.90, 12
HOLD, MARGIN = 0.25, 0.40
rng = np.random.default_rng(SEED)

# ------------------------------------------------------------------ shape from the real company (year 1)
df = ORI.load_year1()
df["fate"] = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz").fate.values
k = df[df.fate == "kept"].copy(); k["product"] = k.StockCode.str.upper()
k["week"] = k.InvoiceDate.dt.to_period("W-SUN").dt.start_time
FIRST, LAST = pd.Timestamp("2009-12-07"), pd.Timestamp("2010-11-22")
k = k[(k.week >= FIRST) & (k.week <= LAST)]
ipw = k.groupby("week").Invoice.nunique().reindex(pd.date_range(FIRST, LAST, freq="7D"), fill_value=0)
weeks = [w for w in ipw.index if ipw[w] >= 0.25 * ipw.median()]
NW = len(weeks)
season = k.groupby("week").Quantity.sum().reindex(weeks).values
season = season / season.mean()
per = k.groupby("product").agg(lines=("Quantity", "size"), price=("Price", "mean"))
donors = per[per.lines >= 10].index.values
qty = k.groupby("product").Quantity.apply(np.array)
rate_pool = (per.lines / NW).values
rate_pool = rate_pool[rate_pool >= 6 / WIN / 2]  # products active enough to be scored sometimes

# ------------------------------------------------------------------ the made-up company (answer key)
base = rng.choice(rate_pool, NPROD)
donor = rng.choice(donors, NPROD)
f_true = [CP.size_pmf(qty[d]) for d in donor]
price = per.price[donor].values
lam_true = base[:, None] * season[None, :]
U = np.zeros((NPROD, NW)); Lc = np.zeros((NPROD, NW)); lines = defaultdict(list)
for p in range(NPROD):
    for w in range(NW):
        n = rng.poisson(lam_true[p, w])
        if n:
            q = rng.choice(np.arange(f_true[p].size), n, p=f_true[p])
            U[p, w] = q.sum(); Lc[p, w] = n; lines[(p, w)] = list(q)
C = U.sum(0)

# ------------------------------------------------------------------ the pipeline, exactly as on the real company
rows = []
for i in range(WIN, NW):
    r_i = C[i - 4:i].mean() / C[i - WIN:i].mean()
    for p in range(NPROD):
        lw = Lc[p, i - WIN:i]
        if lw.sum() < 6 or (U[p, i - WIN:i] > 0).sum() < 4:
            continue
        qs = [q for j in range(i - WIN, i) for q in lines.get((p, j), [])]
        u = U[p, i - WIN:i]
        rows.append({"p": p, "i": i, "y": U[p, i], "F0": u.mean(), "sd": u.std(ddof=1), "lag1": U[p, i - 1], "lag2": U[p, i - 2], "lag3": U[p, i - 3],
                     "lag4": U[p, i - 4], "m4": U[p, i - 4:i].mean(), "m12": u.mean(), "lines_wk": lw.sum() / WIN, "size_mean": float(np.mean(qs)),
                     "size_med": float(np.median(qs)), "zero_share": float((u == 0).mean()), "price": price[p], "r": r_i, "c_last": C[i - 1],
                     "lam": lw.sum() / WIN, "qs": qs})
D = pd.DataFrame(rows)
FEAT = ["lag1", "lag2", "lag3", "lag4", "m4", "m12", "lines_wk", "size_mean", "size_med", "zero_share", "price", "r", "c_last"]
D["F2"] = np.nan
for k0 in range(WIN + 8, NW, 4):
    tr = D[D.i < k0]
    if tr.i.nunique() < 8:
        continue
    m = lgb.LGBMRegressor(objective="tweedie", tweedie_variance_power=1.3, n_estimators=300, learning_rate=0.05, num_leaves=31,
                          min_child_samples=50, random_state=SEED, verbose=-1, deterministic=True, force_row_wise=True)
    m.fit(tr[FEAT], tr.y)
    sel = (D.i >= k0) & (D.i < k0 + 4)
    D.loc[sel, "F2"] = m.predict(D.loc[sel, FEAT])
D = D[D.F2.notna()].reset_index(drop=True)


def exp_cost(S, pmf, pr):
    kk = np.arange(pmf.size)
    over = float((np.clip(S - kk, 0, None) * pmf).sum()); short = float((np.clip(kk - S, 0, None) * pmf).sum())
    return HOLD * (1 - MARGIN) * pr / 52 * over + MARGIN * pr * short


cr = MARGIN / (MARGIN + HOLD * (1 - MARGIN) / 52)
out = []
for r in D.itertuples():
    ratio = r.F2 / r.F0 if r.F0 > 0 else 0
    f_est = CP.size_pmf(r.qs)
    pm_est = CP.pmf_fft(r.lam * ratio, f_est) if ratio > 0 else np.array([1.0])
    S_c = int(np.searchsorted(np.cumsum(pm_est), TAU - 1e-12))
    S_n = int(np.ceil(r.F0 + sp.norm.ppf(TAU) * r.sd - 1e-9))
    pm_true = CP.pmf_fft(lam_true[r.p, r.i], f_true[r.p])
    cdf_t = np.cumsum(pm_true)
    S_or_cost = int(np.searchsorted(cdf_t, cr - 1e-12)); S_or_tau = int(np.searchsorted(cdf_t, TAU - 1e-12))
    out.append({"y": r.y, "S_c": S_c, "S_n": S_n,
                "true_c": exp_cost(S_c, pm_true, price[r.p]), "true_n": exp_cost(S_n, pm_true, price[r.p]),
                "true_oracle_cost": exp_cost(S_or_cost, pm_true, price[r.p]), "true_oracle_tau": exp_cost(S_or_tau, pm_true, price[r.p]),
                "model_c": exp_cost(S_c, pm_est, price[r.p]), "model_n": exp_cost(S_n, pm_est, price[r.p])})
O = pd.DataFrame(out)
cov = float((O.y <= O.S_c).mean())
gap_cost = O.true_c.sum() / O.true_oracle_cost.sum() - 1
gap_tau = O.true_c.sum() / O.true_oracle_tau.sum() - 1
v_true = O.true_n.sum() - O.true_c.sum(); v_model = O.model_n.sum() - O.model_c.sum()
card = [{"id": "R1", "what": "Realized coverage at 0.90", "value": cov, "pass": 0.85 <= cov <= 0.95},
        {"id": "R2", "what": "True cost of pipeline vs oracle at the true cost-optimal level", "value": gap_cost, "pass": abs(gap_cost) <= 0.15},
        {"id": "R3", "what": "Value of switching normal -> compound: model vs truth", "value": v_model / v_true - 1 if v_true else None,
         "pass": bool(v_true != 0 and np.sign(v_model) == np.sign(v_true) and abs(v_model / v_true - 1) <= 0.25)}]
res = {"product_weeks": len(O), "products": int(D.p.nunique()), "card": card, "passed": int(sum(c_["pass"] for c_ in card)),
       "reported": {"cost_gap_vs_oracle_at_same_tau_0.90": gap_tau, "critical_ratio": cr, "value_true": v_true, "value_model": v_model,
                    "true_cost_pipeline": O.true_c.sum(), "true_cost_oracle_costopt": O.true_oracle_cost.sum(), "true_cost_normal_rule": O.true_n.sum()},
       "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
(ROOT / "results" / "is3_t3b_lookalike.json").write_text(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
print(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
