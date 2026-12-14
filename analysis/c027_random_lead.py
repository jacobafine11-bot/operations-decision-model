"""C-027 (docs/PREREGISTRATION_C027.md): random supplier lead times. D17 (lead-time mixture) vs D16 at the mean lead
time vs the textbook normal rule with lead-time variance, week-by-week inventory simulation with backorders, each
order drawing its own lead time (orders may cross). Seeds from env C027_SEEDS. Writes results/c027_<tag>.json."""
from __future__ import annotations
import os

import json, math, sys
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sp

ROOT = Path(__file__).resolve().parents[1]
for sub in ("adapters", "model", "analysis"):
    sys.path.insert(0, str(ROOT / sub))
import compound as CP  # noqa: E402
import demand as DM  # noqa: E402
import online_retail_ii as ORI  # noqa: E402
from guardrails import ModelError  # noqa: E402

MARGIN, HOLD, NPROD, WIN = 0.40, 0.25, 400, 12
SEEDS = tuple(int(x) for x in os.environ.get("C027_SEEDS", "20261299").split(","))
TAG = os.environ.get("C027_TAG", "dev")
CASES = {"V1": {1: 1/3, 2: 1/3, 3: 1/3}, "V2": {k: 1/7 for k in range(1, 8)}}
NP2 = 200
WARM = 16

# ---- the real company's year 1, exactly as is3_b2.py builds it (the T3b generator's inputs)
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
# real window dispersion (phi) of weekly line counts, for S2
wl = k.groupby(["product", "week"]).size().unstack(fill_value=0).reindex(columns=weeks, fill_value=0).values
phis = []
for row in wl:
    for i in range(WIN, NW, 4):
        w_ = row[i - WIN:i]
        if w_.sum() >= 6 and w_.mean() > 0:
            phis.append(max(1.0, w_.var(ddof=1) / w_.mean()))
phis = np.array(phis)



def sb_class(series):
    nz = series[series > 0]
    if nz.size < 2:
        return "too_sparse"
    adi = series.size / nz.size; cv2 = (nz.std() / nz.mean()) ** 2
    return ("smooth" if cv2 < 0.49 else "erratic") if adi < 1.32 else ("intermittent" if cv2 < 0.49 else "lumpy")


SEAS = np.tile(season, 3); T = SEAS.size
RULES = ("d17", "d16_mean", "normal_ltv")


def levels(lines_hist, Lc, U, t, lp, pc, hc):
    lw, u = Lc[t - WIN:t], U[t - WIN:t]
    qh = [q for j in range(t) for q in lines_hist[j]]
    EL = sum(L * q for L, q in lp.items()); VL = sum(L * L * q for L, q in lp.items()) - EL ** 2
    mu, sd = u.mean(), max(u.std(ddof=1), 1e-9)
    # textbook (Silver, Pyke & Thomas): sigma^2 = (R + E[L]) sd^2 + mu^2 Var(L), normal at the same target
    rn = DM.newsvendor(DM.Normal(mu * (1 + EL), math.sqrt((1 + EL) * sd ** 2 + mu ** 2 * VL)), pc, hc)
    out = {"normal_ltv": max(int(math.ceil(rn.S_star - 1e-9)), 0)}
    try:
        dm, _ = DM.choose_demand_model(qh, lw, u, pc / (pc + hc), bulk="keep")
        r17 = DM.reorder_level_random_lead(dm, 1, lp, pc, hc)
        r16 = DM.reorder_level(dm, 1, int(round(EL)), pc, hc)
        out.update(d17=int(r17.S_star), d16_mean=int(r16.S_star))
        return out, r17.prob_no_stockout
    except ModelError:
        m = int(math.ceil(mu * (1 + EL))); out.update(d17=m, d16_mean=m); return out, None


