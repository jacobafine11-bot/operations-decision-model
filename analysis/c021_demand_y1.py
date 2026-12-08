"""C-021 Part B, R1 to R4: Equation 8 (bell curve) vs the pre-registered selection rule, and the bulk-order
treatments, on Year 1 only. Same week frame and eligibility as analysis/is3_decision.py; window-only inputs
(no forecast scaling), so this tests Equation 8 itself. Run once. Writes results/c021_demand_y1.json."""
from __future__ import annotations

import json, math, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sp

ROOT = Path(__file__).resolve().parents[1]
for s in ("adapters", "model", "analysis"):
    sys.path.insert(0, str(ROOT / s))
import online_retail_ii as ORI  # noqa: E402
import is3_clean as CL  # noqa: E402
import compound as CP  # noqa: E402
import demand as DM  # noqa: E402
from guardrails import ModelError  # noqa: E402

MARGIN, HOLD, WIN = 0.40, 0.25, 12
df = ORI.load_year1()
df["fate"] = CL.clean(df)
k = df[df.fate == "kept"].copy(); k["product"] = k.StockCode.str.upper()
k["week"] = k.InvoiceDate.dt.to_period("W-SUN").dt.start_time
FIRST, LAST = pd.Timestamp("2009-12-07"), pd.Timestamp("2010-11-22")
k = k[(k.week >= FIRST) & (k.week <= LAST)]
ipw = k.groupby("week").Invoice.nunique().reindex(pd.date_range(FIRST, LAST, freq="7D"), fill_value=0)
weeks = [w for w in ipw.index if ipw[w] >= 0.25 * ipw.median()]
NW = len(weeks); wi = {w: i for i, w in enumerate(weeks)}
k["wi"] = k.week.map(wi); k = k[k.wi.notna()]; k["wi"] = k.wi.astype(int)
prods = sorted(k["product"].unique()); pid = {p: i for i, p in enumerate(prods)}
U = np.zeros((len(prods), NW)); Lc = np.zeros_like(U); PS = np.zeros_like(U); lines = defaultdict(list)
for p, w, q, pr in zip(k["product"].map(pid).values, k.wi.values, k.Quantity.values, k.Price.values):
    U[p, w] += q; Lc[p, w] += 1; PS[p, w] += pr; lines[(p, w)].append(int(q))
price = np.where(Lc > 0, PS / np.maximum(Lc, 1), np.nan)


def h_cost(pr): return HOLD * (1 - MARGIN) * pr / 52
def p_cost(pr): return MARGIN * pr
def realized(S, y, pr): return h_cost(pr) * max(S - y, 0) + p_cost(pr) * max(y - S, 0)


rows, families = [], defaultdict(int)
for i in range(WIN, NW):
    peak = weeks[i].month in (9, 10, 11)
    for p in range(len(prods)):
        lw = Lc[p, i - WIN:i]; u = U[p, i - WIN:i]
        if lw.sum() < 6 or (u > 0).sum() < 4:
            continue
        pr = float(np.nanmean(price[p, i - WIN:i])); pc, hc = p_cost(pr), h_cost(pr)
        cr = pc / (pc + hc)
        y = U[p, i]
        qh = [q for j in range(0, i) for q in lines.get((p, j), [])]
        # Equation 8 as written, same critical ratio
        mu, sd = u.mean(), u.std(ddof=1)
        if sd > 0:
            Sn = int(math.ceil(mu + sd * sp.norm.ppf(cr) - 1e-9)); cov_n = float(sp.norm.cdf((Sn - mu) / sd))
        else:
            Sn, cov_n = int(math.ceil(mu)), 1.0
        # selection rule, bulk kept (K)
        try:
            dm, why = DM.choose_demand_model(qh, lw, u, cr, bulk="keep")
        except ModelError:
            continue
        rK = DM.newsvendor(dm, pc, hc); families[dm.family] += 1
        # bulk split (S)
        T, share = DM.split_bulk(qh)
        if dm.family == "compound_nb" and T is not None:
            dmS, _ = DM.choose_demand_model(qh, lw, u, cr, bulk="split")
            rS = DM.newsvendor(dmS, pc, hc)
            bulk_units = sum(q for q in lines.get((p, i), []) if q > T)
            ub = np.array([sum(q for q in lines.get((p, j), []) if q <= T) for j in range(i - WIN, i)])
            sd_share = 1 - ub.std(ddof=1) / sd if sd > 0 else 0.0
        else:
            rS, bulk_units, sd_share = rK, 0, None
        rows.append(dict(i=i, peak=peak, price=pr, y=y, fam=dm.family,
                         Sn=Sn, cov_n=cov_n, SK=rK.S_star, cov_K=rK.prob_no_stockout,
                         SS=rS.S_star, bulk=bulk_units, has_T=T is not None and dm.family == "compound_nb", sd_share=sd_share))

