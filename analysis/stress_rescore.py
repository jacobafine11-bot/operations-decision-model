"""
stress_rescore.py: DESCRIPTIVE re-score of the C-018 sealed stress companies
with the current model (C-017 + C-019). Not a test: those results were already
known when C-019 was written. Truth (plan values, true times) is reused from
results/stress_sealed.json; only the model side is recomputed, from the same
seeded histories.
"""
import json
import sys
import tempfile
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("model", "simulation", "schema", "pipeline", "analysis"):
    sys.path.insert(0, str(ROOT / sub))
import numpy as np  # noqa: E402

import batch as BA  # noqa: E402
import opsmodel as M  # noqa: E402
from benchmark import make_company  # noqa: E402
from estimate import estimate_stations  # noqa: E402
from stress_benchmark import N_HISTORY, near, stations_of  # noqa: E402
from stress import stress_orders  # noqa: E402

OLD = json.loads((ROOT / "results/stress_sealed.json").read_text())


def one(r):
    co = make_company(r["band"], r["idx"], "hard")
    p = r["profile"]
    sts = stations_of(co, p["dist"])
    kw = {k: p[k] for k in ("process", "batch_kind", "batch_mean", "rush_amp", "p_absent")}
    orders = stress_orders(co.lam, sts, N_HISTORY, co.seed + 1, **kw)
    with tempfile.TemporaryDirectory() as td:
        pq = Path(td) / "o.parquet"; orders.to_parquet(pq, index=False)
        est = {e.station: e for e in estimate_stations(str(pq))}
    first = orders[orders.station == sts[0].name]["arrived_at"]
    I = BA.batch_index(BA.batches_from_timestamps((first - first.min()).dt.total_seconds().to_numpy() / 3600.0))
    k = len(sts)
    op = M.Operation(stations=tuple(M.Station(s.name, est[s.name].service_rate, s.workers, est[s.name].service_cv) for s in sts),
                     external_arrivals=tuple(est[sts[0].name].arrival_rate if j == 0 else 0.0 for j in range(k)),
                     routing=tuple(tuple(1.0 if q == j + 1 else 0.0 for q in range(k)) for j in range(k)),
                     waiting_cost=co.waiting_cost, hours_per_year=co.hours, arrival_batch_index=I)
    ev = M.evaluate(op)

    def to_change(c):
        def ap(o, c=c):
            st = list(o.stations); s = st[c.station]
            st[c.station] = replace(s, service_rate=s.service_rate * c.amount) if c.kind == "speed" else replace(s, servers=s.servers + int(c.amount))
            return o.with_changes(stations=tuple(st))
        return M.Change(c.name, ap, c.install, c.annual, c.years)
    best, _ = M.best_plan(op, [to_change(c) for c in co.cands], budget=co.budget)
    pick = " + ".join(sorted(best.names)) or "Do nothing"
    return dict(band=r["band"], idx=r["idx"], I=I, pred_total_h=float(sum(x.W for x in ev.station_results)), pick=pick,
                pick_true_value=r["plans_true"][pick], best_true_value=r["best_true_value"], true_total_h=r["true_total_h"],
                old_M1_total_h=r["M1"]["pred_total_h"], M0_total_h=r["M0"]["pred_total_h"], profile=p,
                M0_near=near(r["M0"]["pick_true_value"], r["best_true_value"]), old_M1_near=near(r["M1"]["pick_true_value"], r["best_true_value"]))


if __name__ == "__main__":
    with Pool(2) as pool:
        rows = pool.map(one, OLD["rows"])
    e = lambda r, k: abs(r[k] / r["true_total_h"] - 1)  # noqa: E731
    W = [r for r in rows if r["profile"]["process"] == "batch"]
    s = {"note": "DESCRIPTIVE ONLY: these companies' results were known before C-019 was written.",
         "near_best_new": sum(near(r["pick_true_value"], r["best_true_value"]) for r in rows),
         "near_best_old_M1": sum(r["old_M1_near"] for r in rows), "near_best_M0": sum(r["M0_near"] for r in rows),
         "worst_total_err_new": max(r["pred_total_h"] / r["true_total_h"] - 1 for r in rows),
         "worst_total_err_old_M1": max(r["old_M1_total_h"] / r["true_total_h"] - 1 for r in rows),
         "waves_median_err": {"M0": float(np.median([e(r, "M0_total_h") for r in W])), "old_M1": float(np.median([e(r, "old_M1_total_h") for r in W])), "new": float(np.median([e(r, "pred_total_h") for r in W]))},
         "waves_new_beats_M0": float(np.mean([e(r, "pred_total_h") < e(r, "M0_total_h") for r in W]))}
    (ROOT / "results/stress_sealed_rescored.json").write_text(json.dumps({"summary": s, "rows": rows}, indent=1))
    print(s)
