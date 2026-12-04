"""
c019_dev.py: development grid for C-019, what a station downstream of a wave
station sees. Practice cases only; the chosen rule is then tested once on a
pre-registered held-out grid (docs/PREREGISTRATION_C019.md).

C-018 found the C-017 line rule explodes when the wave station is a big,
nearly idle crew: it propagates the *effective* arrival SCV
    2 Wq / [C/(c mu - lambda)] - c_s^2,
which divides by the Erlang C probability C. That SCV is a device that makes
E2 return the right wait at the wave station; it is not a property of the
order stream.

Candidates for the arrival SCV fed into the linking equation (C-009) at the
wave station, i.e. what is passed downstream:
  A  current: the effective (waiting-matched) SCV                     [C-017]
  B  long-run dispersion: c^2 = I. A stable station passes on as many
     orders as it receives, so over long intervals departures have the
     same count variance as arrivals: the asymptotic index of dispersion
     of the batch Poisson stream, I, is preserved. The linking equation
     interpolates between arrival and service variability, so it gets the
     arrival stream's own variability.
  C  waves arrive intact: the next station is treated as if the waves hit
     it directly (C-017 crew formula with the same I), then linking from it.
     Upper bound when the wave station is fast and idle.
  D  geometric mean of the B and C waits at the next station.
  E  added on this grid after A-D were seen (development stage): blend B and
     C in log space with the linking equation's own weights, w = rho_1^2 on B
     (a busy wave station passes on its service pattern) and 1 - rho_1^2 on C
     (an idle one passes the waves on intact). No fitted constant.
Every candidate leaves the wave station's own wait unchanged (C-017).
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("model", "simulation"):
    sys.path.insert(0, str(ROOT / sub))

import numpy as np  # noqa: E402

import batch as BA  # noqa: E402
import opsmodel as M  # noqa: E402
from stress import StressStation, stress_line  # noqa: E402


def predict_line(lam, sts, I, rule):
    """Station waits (hours) under a downstream rule. sts: list of (mu, c, cv)."""
    out, scv_in = [], None
    for k, (mu, c, cv) in enumerate(sts):
        a = lam / mu
        C = M.erlang_c(c, a)
        base = C / (c * mu - lam)
        rho = lam / (c * mu)
        if k == 0:
            wq = BA.crew_batch_wq(lam, mu, c, cv, I, C)[0]
            eff = BA.effective_arrival_scv(wq, lam, mu, c, cv, C)
            carry = {"A": eff, "B": I, "C": I, "D": I, "E": I}[rule]
            out.append(wq)
            scv_in = M.departure_scv(carry, cv, min(rho, 0.999999), c)
            continue
        if k == 1 and rule in ("C", "D", "E"):
            w_c = BA.crew_batch_wq(lam, mu, c, cv, I, C)[0]
            w_b = base * (scv_in + cv ** 2) / 2.0
            if rule == "C":
                wq = w_c
            elif rule == "D":
                wq = math.sqrt(w_b * w_c)
            else:
                r1 = lam / (sts[0][1] * sts[0][0])
                wq = w_b ** (r1 ** 2) * w_c ** (1 - r1 ** 2)
            eff = BA.effective_arrival_scv(wq, lam, mu, c, cv, C)
            out.append(wq)
            scv_in = M.departure_scv(I, cv, min(rho, 0.999999), c)
            continue
        wq = base * (scv_in + cv ** 2) / 2.0
        out.append(wq)
        scv_in = M.departure_scv(scv_in, cv, min(rho, 0.999999), c)
    return out


def grid(seed0: int, c1s, rho1s, c2s, rho2s, batches):
    cases = []
    for i, (c1, r1, c2, r2, (kind, mean)) in enumerate(itertools.product(c1s, rho1s, c2s, rho2s, batches)):
        rng = np.random.default_rng(seed0 + i)
        lam = float(rng.uniform(20, 60))
        cv = [float(rng.uniform(0.6, 1.3)) for _ in range(3)]
        c3 = int(rng.integers(2, 7)); r3 = float(rng.uniform(0.7, 0.88))
        sts = [(lam / (c1 * r1), c1, cv[0]), (lam / (c2 * r2), c2, cv[1]), (lam / (c3 * r3), c3, cv[2])]
        cases.append(dict(i=i, seed=seed0 + 10_000 + i, lam=lam, sts=sts, kind=kind, mean=mean))
    return cases


def run_case(cs):
    sts = [StressStation(f"s{k}", mu, c, cv) for k, (mu, c, cv) in enumerate(cs["sts"])]
    n = 400_000
    w, tot, first = stress_line(cs["lam"], sts, n, cs["seed"], process="batch", batch_kind=cs["kind"], batch_mean=cs["mean"], return_raw=True)
    I = BA.batch_index(BA.batches_from_timestamps(first))
    sim = [float(x.mean()) for x in w]
    res = dict(cs, I=I, sim=sim, sim_total=float(tot.mean()))
    for rule in "ABCDE":
        p = predict_line(cs["lam"], cs["sts"], I, rule)
        res[rule] = p
        res[rule + "_total"] = sum(p) + sum(1 / mu for mu, _, _ in cs["sts"])
    return res


def summarize(rows):
    s = {}
    for rule in "ABCDE":
        e2 = [r[rule][1] / r["sim"][1] - 1 for r in rows]
        e3 = [r[rule][2] / r["sim"][2] - 1 for r in rows]
        et = [r[rule + "_total"] / r["sim_total"] - 1 for r in rows]
        s[rule] = dict(next_median=float(np.median(np.abs(e2))), next_p90=float(np.quantile(np.abs(e2), 0.9)), next_max=float(np.max(e2)), next_min=float(np.min(e2)),
                       third_median=float(np.median(np.abs(e3))), total_median=float(np.median(np.abs(et))), total_p90=float(np.quantile(np.abs(et), 0.9)), total_max=float(np.max(np.abs(et))))
    return s


if __name__ == "__main__":
    cases = grid(190_000, c1s=(2, 8, 20), rho1s=(0.3, 0.6, 0.85), c2s=(2, 6), rho2s=(0.75, 0.9), batches=(("geometric", 3.0), ("mixed", 5.0)))
    with Pool(2) as pool:
        rows = pool.map(run_case, cases, chunksize=2)
    s = summarize(rows)
    by_load = {f"rho1={r1}": summarize([r for r in rows if abs(r["sts"][0][1] * 0 + r["lam"] / (r["sts"][0][0] * r["sts"][0][1]) - r1) < 1e-6]) for r1 in (0.3, 0.6, 0.85)}
    (ROOT / "results/c019_dev.json").write_text(json.dumps({"summary": s, "by_rho1": by_load, "rows": rows}, indent=1))
    for k, v in s.items():
        print(k, {a: round(b, 3) for a, b in v.items()})
    for g, ss in by_load.items():
        print(g, {k: (round(v["next_median"], 3), round(v["next_max"], 2)) for k, v in ss.items()})
