"""C-028 (docs/PREREGISTRATION_C028.md): forecast-error spread (Fix A) and track-record calibration (Fix B) for the IS3
stock rule, run through the production pipeline (is3_pipeline: 12-week features, rolling LightGBM F2, D13-D15 stock
rule) on simulated companies whose demand drifts and whose seasons differ year to year, so the forecast is genuinely
uncertain. Scored product-week by product-week on years 2 and 3. Seeds from env C028_SEEDS; writes results/c028_<tag>.json.

  v3   : current rule. Counts NB(mean = lam * F2/F0, dispersion phi from the 12-week window); the forecast is treated as exact.
  v3A  : Fix A. Dispersion phi + kappa * m, kappa = pooled squared relative error of the line-rate forecast over the
         trailing 26 finished weeks (moment estimator net of the count noise already in phi), so the spread scales
         with the forecast level instead of the quiet window.
  v3AB : Fix A + Fix B. Target probability replaced by the cr-quantile of the trailing 26 finished weeks' randomized
         PIT values u = F(y-1) + V [F(y) - F(y-1)] under v3A (quantile recalibration).
"""
from __future__ import annotations

import json, os, sys
from collections import defaultdict, deque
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

SEEDS = tuple(int(x) for x in os.environ.get("C028_SEEDS", "20261298").split(","))
TAG = os.environ.get("C028_TAG", "dev")
MARGIN, HOLD, NPROD, WIN, CAL = 0.40, 0.25, 300, 12, 26
VARIANTS = ("v3", "v3A", "v3AB")

# ---- real traits of the wholesaler's year 1 (same inputs as C-024)
df = ORI.load_year1()
df["fate"] = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz").fate.values
k = df[df.fate == "kept"].copy(); k["product"] = k.StockCode.str.upper()
k["week"] = k.InvoiceDate.dt.to_period("W-SUN").dt.start_time
FIRST, LAST = pd.Timestamp("2009-12-07"), pd.Timestamp("2010-11-22")
k = k[(k.week >= FIRST) & (k.week <= LAST)]
ipw = k.groupby("week").Invoice.nunique().reindex(pd.date_range(FIRST, LAST, freq="7D"), fill_value=0)
weeks = [w for w in ipw.index if ipw[w] >= 0.25 * ipw.median()]
NW = len(weeks)
season = k.groupby("week").Quantity.sum().reindex(weeks).values; season = season / season.mean()
per = k.groupby("product").agg(lines=("Quantity", "size"), price=("Price", "mean"))
donors = per[per.lines >= 10].index.values
qty = k.groupby("product").Quantity.apply(np.array)
rate_pool = (per.lines / NW).values; rate_pool = rate_pool[rate_pool >= 6 / 12 / 2]
wl = k.groupby(["product", "week"]).size().unstack(fill_value=0).reindex(columns=weeks, fill_value=0).values
phis = np.array([max(1.0, r[i - WIN:i].var(ddof=1) / r[i - WIN:i].mean()) for r in wl for i in range(WIN, NW, 4)
                 if r[i - WIN:i].sum() >= 6 and r[i - WIN:i].mean() > 0])


def company(seed):
    """3 years. Each year's season is scaled by its own factor and shifted by up to 2 weeks; each product's level
    drifts (log AR(1), weekly sd 0.04, persistence 0.97). True line counts NB with a real window dispersion."""
    rng = np.random.default_rng(seed)
    base = rng.choice(rate_pool, NPROD); donor = rng.choice(donors, NPROD)
    f_true = [CP.size_pmf(qty[d]) for d in donor]; price = per.price[donor].values
    phi = rng.choice(phis, NPROD)
    seas = np.concatenate([np.roll(season, int(rng.integers(-2, 3))) * rng.uniform(0.85, 1.15) for _ in range(3)])
    T = seas.size
    drift = np.zeros((NPROD, T)); e = rng.normal(0, 0.04, (NPROD, T))
    for t in range(1, T):
        drift[:, t] = 0.97 * drift[:, t - 1] + e[:, t]
    lam = base[:, None] * seas[None, :] * np.exp(drift)
    U = np.zeros((NPROD, T)); Lc = np.zeros((NPROD, T)); lines = defaultdict(list)
    for p in range(NPROD):
        f = f_true[p]
        for w in range(T):
            m = lam[p, w]
            n = rng.negative_binomial(m / (phi[p] - 1), 1 / phi[p]) if phi[p] > 1.0001 else rng.poisson(m)
            if n:
                q = rng.choice(np.arange(f.size), n, p=f)
                U[p, w] = q.sum(); Lc[p, w] = n; lines[(p, w)] = [int(x) for x in q]
    return U, Lc, lines, price, T


