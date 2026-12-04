"""
stress_benchmark.py: the benchmark on companies that BREAK the model's
assumptions, as pre-registered in docs/PREREGISTRATION_STRESS.md.

The IS2 benchmark's honest limit (C-010): its made-up companies followed the
model's own assumptions (one-at-a-time random arrivals, gamma work times, a
full crew every day). Here each company's TRUE behavior violates them:

  * arrivals: picking waves (batch releases), rush hours (rate alternating
    each hour), or plain random arrivals;
  * work times: lognormal (heavier right tail) or gamma;
  * absences: each worker misses a day with some probability.

The model only ever sees a 30,000-order history from the true company, run
through the real pipeline (validation gate, DuckDB estimates). Two versions
are graded on the same companies:

  M0  the frozen IS2 model (waves ignored);
  M1  the refined model: M0 + C-017, with the batch index I measured from the
      history's arrival timestamps at the first station.

Truth: brute-force re-simulation of the true company under every affordable
plan (simulation/stress.py, no shared code with model/), common random numbers.

  python analysis/stress_benchmark.py dev      # harness check only (6 companies)
  python analysis/stress_benchmark.py sealed   # 40 companies, once
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("model", "simulation", "schema", "pipeline", "analysis"):
    sys.path.insert(0, str(ROOT / sub))

import numpy as np  # noqa: E402
from scipy import stats as sps  # noqa: E402

import batch as BA  # noqa: E402
import opsmodel as M  # noqa: E402
from benchmark import HEURISTIC, affordable_plans, key, make_company, score  # noqa: E402
from estimate import estimate_stations  # noqa: E402
from guardrails import ModelError  # noqa: E402
from schema import validate_orders  # noqa: E402
from stress import StressStation, stress_line, stress_orders  # noqa: E402

RESULTS = ROOT / "results"
SETS = {"dev": [("S", i) for i in (60, 61, 62)] + [("L", i) for i in (60, 61, 62)],
        "sealed": [("S", i) for i in range(40, 60)] + [("L", i) for i in range(40, 60)],
        # C-019 replication (docs/PREREGISTRATION_C019.md): 40 new companies, same rules
        "replication": [("S", i) for i in range(100, 120)] + [("L", i) for i in range(100, 120)]}
N_HISTORY, TRUTH_RUNS, REPS = 30_000, 4, 4


def profile(seed: int, rho_b: float) -> dict:
    """The company's assumption violations, drawn from its own seed."""
    rng = np.random.default_rng(seed + 31_337)
    proc = str(rng.choice(["poisson", "batch", "rush"], p=[0.25, 0.45, 0.30]))
    p = dict(process=proc,
             batch_kind=str(rng.choice(["geometric", "mixed"])),
             batch_mean=float(rng.uniform(2.0, 8.0)) if proc == "batch" else 1.0,
             rush_amp=float(rng.uniform(0.2, 0.5)) if proc == "rush" else 0.0,
             dist=str(rng.choice(["lognormal", "gamma"])),
             p_absent=float(rng.uniform(0.03, 0.08)) if rng.random() < 0.4 else 0.0)
    # keep the true bottleneck stable on average when workers are absent
    if p["p_absent"] > 0 and rho_b / (1 - p["p_absent"]) >= 0.97:
        p["p_absent"] = max(0.0, 1 - rho_b / 0.97)
    return p


def stations_of(co, dist):
    return [StressStation(s.name, s.service_rate, s.workers, s.cv, dist) for s in co.stations]


def apply_plan(sts, plan):
    out = list(sts)
    for c in plan:
        s = out[c.station]
        out[c.station] = (replace(s, service_rate=s.service_rate * c.amount) if c.kind == "speed"
                          else replace(s, workers=s.workers + int(c.amount)))
    return out


def sizes(lam):
    """Orders per run, long enough to see many days (absences, rush hours)."""
    n_truth = int(np.clip(lam * 8 * 120, 200_000, 600_000))
    n_plan = int(np.clip(lam * 8 * 30, 20_000, 150_000))
    return n_truth, n_plan


