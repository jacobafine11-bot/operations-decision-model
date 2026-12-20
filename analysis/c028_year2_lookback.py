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

DRY = False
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

_cache = Path("/tmp/c028_y2_D.pkl")
if _cache.exists():
    D = pd.read_pickle(_cache)
else:
    hist_rows = PL.features(U, Lc, lines, price, PL.WIN, start)
    D = PL.features(U, Lc, lines, price, start, NW)
    D = PL.add_f2(D, start, train_rows=hist_rows)
    D.to_pickle(_cache)
D["F1"] = D.F0 * D.r
D = D[D.F2.notna()].reset_index(drop=True)


# ================================================================ C-028 exploratory look at year 2 (NOT a test)
# Year 2 was opened once in C-020 and is spent. This re-scores the same product-weeks with v3AB (Fix A + Fix B),
# using only weeks before each week stocked (calibration starts empty at the first year-2 week).
CAL = 26
D["n"] = Lc[D.p.values, D.i.values]
vrng = np.random.default_rng(20261220)
KAP = []; hist = []; acc = {v: dict(n=0, cov=0, prom=0.0, cost=0.0, hold=0.0, short=0.0) for v in ("old", "v3", "v3AB")}
for i, G in D.sort_values(["i", "p"]).groupby("i", sort=True):
    rec_ = hist[-CAL:]
    sd_, sm_ = sum(h[0] for h in rec_), sum(h[1] for h in rec_)
    kappa = max(0.0, sd_ / sm_) if sm_ > 0 else 0.0
    pits = np.concatenate([h[2] for h in rec_]) if rec_ else np.array([])
    wd, wm, wp = 0.0, 0.0, []
    for r in G.itertuples(index=False):
        so, _ = PL.stock(r, "old", MARGIN, HOLD)
        ratio = r.F2 / r.F0 if r.F0 > 0 else 0.0
        if not np.isfinite(ratio) or ratio <= 0:
            continue
        f = CP.size_pmf(r.qh); m = r.lam * ratio; phi = max(1.0, r.phi); cr = CP.critical_ratio(r.price, MARGIN, HOLD)
        pm3 = CP.pmf_nb_fft(m, phi, f)
        try:
            pmA = CP.pmf_nb_fft(m, phi + kappa * m, f) if kappa > 0 else pm3
        except Exception:
            print('FAIL week', i, 'kappa', kappa, 'm', m, 'phi', phi, 'size mean', float((np.arange(f.size)*f).sum()), 'fsize', f.size); raise
        cA = np.cumsum(pmA)
        qstar = float(np.clip(np.quantile(pits, cr), 0.5, 1 - 1e-6)) if pits.size >= 2000 else cr
        S = {"old": so, "v3": int(np.searchsorted(np.cumsum(pm3), cr - 1e-12)), "v3AB": int(np.searchsorted(cA, qstar - 1e-12))}
        y = int(r.y)
        for v, s in S.items():
            a = acc[v]; a["n"] += 1; a["cov"] += int(y <= s); a["prom"] += cr
            h_ = HOLD * (1 - MARGIN) * r.price / 52 * max(s - y, 0); sh = MARGIN * r.price * max(y - s, 0)
            a["hold"] += h_; a["short"] += sh; a["cost"] += h_ + sh
        wd += (r.n - m) ** 2 - phi * m; wm += m * m
        Fy1 = float(cA[y - 1]) if 0 < y <= cA.size else (0.0 if y <= 0 else 1.0); Fy = float(cA[y]) if y < cA.size else 1.0
        wp.append(Fy1 + vrng.random() * (Fy - Fy1))
    hist.append((wd, wm, np.array(wp))); KAP.append(kappa)
nweeks = D.i.nunique(); print("kappa by week", [round(x, 3) for x in KAP])
out = {"label": "EXPLORATORY after-the-fact re-score of the spent year 2; not evidence for C-028", "weeks": int(nweeks)}
for v, a in acc.items():
    out[v] = {"product_weeks": a["n"], "coverage": a["cov"] / a["n"], "promised": a["prom"] / a["n"], "cost_per_year": a["cost"] * 52 / nweeks,
              "holding_per_year": a["hold"] * 52 / nweeks, "shortage_per_year": a["short"] * 52 / nweeks}
for v in ("v3", "v3AB"):
    out[f"saving_vs_old_per_year_{v}"] = out["old"]["cost_per_year"] - out[v]["cost_per_year"]
json.dump(out, open(ROOT / "results" / "c028_year2_lookback.json", "w"), indent=1, default=float)
print(json.dumps({k_: out[k_] for k_ in out if k_.startswith("saving")}, indent=1))
for v in ("old", "v3", "v3AB"):
    print(v, f"coverage {out[v]['coverage']:.2%} promised {out[v]['promised']:.2%} cost/yr {out[v]['cost_per_year']:,.0f}")
