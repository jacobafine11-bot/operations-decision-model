"""is3_decision.py: Stage B T4 (practice backtest, not gated) and Stage C step 1: the case company's
decision from YEAR 1 ONLY. Ranked changes in GBP per year, with every assumed input swept.
Writes results/is3_decision.json and docs/is3/CASE_DECISION.md."""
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
import opsmodel as M  # noqa: E402
import is3_pipeline as PL  # noqa: E402

MARGIN, HOLD = 0.40, 0.25
df = ORI.load_year1()
df["fate"] = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz").fate.values
k = df[df.fate == "kept"].copy(); k["product"] = k.StockCode.str.upper()
k["week"] = k.InvoiceDate.dt.to_period("W-SUN").dt.start_time
FIRST, LAST = pd.Timestamp("2009-12-07"), pd.Timestamp("2010-11-22")
k = k[(k.week >= FIRST) & (k.week <= LAST)]
ipw = k.groupby("week").Invoice.nunique().reindex(pd.date_range(FIRST, LAST, freq="7D"), fill_value=0)
weeks = [w for w in ipw.index if ipw[w] >= 0.25 * ipw.median()]
NW = len(weeks); wi = {w: i for i, w in enumerate(weeks)}
k["wi"] = k.week.map(wi); k = k[k.wi.notna()]; k["wi"] = k.wi.astype(int)
res = {}

# ------------------------------------------------------------------ T4: practice backtest (build to 30 Aug, test Sep to Nov 2010)
build = [w for w in weeks if w <= pd.Timestamp("2010-08-30")]
inv_w = ipw.reindex(weeks)
f0 = inv_w[build][-12:].mean(); r = inv_w[build][-4:].mean() / f0
month_actual = k.groupby(k.InvoiceDate.dt.strftime("%Y-%m")).Invoice.nunique()
t4 = []
for m, nweeks in (("2010-09", 30 / 7), ("2010-10", 31 / 7), ("2010-11", 30 / 7)):
    t4.append({"month": m, "actual_orders": int(month_actual[m]), "F0": float(f0 * nweeks), "F1": float(f0 * r * nweeks)})
for x in t4:
    x["F0_err"] = x["F0"] / x["actual_orders"] - 1; x["F1_err"] = x["F1"] / x["actual_orders"] - 1
res["t4_monthly_orders"] = t4

# ------------------------------------------------------------------ inventory decision (model-expected values, year 1)
prods = sorted(k["product"].unique()); pi = {p: i for i, p in enumerate(prods)}
U = np.zeros((len(prods), NW)); Lc = np.zeros((len(prods), NW)); PRs = np.zeros((len(prods), NW)); PRn = np.zeros((len(prods), NW)); lines = defaultdict(list)
for p, w, q, pr in zip(k["product"].map(pi).values, k.wi.values, k.Quantity.values, k.Price.values):
    U[p, w] += q; Lc[p, w] += 1; PRs[p, w] += pr; PRn[p, w] += 1; lines[(p, w)].append(int(q))
price = np.where(PRn > 0, PRs / np.maximum(PRn, 1), np.nan)
D = PL.add_f2(PL.features(U, Lc, lines, price, PL.WIN, NW), PL.WIN + 8)
D = D[D.F2.notna()]
D["week"] = [weeks[i] for i in D.i]
sweep_inv, practice = [], []
store = []
for row in D.itertuples():
    s_old, _ = PL.stock(row, "old", MARGIN, HOLD)
    s_new, pm = PL.stock(row, "v3", MARGIN, HOLD)
    store.append((row, s_old, s_new, pm))
nweeks_eval = D.i.nunique()
for hold in (0.15, 0.25, 0.40):
    for margin in (0.20, 0.40, 0.50):
        tot_old = tot_new = 0.0
        for row, s_old, s_new, pm in store:
            if (hold, margin) != (HOLD, MARGIN):
                s_new, pm = PL.stock(row, "v3", margin, hold)
            tot_old += PL.exp_cost(s_old, pm, row.price, margin, hold); tot_new += PL.exp_cost(s_new, pm, row.price, margin, hold)
        sweep_inv.append({"hold_rate": hold, "margin": margin, "model_value_per_year": (tot_old - tot_new) * 52 / nweeks_eval})
for m, g in pd.DataFrame([{"m": r_.week.strftime("%Y-%m"), "y": r_.y, "S": s_n, "pred": float(np.cumsum(pm)[min(s_n, pm.size - 1)])} for r_, _, s_n, pm in store]).groupby("m"):
    practice.append({"month": m, "coverage": float((g.y <= g.S).mean()), "predicted": float(g.pred.mean()), "pairs": len(g)})
beta_rows = []
for beta in (0.10, 0.25, 0.50, 1.00):
    tot_old = tot_new = 0.0
    for row, s_old, _, _ in store:
        _, pm_b = PL.stock(row, "v3", MARGIN, HOLD)   # predictive distribution (does not depend on costs)
        # shortage cost = beta x margin x price; holding unchanged (unit cost = 60% of price)
        cr = (beta * MARGIN) / (beta * MARGIN + HOLD * (1 - MARGIN) / 52)
        s_b = int(np.searchsorted(np.cumsum(pm_b), cr - 1e-12))
        def c_(S):
            kk = np.arange(pm_b.size)
            return HOLD * (1 - MARGIN) * row.price / 52 * float((np.clip(S - kk, 0, None) * pm_b).sum()) + beta * MARGIN * row.price * float((np.clip(kk - S, 0, None) * pm_b).sum())
        tot_old += c_(s_old); tot_new += c_(s_b)
    beta_rows.append({"lost_share_of_margin": beta, "critical_ratio": float(cr), "model_value_per_year": (tot_old - tot_new) * 52 / nweeks_eval})