def assess(args) -> dict:
    band, idx = args
    t0 = time.time()
    co = make_company(band, idx, "hard")
    rho_b = max(co.lam / (s.workers * s.service_rate) for s in co.stations)
    prof = profile(co.seed, rho_b)
    sim_kw = {k: prof[k] for k in ("process", "batch_kind", "batch_mean", "rush_amp", "p_absent")}
    sts = stations_of(co, prof["dist"])
    n_truth, n_plan = sizes(co.lam)
    out = {"band": band, "idx": idx, "workers": co.workers, "stations": len(sts), "lam": co.lam,
           "profile": prof, "rho_bottleneck": rho_b}
    # 1. history through the real pipeline
    orders = stress_orders(co.lam, sts, N_HISTORY, co.seed + 1, **sim_kw)
    gate = validate_orders(orders)
    with tempfile.TemporaryDirectory() as td:
        pq = Path(td) / "o.parquet"
        orders.to_parquet(pq, index=False)
        est = {e.station: e for e in estimate_stations(str(pq))}
    first = orders[orders.station == sts[0].name]["arrived_at"]
    t_hours = (first - first.min()).dt.total_seconds().to_numpy() / 3600.0
    I_hat = BA.batch_index(BA.batches_from_timestamps(t_hours))
    out.update(gate_fatal=gate.fatal, batch_index_measured=I_hat)
    k = len(sts)
    lam_hat = est[sts[0].name].arrival_rate
    base = dict(stations=tuple(M.Station(s.name, est[s.name].service_rate, s.workers, est[s.name].service_cv) for s in sts),
                external_arrivals=tuple(lam_hat if j == 0 else 0.0 for j in range(k)),
                routing=tuple(tuple(1.0 if q == j + 1 else 0.0 for q in range(k)) for j in range(k)),
                waiting_cost=co.waiting_cost, hours_per_year=co.hours)
    ops = {"M0": M.Operation(**base), "M1": M.Operation(**base, arrival_batch_index=I_hat)}
    # 2. truth for predictions
    runs = [stress_line(co.lam, sts, n_truth, co.seed + 2 + 1000 * r, **sim_kw)[:2] for r in range(TRUTH_RUNS)]
    W = np.array([w for w, _ in runs]); T = np.array([t for _, t in runs])
    out.update(true_total_h=float(T.mean()), true_waits_h=[float(x) for x in W.mean(axis=0)])
    # 3. truth for every affordable plan (common random numbers)
    befores = [stress_line(co.lam, sts, n_plan, co.seed + 100 + r, **sim_kw)[1] for r in range(REPS)]
    true_vals, true_gross = {}, {}
    for plan in affordable_plans(co):
        kk = key(plan)
        if not plan:
            true_vals[kk], true_gross[kk] = 0.0, 0.0
            continue
        after = apply_plan(sts, plan)
        g = [co.waiting_cost * co.lam * (befores[r] - stress_line(co.lam, after, n_plan, co.seed + 100 + r, **sim_kw)[1]) * co.hours
             for r in range(REPS)]
        true_gross[kk] = float(np.mean(g))
        true_vals[kk] = true_gross[kk] - sum(c.annualized for c in plan)
    best_true = max(true_vals, key=true_vals.get)
    out.update(best_true=best_true, best_true_value=true_vals[best_true], plans_true={a: round(b, 2) for a, b in true_vals.items()},
               rule_value=true_vals.get(HEURISTIC, 0.0))
    # 4. each model version's prediction and decision
    def to_change(c):
        def ap(o, c=c):
            st = list(o.stations); s = st[c.station]
            st[c.station] = (replace(s, service_rate=s.service_rate * c.amount) if c.kind == "speed"
                             else replace(s, servers=s.servers + int(c.amount)))
            return o.with_changes(stations=tuple(st))
        return M.Change(c.name, ap, c.install, c.annual, c.years)
    for name, op in ops.items():
        r = {}
        try:
            ev = M.evaluate(op)
            r.update(pred_total_h=float(sum(x.W for x in ev.station_results)), pred_waits_h=[float(x.Wq) for x in ev.station_results], refused=False)
            best, ranked = M.best_plan(op, [to_change(c) for c in co.cands], budget=co.budget)
            mv = {(" + ".join(sorted(cv.names)) or "Do nothing"): cv for cv in ranked}
            pick = " + ".join(sorted(best.names)) or "Do nothing"
            r.update(pick=pick, pick_true_value=true_vals[pick], pick_true_gross=true_gross[pick],
                     pick_promised_gross=float(mv[pick].gross_savings_per_year) if pick != "Do nothing" else 0.0,
                     plans_model={a: round(float(b.value_per_year), 2) for a, b in mv.items()})
        except ModelError as e:
            r.update(refused=True, refusal=str(e))
        out[name] = r
    out["seconds"] = round(time.time() - t0, 1)
    return out


def rows_for(rows, model):
    """Flatten into the shape benchmark.score() expects."""
    out = []
    for r in rows:
        m = r[model]
        d = {k: r[k] for k in ("band", "idx", "workers", "stations", "lam", "true_total_h", "true_waits_h", "best_true", "best_true_value", "plans_true")}
        d.update(m)
        out.append(d)
    return out


def near(v, best):
    return (best - v) <= max(0.10 * max(best, 0.0), 2_000.0)