def run_company(seed):
    rng = np.random.default_rng(seed)
    base = rng.choice(rate_pool, NP2); donor = rng.choice(donors, NP2)
    f_true = [CP.size_pmf(qty[d]) for d in donor]; price = per.price[donor].values
    lam = base[:, None] * SEAS[None, :]
    D_all = np.zeros((NP2, T)); Lc_all = np.zeros((NP2, T)); LH = []
    for p in range(NP2):
        hist = []
        for t in range(T):
            n = rng.poisson(lam[p, t])
            q = list(rng.choice(np.arange(f_true[p].size), n, p=f_true[p])) if n else []
            hist.append([int(x) for x in q]); D_all[p, t] = sum(q); Lc_all[p, t] = n
        LH.append(hist)
    res = {}
    for case, lp in CASES.items():
        Ls = np.array(sorted(lp)); Lp = np.array([lp[k] for k in Ls])
        lead_draw = rng.choice(Ls, size=(NP2, T), p=Lp)          # one lead time per order, shared by all rules
        tot = {r: {"hold": 0.0, "short": 0.0, "instock": 0, "weeks": 0} for r in RULES}
        pred, real = [], []
        for p in range(NP2):
            pc, hc = MARGIN * price[p], HOLD * (1 - MARGIN) * price[p] / 52
            NI = {r: None for r in RULES}; due = {r: defaultdict(float) for r in RULES}; onord = {r: 0.0 for r in RULES}
            for t in range(WIN, T):
                S, pr = levels(LH[p], Lc_all[p], D_all[p], t, lp, pc, hc)
                for r in RULES:
                    if NI[r] is None:
                        NI[r] = S[r]
                    arr = due[r].pop(t, 0.0); NI[r] += arr; onord[r] -= arr
                    q = max(S[r] - (NI[r] + onord[r]), 0)
                    if q:
                        due[r][t + int(lead_draw[p, t])] += q; onord[r] += q
                    before = NI[r]; NI[r] -= D_all[p, t]
                    if t >= WARM:
                        tot[r]["hold"] += hc * max(NI[r], 0); tot[r]["short"] += pc * max(0.0, D_all[p, t] - max(before, 0))
                        tot[r]["weeks"] += 1; tot[r]["instock"] += int(NI[r] >= 0)
                if pr is not None and t >= WARM:
                    pred.append(pr); real.append(int(NI["d17"] >= 0))
        out = {r: {"cost": tot[r]["hold"] + tot[r]["short"], "holding": tot[r]["hold"], "shortage": tot[r]["short"],
                   "in_stock_share": tot[r]["instock"] / tot[r]["weeks"]} for r in RULES}
        out["predicted"] = float(np.mean(pred)); out["G1_gap_points"] = 100 * (out["d17"]["in_stock_share"] - out["predicted"])
        out["G1"] = abs(out["G1_gap_points"]) <= 2.5
        out["d17_vs_normal_ltv"] = out["d17"]["cost"] / out["normal_ltv"]["cost"] - 1; out["G2"] = out["d17_vs_normal_ltv"] < 0  # pre-registered rule: lower cost
        out["d16mean_gap_points"] = 100 * (out["d16_mean"]["in_stock_share"] - out["predicted"])
        out["d17_vs_d16_mean"] = out["d17"]["cost"] / out["d16_mean"]["cost"] - 1; out["G3"] = out["d17_vs_d16_mean"] < 0
        res[case] = out
    return res

res = {str(s): run_company(s) for s in SEEDS}
cases = [(s, L) for s in res for L in res[s]]
res["passed"] = {k: sum(bool(res[s][L][k]) for s, L in cases) for k in ("G1", "G2", "G3")}
res["all_passed"] = all(v == len(cases) for v in res["passed"].values())
res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
(ROOT / "results" / f"c027_{TAG}.json").write_text(json.dumps(res, indent=1, default=float))
for s, L in cases:
    x = res[s][L]
    print(f"{s} {L}: d17 in-stock {x['d17']['in_stock_share']:.1%} vs pred {x['predicted']:.1%} ({x['G1_gap_points']:+.2f}, G1 {x['G1']}) | "
          f"vs normal+LT var {x['d17_vs_normal_ltv']:+.1%} (G2 {x['G2']}) | vs D16 at mean {x['d17_vs_d16_mean']:+.1%} (G3 {x['G3']}) | "
          f"in-stock d17/d16mean/normal {x['d17']['in_stock_share']:.1%}/{x['d16_mean']['in_stock_share']:.1%}/{x['normal_ltv']['in_stock_share']:.1%}")
print("passed", res["passed"], "of", len(cases), "| ALL" if res["all_passed"] else "| NOT ALL")
