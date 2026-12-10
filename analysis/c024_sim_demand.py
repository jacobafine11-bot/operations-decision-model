"""C-024 (docs/PREREGISTRATION_C024.md): the demand-shape rule (C-023 Upgrade 1) vs Equation 8 vs the oracle on
three fresh simulated companies built from the real wholesaler's traits. Run once. Writes results/c024_sim_demand.json."""
from __future__ import annotations

import json, math, sys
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
import demand as DM  # noqa: E402
import online_retail_ii as ORI  # noqa: E402
from guardrails import ModelError  # noqa: E402

MARGIN, HOLD, NPROD, WIN = 0.40, 0.25, 400, 12
COMPANIES = {"S1": dict(seed=20261210, scale=1.0, nb=False), "S2": dict(seed=20261211, scale=1.0, nb=True),
             "S3": dict(seed=20261212, scale=0.3, nb=False)}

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


def company(seed, scale, nb):
    rng = np.random.default_rng(seed)
    base = rng.choice(rate_pool, NPROD) * scale; donor = rng.choice(donors, NPROD)
    f_true = [CP.size_pmf(qty[d]) for d in donor]; price = per.price[donor].values
    phi = rng.choice(phis, NPROD) if nb else np.ones(NPROD)
    lam = base[:, None] * season[None, :]
    U = np.zeros((NPROD, NW)); Lc = np.zeros((NPROD, NW)); lines = defaultdict(list)
    for p in range(NPROD):
        for w in range(NW):
            m = lam[p, w]
            if phi[p] > 1.0001:
                n = rng.negative_binomial(m / (phi[p] - 1), 1 / phi[p])
            else:
                n = rng.poisson(m)
            if n:
                q = rng.choice(np.arange(f_true[p].size), n, p=f_true[p])
                U[p, w] = q.sum(); Lc[p, w] = n; lines[(p, w)] = list(q)
    return U, Lc, lines, price, lam, f_true, phi


def exp_cost(S, pm, pc, hc):
    kk = np.arange(pm.size)
    return hc * float((np.clip(S - kk, 0, None) * pm).sum()) + pc * float((np.clip(kk - S, 0, None) * pm).sum())


def sb_class(series):
    nz = series[series > 0]
    if nz.size < 2:
        return "too_sparse"
    adi = series.size / nz.size; cv2 = (nz.std() / nz.mean()) ** 2
    return ("smooth" if cv2 < 0.49 else "erratic") if adi < 1.32 else ("intermittent" if cv2 < 0.49 else "lumpy")


def run(name, seed, scale, nb):
    U, Lc, lines, price, lam, f_true, phi = company(seed, scale, nb)
    cls = [sb_class(U[p]) for p in range(NPROD)]
    rows, fam, refused = [], defaultdict(int), 0
    for i in range(WIN, NW):
        for p in range(NPROD):
            lw = Lc[p, i - WIN:i]; u = U[p, i - WIN:i]
            if lw.sum() < 6 or (u > 0).sum() < 4:
                continue
            pr = price[p]; pc, hc = MARGIN * pr, HOLD * (1 - MARGIN) * pr / 52; cr = pc / (pc + hc)
            qh = [q for j in range(0, i) for q in lines.get((p, j), [])]
            try:
                dm, _ = DM.choose_demand_model(qh, lw, u, cr, bulk="keep")
            except ModelError:
                refused += 1; continue
            r = DM.newsvendor(dm, pc, hc); fam[dm.family] += 1
            mu, sd = u.mean(), u.std(ddof=1)
            Sn = int(math.ceil(mu + sd * sp.norm.ppf(cr) - 1e-9)) if sd > 0 else int(math.ceil(mu))
            pt = CP.pmf_nb_fft(lam[p, i], phi[p], f_true[p]) if phi[p] > 1.0001 else CP.pmf_fft(lam[p, i], f_true[p])
            So = int(np.searchsorted(np.cumsum(pt), cr - 1e-12))
            rows.append(dict(p=p, i=i, cls=cls[p], y=U[p, i], pred=r.prob_no_stockout, SK=r.S_star, Sn=max(Sn, 0), So=So,
                             cK=exp_cost(r.S_star, pt, pc, hc), cN=exp_cost(max(Sn, 0), pt, pc, hc), cO=exp_cost(So, pt, pc, hc),
                             val=(1 - MARGIN) * pr))
    D = pd.DataFrame(rows)

    def summ(G):
        return {"product_weeks": int(len(G)), "rule_vs_eq8": float(G.cK.sum() / G.cN.sum() - 1),
                "rule_vs_oracle": float(G.cK.sum() / G.cO.sum() - 1), "eq8_vs_oracle": float(G.cN.sum() / G.cO.sum() - 1),
                "coverage_rule_realized": float((G.y <= G.SK).mean()), "coverage_rule_predicted": float(G.pred.mean()),
                "coverage_eq8_realized": float((G.y <= G.Sn).mean()),
                "stock_value_rule_vs_eq8": float((G.SK * G.val).sum() / max((G.Sn * G.val).sum(), 1e-9) - 1)}
    s = summ(D)
    s["G1_pass"] = s["rule_vs_eq8"] <= -0.10
    s["G2_gap_points"] = 100 * (s["coverage_rule_realized"] - s["coverage_rule_predicted"])
    s["G2_pass"] = abs(s["G2_gap_points"]) <= 2.5
    s["by_class"] = {c: summ(G) for c, G in D.groupby("cls")}
    s["families"] = dict(fam); s["refused_product_weeks"] = refused
    s["products_by_class"] = pd.Series(cls).value_counts().to_dict()
    return s


res = {name: run(name, **cfg) for name, cfg in COMPANIES.items()}
res["phi_pool"] = {"n": int(phis.size), "median": float(np.median(phis)), "p90": float(np.quantile(phis, 0.9))}
res["passed"] = {n: bool(res[n]["G1_pass"] and res[n]["G2_pass"]) for n in COMPANIES}
res["all_passed"] = all(res["passed"].values())
res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
(ROOT / "results" / "c024_sim_demand.json").write_text(json.dumps(res, indent=1))
for n in COMPANIES:
    r = res[n]
    print(f"{n}: rule vs eq8 {r['rule_vs_eq8']:+.1%} (G1 {'PASS' if r['G1_pass'] else 'FAIL'}) | coverage {r['coverage_rule_realized']:.1%} "
          f"vs predicted {r['coverage_rule_predicted']:.1%} (G2 {'PASS' if r['G2_pass'] else 'FAIL'}, {r['G2_gap_points']:+.2f} pts) | "
          f"rule vs oracle {r['rule_vs_oracle']:+.1%}, eq8 vs oracle {r['eq8_vs_oracle']:+.1%} | eq8 cov {r['coverage_eq8_realized']:.1%} | "
          f"stock value {r['stock_value_rule_vs_eq8']:+.1%} | n {r['product_weeks']}, refused {r['refused_product_weeks']} | {r['families']}")
    print("   by class:", {c: (round(v['rule_vs_eq8'], 3), v['product_weeks']) for c, v in r["by_class"].items()})
print("phi pool", res["phi_pool"], "ALL PASSED" if res["all_passed"] else "NOT ALL PASSED")
