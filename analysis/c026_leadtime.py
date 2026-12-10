"""C-026 (docs/PREREGISTRATION_C026.md): D16 lead-time stock rule in a week-by-week inventory simulation with
backorders. Three fresh companies x lead times 1, 2, 4 weeks. Run once. Writes results/c026_leadtime.json."""
from __future__ import annotations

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
SEEDS = (20261219, 20261220, 20261221)
LEADS = (1, 2, 4)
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
RULES = ("d16", "normal_k", "one_week")


def levels(lines_hist, Lc, U, t, L, pc, hc):
    """Order-up-to level and D16's predicted P(D over 1+L weeks <= S) for each rule at review t."""
    lw, u = Lc[t - WIN:t], U[t - WIN:t]
    qh = [q for j in range(t) for q in lines_hist[j]]
    k = 1 + L
    try:
        dm, _ = DM.choose_demand_model(qh, lw, u, pc / (pc + hc), bulk="keep")
        r16 = DM.reorder_level(dm, 1, L, pc, hc)
        r1 = DM.newsvendor(dm, pc, hc)
    except ModelError:
        m = int(math.ceil(u.mean() * k)); return {r: m for r in RULES}, None
    mu, sd = u.mean(), max(u.std(ddof=1), 1e-9)
    rn = DM.newsvendor(DM.Normal(mu * k, sd * math.sqrt(k)), pc, hc)
    return {"d16": int(r16.S_star), "normal_k": max(int(math.ceil(rn.S_star - 1e-9)), 0), "one_week": int(r1.S_star)}, r16.prob_no_stockout


def run_company(seed):
    rng = np.random.default_rng(seed)
    base = rng.choice(rate_pool, NP2); donor = rng.choice(donors, NP2)
    f_true = [CP.size_pmf(qty[d]) for d in donor]; price = per.price[donor].values
    lam = base[:, None] * SEAS[None, :]
    res = {}
    D_all = np.zeros((NP2, T)); Lc_all = np.zeros((NP2, T)); LH = []
    for p in range(NP2):
        hist = []
        for t in range(T):
            n = rng.poisson(lam[p, t])
            q = list(rng.choice(np.arange(f_true[p].size), n, p=f_true[p])) if n else []
            hist.append([int(x) for x in q]); D_all[p, t] = sum(q); Lc_all[p, t] = n
        LH.append(hist)
    cls = [sb_class(D_all[p]) for p in range(NP2)]
    for L in LEADS:
        tot = {r: {"hold": 0.0, "short": 0.0, "instock_weeks": 0, "weeks": 0, "stock_units": 0.0} for r in RULES}
        pred, real = [], []
        bycls = defaultdict(lambda: {r: 0.0 for r in RULES})
        for p in range(NP2):
            pc, hc = MARGIN * price[p], HOLD * (1 - MARGIN) * price[p] / 52
            NI = {r: None for r in RULES}; pipe = {r: deque() for r in RULES}
            pend = {}                                       # t -> predicted prob for d16, scored at end of week t+L
            for t in range(WIN, T):
                S, pr16 = levels(LH[p], Lc_all[p], D_all[p], t, L, pc, hc)
                for r in RULES:
                    if NI[r] is None:
                        NI[r] = S[r]; pipe[r] = deque([0] * L)  # start at the level, nothing in transit
                    arrived = pipe[r].popleft() if L > 0 else 0
                    NI[r] += arrived
                    IP = NI[r] + sum(pipe[r])
                    q = max(S[r] - IP, 0)
                    pipe[r].append(q)
                    before = NI[r]; NI[r] -= D_all[p, t]
                    if t >= WARM:
                        h_ = hc * max(NI[r], 0); s_ = pc * max(0.0, D_all[p, t] - max(before, 0))
                        tot[r]["hold"] += h_; tot[r]["short"] += s_; tot[r]["weeks"] += 1
                        tot[r]["instock_weeks"] += int(NI[r] >= 0); tot[r]["stock_units"] += max(NI[r], 0)
                        bycls[cls[p]][r] += h_ + s_
                if pr16 is not None and t >= WARM:
                    pend[t] = pr16
                if (t - L) in pend:
                    pred.append(pend.pop(t - L)); real.append(int(NI["d16"] >= 0))
        out = {r: {"cost": tot[r]["hold"] + tot[r]["short"], "holding": tot[r]["hold"], "shortage": tot[r]["short"],
                   "in_stock_share": tot[r]["instock_weeks"] / tot[r]["weeks"], "avg_units_on_hand": tot[r]["stock_units"] / tot[r]["weeks"]} for r in RULES}
        out["G1_predicted"] = float(np.mean(pred)); out["G1_realized"] = float(np.mean(real)); out["G1_n"] = len(pred)
        out["G1_gap_points"] = 100 * (out["G1_realized"] - out["G1_predicted"]); out["G1"] = abs(out["G1_gap_points"]) <= 2.5
        out["d16_vs_normal_k"] = out["d16"]["cost"] / out["normal_k"]["cost"] - 1; out["G2"] = out["d16_vs_normal_k"] <= -0.10
        out["d16_vs_one_week"] = out["d16"]["cost"] / out["one_week"]["cost"] - 1; out["G3"] = out["d16_vs_one_week"] < 0
        out["by_class_d16_vs_normal_k"] = {c: v["d16"] / v["normal_k"] - 1 for c, v in bycls.items() if v["normal_k"] > 0}
        res[f"L{L}"] = out
    return res


res = {str(s): run_company(s) for s in SEEDS}
cases = [(s, L) for s in res for L in res[s]]
res["passed"] = {k: sum(bool(res[s][L][k]) for s, L in cases) for k in ("G1", "G2", "G3")}
res["all_passed"] = all(v == len(cases) for v in res["passed"].values())
res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
(ROOT / "results" / "c026_leadtime.json").write_text(json.dumps(res, indent=1, default=float))
for s, L in cases:
    x = res[s][L]
    print(f"{s} {L}: in-stock {x['G1_realized']:.1%} vs pred {x['G1_predicted']:.1%} ({x['G1_gap_points']:+.2f}, G1 {x['G1']}) | "
          f"d16 vs normal {x['d16_vs_normal_k']:+.1%} (G2 {x['G2']}) | vs one-week {x['d16_vs_one_week']:+.1%} (G3 {x['G3']}) | "
          f"in-stock d16/normal/1wk {x['d16']['in_stock_share']:.1%}/{x['normal_k']['in_stock_share']:.1%}/{x['one_week']['in_stock_share']:.1%}")
print("passed", res["passed"], "of", len(cases), "| ALL" if res["all_passed"] else "| NOT ALL")