def run(seed):
    U, Lc, lines, price, T = company(seed)
    D = PL.features(U, Lc, lines, price, WIN, T)
    D = PL.add_f2(D, WIN + 8)
    D = D[D.F2.notna()].sort_values(["i", "p"]).reset_index(drop=True)
    D["n"] = Lc[D.p.values, D.i.values]
    vrng = np.random.default_rng(seed + 1)
    hist = deque()                      # per finished week: (sum_dev, sum_m2) for kappa, and list of PIT values under v3A
    out = {v: defaultdict(float) for v in VARIANTS}
    kappas, qstars = [], []
    for i, G in D.groupby("i", sort=True):
        # statistics from the trailing CAL finished weeks only
        recent = list(hist)[-CAL:]
        sd_, sm_ = sum(h[0] for h in recent), sum(h[1] for h in recent)
        kappa = max(0.0, sd_ / sm_) if sm_ > 0 else 0.0
        pits = np.concatenate([h[2] for h in recent]) if recent else np.array([])
        week_dev, week_m2, week_pit = 0.0, 0.0, []
        score = i >= NW                                   # years 2 and 3
        for r in G.itertuples(index=False):
            ratio = r.F2 / r.F0 if r.F0 > 0 else 0.0
            if not np.isfinite(ratio) or ratio <= 0:
                continue
            f = CP.size_pmf(r.qh); m = r.lam * ratio; phi = max(1.0, r.phi)
            cr = CP.critical_ratio(r.price, MARGIN, HOLD)
            pm3 = CP.pmf_nb_fft(m, phi, f)
            pmA = CP.pmf_nb_fft(m, phi + kappa * m, f) if kappa > 0 else pm3
            cA = np.cumsum(pmA)
            qstar = float(np.clip(np.quantile(pits, cr), 0.5, 1 - 1e-6)) if pits.size >= 2000 else cr
            S = {"v3": int(np.searchsorted(np.cumsum(pm3), cr - 1e-12)), "v3A": int(np.searchsorted(cA, cr - 1e-12)),
                 "v3AB": int(np.searchsorted(cA, qstar - 1e-12))}
            prom = {"v3": cr, "v3A": cr, "v3AB": cr}
            y = int(r.y)
            if score:
                for v in VARIANTS:
                    o = out[v]; s = S[v]
                    o["n"] += 1; o["covered"] += int(y <= s); o["promised"] += prom[v]
                    o["hold"] += HOLD * (1 - MARGIN) * r.price / 52 * max(s - y, 0)
                    o["short"] += MARGIN * r.price * max(y - s, 0); o["units_short"] += max(y - s, 0); o["stock"] += s
            # this week's evidence, used only for later weeks
            week_dev += (r.n - m) ** 2 - phi * m; week_m2 += m * m
            Fy1 = float(cA[y - 1]) if 0 < y <= cA.size else (0.0 if y <= 0 else 1.0)
            Fy = float(cA[y]) if y < cA.size else 1.0
            week_pit.append(Fy1 + vrng.random() * (Fy - Fy1))
        hist.append((week_dev, week_m2, np.array(week_pit)))
        if score:
            kappas.append(kappa); qstars.append(float(np.quantile(pits, 0.993)) if pits.size >= 2000 else np.nan)
    res = {}
    for v in VARIANTS:
        o = out[v]
        res[v] = {"product_weeks": int(o["n"]), "coverage": o["covered"] / o["n"], "promised": o["promised"] / o["n"],
                  "gap_points": 100 * (o["covered"] - o["promised"]) / o["n"], "cost": o["hold"] + o["short"],
                  "holding": o["hold"], "shortage": o["short"], "units_short": o["units_short"], "avg_stock": o["stock"] / o["n"]}
    res["kappa_median"] = float(np.median(kappas)); res["kappa_range"] = [float(np.min(kappas)), float(np.max(kappas))]
    res["G1"] = abs(res["v3AB"]["gap_points"]) <= 0.5
    res["G2"] = abs(res["v3AB"]["gap_points"]) < abs(res["v3"]["gap_points"])
    res["G3"] = res["v3AB"]["cost"] < res["v3"]["cost"]
    res["v3AB_vs_v3_cost"] = res["v3AB"]["cost"] / res["v3"]["cost"] - 1
    res["v3A_vs_v3_cost"] = res["v3A"]["cost"] / res["v3"]["cost"] - 1
    return res


res = {str(s): run(s) for s in SEEDS}
res["passed"] = {g: sum(bool(res[str(s)][g]) for s in SEEDS) for g in ("G1", "G2", "G3")}
res["all_passed"] = all(v == len(SEEDS) for v in res["passed"].values())
res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
(ROOT / "results" / f"c028_{TAG}.json").write_text(json.dumps(res, indent=1, default=float))
for s in SEEDS:
    x = res[str(s)]
    print(s, "kappa", round(x["kappa_median"], 4), "|", " | ".join(f"{v}: cov {x[v]['coverage']:.2%} vs {x[v]['promised']:.2%} ({x[v]['gap_points']:+.2f}) cost {x[v]['cost']:,.0f}" for v in VARIANTS))
    print("   G1", x["G1"], "G2", x["G2"], "G3", x["G3"], "| AB vs v3 cost", f"{x['v3AB_vs_v3_cost']:+.1%}", "A vs v3", f"{x['v3A_vs_v3_cost']:+.1%}")
print("passed", res["passed"], "| ALL" if res["all_passed"] else "| NOT ALL")
