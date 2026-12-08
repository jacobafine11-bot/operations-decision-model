"""is3_saving_report.py: the inventory saving as a range across lost-sales shares, with its drivers.
Reporting only (docs/is3/SAVING_REPORT_SPEC.md). Changes no model. Year 2 here is a descriptive re-score.

  python analysis/is3_saving_report.py <path to online_retail_II.xlsx>
"""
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
import online_retail_ii as ORI  # noqa: E402
import is3_clean  # noqa: E402
import is3_pipeline as PL  # noqa: E402

MARGIN, HOLD = 0.40, 0.25
SHARES = (0.10, 0.25, 0.50, 1.00)


def kept_rows(df):
    k = df[df.fate == "kept"].copy()
    k["product"] = k.StockCode.str.upper()
    k["week"] = k.InvoiceDate.dt.to_period("W-SUN").dt.start_time
    return k


def arrays(k, first, last):
    k = k[(k.week >= first) & (k.week <= last)]
    ipw = k.groupby("week").Invoice.nunique().reindex(pd.date_range(first, last, freq="7D"), fill_value=0)
    weeks = [w for w in ipw.index if ipw[w] >= 0.25 * ipw.median()]
    wi = {w: i for i, w in enumerate(weeks)}
    k = k[k.week.isin(wi)].copy()
    k["wi"] = k.week.map(wi).astype(int)
    prods = sorted(k["product"].unique())
    pi = {p: i for i, p in enumerate(prods)}
    U = np.zeros((len(prods), len(weeks))); Lc = U.copy(); PRs = U.copy(); PRn = U.copy(); lines = defaultdict(list)
    for p, w, q, pr in zip(k["product"].map(pi).values, k.wi.values, k.Quantity.values, k.Price.values):
        U[p, w] += q; Lc[p, w] += 1; PRs[p, w] += pr; PRn[p, w] += 1; lines[(p, w)].append(int(q))
    price = np.where(PRn > 0, PRs / np.maximum(PRn, 1), np.nan)
    return U, Lc, lines, price, weeks, prods, k


def score(D, weeks):
    """One row per product-week and share: expected and realized units short / left over, old and new."""
    out = defaultdict(list)
    for row in D.itertuples():
        s_old, _ = PL.stock(row, "old", MARGIN, HOLD)
        _, pm = PL.stock(row, "v3", MARGIN, HOLD)
        k = np.arange(pm.size); cdf = np.cumsum(pm)
        h = HOLD * (1 - MARGIN) * row.price / 52

        def expected(S):
            return float((np.clip(k - S, 0, None) * pm).sum()), float((np.clip(S - k, 0, None) * pm).sum())

        eso, eoo = expected(s_old)
        for b in SHARES:
            p = b * MARGIN * row.price
            cr = (b * MARGIN) / (b * MARGIN + HOLD * (1 - MARGIN) / 52)
            s_new = int(np.searchsorted(cdf, cr - 1e-12))
            esn, eon = expected(s_new)
            rso, rsn = max(row.y - s_old, 0), max(row.y - s_new, 0)
            roo, ron = max(s_old - row.y, 0), max(s_new - row.y, 0)
            out[b].append((row.i, row.p, row.y, row.price, s_old, s_new, cr, float(cdf[min(s_new, pm.size - 1)]),
                           eso, esn, eoo, eon, rso, rsn, roo, ron,
                           p * eso, p * esn, h * eoo, h * eon, p * rso, p * rsn, h * roo, h * ron))
    cols = ["i", "p", "y", "price", "S_old", "S_new", "target", "pred_cov",
            "e_short_old", "e_short_new", "e_over_old", "e_over_new", "r_short_old", "r_short_new", "r_over_old", "r_over_new",
            "e_cs_old", "e_cs_new", "e_ch_old", "e_ch_new", "r_cs_old", "r_cs_new", "r_ch_old", "r_ch_new"]
    return {b: pd.DataFrame(v, columns=cols) for b, v in out.items()}