res["inventory"] = {"lost_sales_sweep": beta_rows, "product_weeks": int(len(D)), "weeks": int(nweeks_eval), "sweep": sweep_inv,
                    "base_value_per_year": next(x["model_value_per_year"] for x in sweep_inv if x["hold_rate"] == HOLD and x["margin"] == MARGIN),
                    "t4_practice_by_month": practice}

# ------------------------------------------------------------------ flow decisions (PSA, assumptions swept)
inv = pd.read_csv(ORI.OUT / "derived" / "invoices.csv.gz", parse_dates=["t"])
days = pd.date_range("2009-12-01", "2010-11-30", freq="D")
inv["m"], inv["d"], inv["h"] = inv.t.dt.strftime("%Y-%m"), inv.t.dt.dayofweek, inv.t.dt.hour
cnt = inv.groupby(["m", "d", "h"]).size()
ndays = pd.Series(1, index=days).groupby([days.strftime("%Y-%m"), days.dayofweek]).sum()
slots = [(m, d, h, c / ndays[(m, d)], ndays[(m, d)]) for (m, d, h), c in cnt.items()]
peak = max(s[3] for s in slots)
WAGE, TEMP = 16_000.0, 16_000.0 * 3 / 12 * 1.2   # GBP per picker-year (2010 UK warehouse, assumed); Sep-Nov agency temp


def wait_hours(svc_min, c, speed=1.0, extra_sepnov=0):
    mu = 60.0 / svc_min * speed; tot = 0.0
    for m, d, h, lam, n in slots:
        cc = c + (extra_sepnov if m in ("2010-09", "2010-10", "2010-11") else 0)
        if lam / (mu * cc) >= 0.999:
            return float("inf")
        tot += lam * M.mmc(lam, mu, cc, service_cv=0.8).Wq * n   # order-hours of waiting in that slot over the year
    return tot


flow = []
NAMES = ("add_picker", "temp_picker_sep_nov", "reslot_fast_movers", "pick_to_light")
for svc in (5, 10, 15, 20, 30):
    c0 = next(c for c in range(1, 60) if peak * svc / 60 / c <= 0.85)       # assumed current crew: sized to 85% at the busiest hour
    base = wait_hours(svc, c0)
    for cw in (1.0, 5.0, 20.0):
        out = {}
        for name, speed, cost in (("reslot_fast_movers", 1 / (1 - 0.15 * 0.78), 3000 / 5), ("pick_to_light", 1 / 0.70, 60000 / 5 + 3000)):
            c1 = next(c for c in range(1, 60) if peak * svc / 60 / speed / c <= 0.85)   # re-staff to the same 85% rule after the speed-up
            out[name] = (base - wait_hours(svc, c1, speed=speed)) * cw + (c0 - c1) * WAGE - cost
            out[name + "_crew_after"] = c1
        out["add_picker"] = (base - wait_hours(svc, c0 + 1)) * cw - WAGE
        out["temp_picker_sep_nov"] = (base - wait_hours(svc, c0, extra_sepnov=1)) * cw - TEMP
        flow.append({"service_min": svc, "crew": c0, "waiting_cost_per_order_hour": cw, "wait_order_hours_per_year": base, **out})
res["flow"] = {"peak_orders_per_hour": peak, "sweep": flow}
inv_val = res["inventory"]["base_value_per_year"]
ranked = sorted([("Inventory: compound pipeline (F2 + D11 + D13-D15) instead of the normal rule", inv_val)] +
                [(n, next(x[n] for x in flow if x["service_min"] == 10 and x["waiting_cost_per_order_hour"] == 5.0)) for n in NAMES], key=lambda t: -t[1])
res["ranked_base_case"] = [{"change": n, "value_per_year": v} for n, v in ranked]
res["flow_any_positive"] = [{k_: x[k_] for k_ in ("service_min", "waiting_cost_per_order_hour", "crew")} | {n: round(x[n]) for n in NAMES if x[n] > 0} for x in flow]
res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
(ROOT / "results" / "is3_decision.json").write_text(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
print(json.dumps({k_: res[k_] for k_ in ("t4_monthly_orders", "ranked_base_case")}, indent=1, default=str))
print("inventory sweep:", [(x["hold_rate"], x["margin"], round(x["model_value_per_year"])) for x in sweep_inv])
print("practice by month:", [(x["month"], round(x["coverage"], 3), round(x["predicted"], 3)) for x in practice])
print("flow positives:", [x for x in res["flow_any_positive"] if len(x) > 3])
print("lost-sales sweep:", [(x["lost_share_of_margin"], round(x["critical_ratio"],4), round(x["model_value_per_year"])) for x in beta_rows])
print("ranked:", [(x["change"][:40], round(x["value_per_year"])) for x in res["ranked_base_case"]])
print("wait hours:", [(x["service_min"], x["crew"], round(x["wait_order_hours_per_year"], 1)) for x in flow if x["waiting_cost_per_order_hour"] == 1.0])