def analyze(rows) -> dict:
    res = {"scores": {}, "hypotheses": {}, "by_violation": {}}
    for mname in ("M0", "M1"):
        rr = rows_for(rows, mname)
        res["scores"][mname] = {b: {k: v for k, v in score(rr, b).items() if k not in ("total_time_errors", "station_wait_errors")} for b in ("S", "L")}
    ok = [r for r in rows if not r["M1"].get("refused") and not r["M0"].get("refused")]
    m1_near = [near(r["M1"]["pick_true_value"], r["best_true_value"]) for r in ok]
    m0_near = [near(r["M0"]["pick_true_value"], r["best_true_value"]) for r in ok]
    rule_near = [near(r["rule_value"], r["best_true_value"]) for r in ok]
    b = sum(a and not c for a, c in zip(m1_near, rule_near)); c_ = sum(c and not a for a, c in zip(m1_near, rule_near))
    p_mc = float(sps.binomtest(b, b + c_, 0.5).pvalue) if b + c_ else 1.0
    waves = [r for r in ok if r["profile"]["process"] == "batch"]
    e0 = [abs(r["M0"]["pred_total_h"] / r["true_total_h"] - 1) for r in waves]
    e1 = [abs(r["M1"]["pred_total_h"] / r["true_total_h"] - 1) for r in waves]
    better = float(np.mean([x < y for x, y in zip(e1, e0)])) if waves else float("nan")
    res["hypotheses"] = {
        "S1": {"criterion": "Refined model (M1) picks a near-best plan, all companies", "value": float(np.mean(m1_near)), "pass_if": ">= 80%", "pass": bool(np.mean(m1_near) >= 0.80)},
        "S2": {"criterion": "M1 beats the rule of thumb on near-best plans (McNemar, paired)", "value": p_mc, "detail": f"{sum(m1_near)} vs {sum(rule_near)}; discordant {b} vs {c_}", "pass_if": "p < 0.05", "pass": bool(p_mc < 0.05)},
        "S3": {"criterion": "Wave companies: M1's total-time error is smaller than M0's", "value": better, "detail": f"{len(waves)} wave companies; median error M0 {np.median(e0) if e0 else float('nan'):.1%}, M1 {np.median(e1) if e1 else float('nan'):.1%}", "pass_if": ">= 75% of wave companies", "pass": bool(better >= 0.75)},
        "S4": {"criterion": "M1's decisions are no worse than M0's (near-best count)", "value": int(sum(m1_near)) - int(sum(m0_near)), "detail": f"M1 {sum(m1_near)}, M0 {sum(m0_near)}", "pass_if": ">= 0", "pass": bool(sum(m1_near) >= sum(m0_near))},
    }
    groups = {"waves": lambda r: r["profile"]["process"] == "batch", "rush hours": lambda r: r["profile"]["process"] == "rush",
              "random arrivals": lambda r: r["profile"]["process"] == "poisson", "lognormal work": lambda r: r["profile"]["dist"] == "lognormal",
              "absences": lambda r: r["profile"]["p_absent"] > 0, "no absences": lambda r: r["profile"]["p_absent"] == 0}
    for g, f in groups.items():
        rs = [r for r in ok if f(r)]
        if not rs:
            continue
        res["by_violation"][g] = {"companies": len(rs)} | {
            f"{m}_{q}": v for m in ("M0", "M1") for q, v in (
                ("total_err", float(np.median([abs(r[m]["pred_total_h"] / r["true_total_h"] - 1) for r in rs]))),
                ("near_best", int(sum(near(r[m]["pick_true_value"], r["best_true_value"]) for r in rs))),
                ("exact", int(sum(r[m]["pick"] == r["best_true"] for r in rs))))} | {"rule_near_best": int(sum(near(r["rule_value"], r["best_true_value"]) for r in rs))}
    return res


def main(which: str) -> int:
    out_path = RESULTS / f"stress_{which}.json"
    if which in ("sealed", "replication") and out_path.exists():
        print(f"Refusing: the {which} stress set has already been run.")
        return 2
    rev = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT).decode().strip()
    dirty = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "model"], cwd=ROOT).returncode != 0
    if which in ("sealed", "replication") and dirty:
        print("Refusing: model/ has uncommitted changes; the sealed run must use a committed model.")
        return 2
    t0 = time.time()
    with Pool(2) as pool:
        rows = pool.map(assess, SETS[which], chunksize=1)
    res = {"set": which, "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "code_revision": rev,
           "minutes": round((time.time() - t0) / 60, 1), "rows": rows} | analyze(rows)
    out_path.write_text(json.dumps(res, indent=1, default=float))
    for k, v in res["hypotheses"].items():
        print(k, v)
    for g, v in res["by_violation"].items():
        print(g, v)
    print(f"{len(rows)} companies in {res['minutes']} min")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "dev"))