def summarise(R, weeks):
    nw = R.i.nunique(); a = 52 / nw
    T = R.sum(numeric_only=True)
    res = {"weeks": int(nw), "product_weeks": int(len(R)), "target": float(R.target.iloc[0]),
           "units_demanded_per_year": float(T.y * a), "sales_value_scored_per_year": float((R.y * R.price).sum() * a),
           "coverage_old": float((R.y <= R.S_old).mean()), "coverage_new": float((R.y <= R.S_new).mean()),
           "predicted_coverage_new": float(R.pred_cov.mean())}
    for tag in ("e", "r"):
        short_avoided = (T[f"{tag}_cs_old"] - T[f"{tag}_cs_new"]) * a
        extra_hold = (T[f"{tag}_ch_new"] - T[f"{tag}_ch_old"]) * a
        res["expected" if tag == "e" else "realized"] = {
            "saving": float(short_avoided - extra_hold), "shortage_cost_avoided": float(short_avoided),
            "extra_holding_cost": float(extra_hold),
            "short_cost_old": float(T[f"{tag}_cs_old"] * a), "short_cost_new": float(T[f"{tag}_cs_new"] * a),
            "hold_cost_old": float(T[f"{tag}_ch_old"] * a), "hold_cost_new": float(T[f"{tag}_ch_new"] * a),
            "units_short_old": float(T[f"{tag}_short_old"] * a), "units_short_new": float(T[f"{tag}_short_new"] * a),
            "avg_units_left_old": float(T[f"{tag}_over_old"] / nw), "avg_units_left_new": float(T[f"{tag}_over_new"] / nw)}
    res["realized_over_expected"] = res["realized"]["saving"] / res["expected"]["saving"]
    # concentration of the realized saving across products
    sv = (R.r_cs_old - R.r_cs_new - (R.r_ch_new - R.r_ch_old)).groupby(R.p).sum().sort_values(ascending=False)
    n1 = max(1, int(round(0.01 * len(sv))))
    res["products"] = int(len(sv))
    res["top1pct_share_of_realized_saving"] = float(sv.iloc[:n1].sum() / sv.sum())
    res["top10_products_share"] = float(sv.iloc[:10].sum() / sv.sum())
    res["products_that_lose_money"] = int((sv < 0).sum())
    return res


def main(xlsx):
    y1 = ORI.load_year1()
    y1["fate"] = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz").fate.values
    # year 1, exactly as is3_decision.py
    U, Lc, lines, price, weeks, _, _ = arrays(kept_rows(y1), pd.Timestamp("2009-12-07"), pd.Timestamp("2010-11-22"))
    D1 = PL.add_f2(PL.features(U, Lc, lines, price, PL.WIN, len(weeks)), PL.WIN + 8)
    D1 = D1[D1.F2.notna()]
    S1 = score(D1, weeks)
    # year 2, exactly as is3_backtest.py
    y2 = ORI.load_year2(xlsx); y2["fate"] = is3_clean.clean(y2).values
    k = kept_rows(pd.concat([y1, y2], ignore_index=True))
    U, Lc, lines, price, weeks2, _, _ = arrays(k, pd.Timestamp("2009-12-07"), pd.Timestamp("2011-11-28"))
    start = next(i for i, w in enumerate(weeks2) if w >= pd.Timestamp("2010-12-06"))
    hist_rows = PL.features(U, Lc, lines, price, PL.WIN, start)
    D2 = PL.add_f2(PL.features(U, Lc, lines, price, start, len(weeks2)), start, train_rows=hist_rows)
    D2 = D2[D2.F2.notna()].reset_index(drop=True)
    S2 = score(D2, weeks2)
    res = {"note": "Descriptive report. Year 2 was already scored once (C-020); this is not a test.",
           "year1": {str(b): summarise(S1[b], weeks) for b in SHARES},
           "year2": {str(b): summarise(S2[b], weeks2) for b in SHARES}}
    R = S2[1.0].copy()
    R["month"] = [weeks2[i].strftime("%Y-%m") for i in R.i]
    res["year2_by_month_full_share"] = {
        m: {"expected": float((g.e_cs_old - g.e_cs_new - g.e_ch_new + g.e_ch_old).sum()),
            "realized": float((g.r_cs_old - g.r_cs_new - g.r_ch_new + g.r_ch_old).sum())}
        for m, g in R.groupby("month")}
    res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # checks that must reproduce (spec)
    chk = []
    for b, want in zip(SHARES, (47663, 151754, 364348, 816632)):
        chk.append((f"year-1 expected b={b}", res["year1"][str(b)]["expected"]["saving"], want))
    chk.append(("year-2 realized b=1", res["year2"]["1.0"]["realized"]["saving"], 401589))
    res["reproduction"] = [{"check": n, "got": g, "recorded": w, "ok": abs(g - w) <= max(2, 0.002 * w)} for n, g, w in chk]
    (ROOT / "results" / "is3_saving_report.json").write_text(json.dumps(res, indent=1))
    for c in res["reproduction"]:
        print("OK " if c["ok"] else "BAD", c["check"], round(c["got"]), c["recorded"])
    for y in ("year1", "year2"):
        print(y)
        for b in SHARES:
            r = res[y][str(b)]
            print(f"  b={b:<5} target={r['target']:.4f} exp={r['expected']['saving']:>10,.0f} real={r['realized']['saving']:>10,.0f} ratio={r['realized_over_expected']:.2f}")


if __name__ == "__main__":
    main(sys.argv[1])
