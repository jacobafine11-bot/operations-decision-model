"""is3_t3a_psa.py: Stage B test T3a (PREREGISTRATION_STAGE_B.md), run once.
Pointwise stationary approximation (PSA) with the model's E2 vs an independent simulation, using the
case company's year-1 arrival pattern by month, weekday and hour."""
from __future__ import annotations

import json, math, sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for sub in ("adapters", "model", "simulation"):
    sys.path.insert(0, str(ROOT / sub))
import opsmodel as M  # noqa: E402
import nonstationary as NS  # noqa: E402
import online_retail_ii as ORI  # noqa: E402

inv = pd.read_csv(ORI.OUT / "derived" / "invoices.csv.gz", parse_dates=["t"])
days = pd.date_range("2009-12-01", "2010-11-30", freq="D")
inv["m"], inv["d"], inv["h"] = inv.t.dt.strftime("%Y-%m"), inv.t.dt.dayofweek, inv.t.dt.hour
cnt = inv.groupby(["m", "d", "h"]).size()
ndays = pd.Series(1, index=days).groupby([days.strftime("%Y-%m"), days.dayofweek]).sum()
rate = {(m, d, h): c / ndays[(m, d)] for (m, d, h), c in cnt.items()}
# hourly slots for the whole year
starts, rates, months = [], [], []
for di, day in enumerate(days):
    m, d = day.strftime("%Y-%m"), day.dayofweek
    for h in range(24):
        r = rate.get((m, d, h), 0.0)
        if r > 0:
            starts.append(di * 24 + h); rates.append(r); months.append(m)
starts, rates, months = np.array(starts, float), np.array(rates), np.array(months)
peak = rates.max()


def run(mean_svc_h, cv, c, label):
    mu = 1.0 / mean_svc_h
    # PSA: steady-state E2 at each slot's rate, weighted by expected orders in the slot
    wq = np.array([M.mmc(r, mu, c, service_cv=cv).Wq for r in rates])
    psa_year = float((wq * rates).sum() / rates.sum())
    psa_month = {m: float((wq[months == m] * rates[months == m]).sum() / rates[months == m].sum()) for m in sorted(set(months))}
    lam_bar = rates.sum() / len(rates)  # one steady rate over all open hours
    steady = M.mmc(lam_bar, mu, c, service_cv=cv).Wq
    sims_y, sims_m = [], {m: [] for m in psa_month}
    slot_month = dict(zip(starts, months))
    for seed in range(1, 21):
        a, w = NS.simulate(starts, rates, c, mean_svc_h, cv, seed)
        sims_y.append(w.mean())
        am = np.array([slot_month[s] for s in np.floor(a)])
        for m in sims_m:
            sims_m[m].append(w[am == m].mean())
    sy = np.array(sims_y)
    sim_year, half = float(sy.mean()), float(2.093 * sy.std(ddof=1) / math.sqrt(20))
    month_rows = []
    for m in psa_month:
        s = float(np.mean(sims_m[m]))
        month_rows.append({"month": m, "psa_min": psa_month[m] * 60, "sim_min": s * 60, "err": psa_month[m] / s - 1})
    return {"label": label, "servers": c, "mean_service_min": mean_svc_h * 60, "service_cv": cv, "peak_rate": float(peak),
            "peak_utilization": float(peak * mean_svc_h / c), "avg_utilization": float(lam_bar * mean_svc_h / c),
            "sim_year_min": sim_year * 60, "sim_year_ci_half_min": half * 60, "psa_year_min": psa_year * 60, "psa_err": psa_year / sim_year - 1,
            "steady_year_min": steady * 60, "steady_err": steady / sim_year - 1, "months": month_rows,
            "months_within_15pct": int(sum(abs(r["err"]) <= 0.15 for r in month_rows))}


svc, cv = 10 / 60, 0.8
c = next(c for c in range(1, 50) if peak * svc / c <= 0.85)
main = run(svc, cv, c, "gated: busiest hour at or below 0.85")
side = run(0.95 * c / peak, cv, c, "reported: busiest hour at 0.95")
card = [{"id": "Q1", "what": "Year mean wait, PSA vs simulation", "value": main["psa_err"], "pass": abs(main["psa_err"]) <= 0.10},
        {"id": "Q2", "what": "Months within ±15%", "value": main["months_within_15pct"], "pass": main["months_within_15pct"] >= 10},
        {"id": "Q3", "what": "PSA error smaller than one-steady-rate error", "value": [main["psa_err"], main["steady_err"]], "pass": abs(main["psa_err"]) < abs(main["steady_err"])}]
res = {"main": main, "side_095": side, "card": card, "passed": sum(x["pass"] for x in card), "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
(ROOT / "results" / "is3_t3a_psa.json").write_text(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
for r in (main, side):
    print(r["label"], f"c={r['servers']} peak rho {r['peak_utilization']:.2f} avg {r['avg_utilization']:.2f}")
    print(f"  year: sim {r['sim_year_min']:.3f} ± {r['sim_year_ci_half_min']:.3f} min, PSA {r['psa_year_min']:.3f} ({r['psa_err']:+.1%}), steady {r['steady_year_min']:.3f} ({r['steady_err']:+.1%}); months within 15%: {r['months_within_15pct']}/12")
    print("  ", " ".join(f"{x['month'][2:]}:{x['err']:+.0%}" for x in r["months"]))
print("card", [(x["id"], x["pass"]) for x in card])
