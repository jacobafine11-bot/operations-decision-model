"""C-025 (docs/PREREGISTRATION_C025.md): is the over-promise the model or the measurement? Three fresh simulated
companies whose own stocking censors their sales; the model is built from those sales. Promised vs measured (on sales)
vs true (on the true demand distribution). Run once. Writes results/c025_censoring.json."""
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
COMPANIES = {"C1": dict(seed=20261213, scale=1.0, nb=False), "C2": dict(seed=20261214, scale=1.0, nb=True),
             "C3": dict(seed=20261215, scale=0.3, nb=False)}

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


Z90 = sp.norm.ppf(0.90)


def cost(S, y, pc, hc):
    return hc * max(S - y, 0) + pc * max(y - S, 0)


def exp_cost(S, pm, pc, hc):
    kk = np.arange(pm.size)
    return hc * float((np.clip(S - kk, 0, None) * pm).sum()) + pc * float((np.clip(kk - S, 0, None) * pm).sum())


def old_rule(u, z=None):
    z = Z90 if z is None else z
    if u.size == 0:
        return None
    sd = u.std(ddof=1) if u.size > 1 else 0.0
    return max(int(math.ceil(u.mean() + z * sd - 1e-9)), 0)


def run(seed, scale, nb, company_z=None):
    rng = np.random.default_rng(seed)
    base = rng.choice(rate_pool, NPROD) * scale; donor = rng.choice(donors, NPROD)
    f_true = [CP.size_pmf(qty[d]) for d in donor]; price = per.price[donor].values
    phi = rng.choice(phis, NPROD) if nb else np.ones(NPROD)
    lam = base[:, None] * season[None, :]
    D_true = np.zeros((NPROD, NW)); U = np.zeros((NPROD, NW)); Lc = np.zeros((NPROD, NW)); lines = defaultdict(list)
    cens_weeks = 0; cens_units = 0.0
    for p in range(NPROD):
        for w in range(NW):
            m = lam[p, w]
            n = rng.negative_binomial(m / (phi[p] - 1), 1 / phi[p]) if phi[p] > 1.0001 else rng.poisson(m)
            q = rng.choice(np.arange(f_true[p].size), n, p=f_true[p]) if n else np.array([], int)
            D_true[p, w] = q.sum()
            Sc = old_rule(U[p, max(0, w - WIN):w], company_z) if w >= 4 else None     # the company's own stock, from its own sales
            if Sc is None or q.sum() <= Sc:
                sold = list(q)
            else:
                sold, left = [], Sc
                for x in q:
                    if left <= 0: break
                    sold.append(min(x, left)); left -= min(x, left)
                cens_weeks += 1; cens_units += q.sum() - sum(sold)
            sold = [int(x) for x in sold if x > 0]
            U[p, w] = sum(sold); Lc[p, w] = len(sold); lines[(p, w)] = sold
    prom = meas = true = 0.0; n_pw = 0; fam = defaultdict(int)
    for i in range(WIN, NW):
        for p in range(NPROD):
            lw = Lc[p, i - WIN:i]; u = U[p, i - WIN:i]
            if lw.sum() < 6 or (u > 0).sum() < 4:
                continue
            pr = price[p]; pc, hc = MARGIN * pr, HOLD * (1 - MARGIN) * pr / 52
            qh = [q for j in range(0, i) for q in lines.get((p, j), [])]
            try:
                dm, _ = DM.choose_demand_model(qh, lw, u, pc / (pc + hc), bulk="keep")
            except ModelError:
                continue
            r = DM.newsvendor(dm, pc, hc); pm = np.asarray(dm.pmf()); fam[dm.family] += 1
            S_new, S_old = r.S_star, old_rule(u)
            pt = CP.pmf_nb_fft(lam[p, i], phi[p], f_true[p]) if phi[p] > 1.0001 else CP.pmf_fft(lam[p, i], f_true[p])
            prom += exp_cost(S_old, pm, pc, hc) - exp_cost(S_new, pm, pc, hc)
            meas += cost(S_old, U[p, i], pc, hc) - cost(S_new, U[p, i], pc, hc)
            true += exp_cost(S_old, pt, pc, hc) - exp_cost(S_new, pt, pc, hc)
            n_pw += 1
    out = {"product_weeks": n_pw, "promised": prom, "measured_on_sales": meas, "true": true,
           "measured_over_promised": meas / prom, "true_over_promised": true / prom, "true_over_measured": true / meas if meas else None,
           "censored_product_weeks": cens_weeks, "censored_share_of_demand": cens_units / D_true.sum(), "families": dict(fam)}
    out["P1"] = out["measured_over_promised"] <= 0.70
    out["P2"] = out["true_over_promised"] >= 0.80
    out["P3"] = bool(meas > 0 and true / meas >= 1.3)
    return out


import os
if os.environ.get("C025B"):
    COMPANIES = {"B1": dict(seed=20261216, scale=1.0, nb=False), "B2": dict(seed=20261217, scale=1.0, nb=True),
                 "B3": dict(seed=20261218, scale=0.3, nb=False)}
    for c in COMPANIES.values():
        c["company_z"] = float(sp.norm.ppf(0.98))
res = {n: run(**c) for n, c in COMPANIES.items()}
res["H_supported_in_all"] = all(res[n]["P1"] and res[n]["P2"] and res[n]["P3"] for n in COMPANIES)
res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
(ROOT / "results" / ("c025b_censoring.json" if os.environ.get("C025B") else "c025_censoring.json")).write_text(json.dumps(res, indent=1, default=float))
for n in COMPANIES:
    r = res[n]
    print(f"{n}: measured/promised {r['measured_over_promised']:.2f} (P1 {r['P1']}) | true/promised {r['true_over_promised']:.2f} (P2 {r['P2']}) | "
          f"true/measured {r['true_over_measured']:.2f} (P3 {r['P3']}) | censored {r['censored_share_of_demand']:.1%} of demand, {r['censored_product_weeks']} pw | n {r['product_weeks']}")
print("H supported in all three:", res["H_supported_in_all"])