D = pd.DataFrame(rows); nw = D.i.nunique()
D["c_n"] = [realized(a, y, pr) for a, y, pr in zip(D.Sn, D.y, D.price)]
D["c_K"] = [realized(a, y, pr) for a, y, pr in zip(D.SK, D.y, D.price)]
D["c_S_notice"] = [realized(a, y - b, pr) for a, y, b, pr in zip(D.SS, D.y, D.bulk, D.price)]
D["c_S_none"] = [realized(a, y, pr) for a, y, pr in zip(D.SS, D.y, D.price)]


def summary(G):
    yr = 52 / nw
    return {"product_weeks": int(len(G)),
            "cost_per_year": {"eq8_normal": float(G.c_n.sum() * yr), "selection_rule": float(G.c_K.sum() * yr)},
            "coverage": {"eq8_normal_realized": float((G.y <= G.Sn).mean()), "eq8_normal_predicted": float(G.cov_n.mean()),
                         "rule_realized": float((G.y <= G.SK).mean()), "rule_predicted": float(G.cov_K.mean())},
            "stock_value_per_week": {"eq8_normal": float((G.Sn * G.price * (1 - MARGIN)).sum() / nw),
                                     "selection_rule": float((G.SK * G.price * (1 - MARGIN)).sum() / nw)}}


res = {"all": summary(D), "sep_nov": summary(D[D.peak]), "off_peak": summary(D[~D.peak]), "families": dict(families),
       "weeks_scored": int(nw), "first_week": str(weeks[WIN].date())}
a = res["all"]
res["R1"] = {"rule_vs_eq8": a["cost_per_year"]["selection_rule"] / a["cost_per_year"]["eq8_normal"] - 1}
res["R1"]["pass"] = res["R1"]["rule_vs_eq8"] <= -0.10
res["R2"] = {"gap_points": 100 * (a["coverage"]["rule_realized"] - a["coverage"]["rule_predicted"])}
res["R2"]["pass"] = abs(res["R2"]["gap_points"]) <= 2.5
s = res["sep_nov"]["coverage"]
res["R3_sep_nov_gap_points"] = 100 * (s["rule_realized"] - s["rule_predicted"])
B = D[D.has_T]; yr = 52 / nw
res["R4_bulk"] = {"product_weeks_with_threshold": int(len(B)),
                  "cost_per_year_on_those": {"keep": float(B.c_K.sum() * yr), "split_with_notice": float(B.c_S_notice.sum() * yr),
                                             "split_without_notice": float(B.c_S_none.sum() * yr)},
                  "units_in_bulk_lines_share": float(B.bulk.sum() / B.y.sum()) if B.y.sum() else 0.0,
                  "median_sd_share_from_bulk_lines": float(np.nanmedian(B.sd_share.astype(float)))}
kk = res["R4_bulk"]["cost_per_year_on_those"]
res["R4_bulk"]["split_notice_vs_keep"] = kk["split_with_notice"] / kk["keep"] - 1
res["R4_bulk"]["recommend_split"] = bool(res["R4_bulk"]["split_notice_vs_keep"] <= -0.05) and False  # notice unconfirmed -> keep
res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
(ROOT / "results" / "c021_demand_y1.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
