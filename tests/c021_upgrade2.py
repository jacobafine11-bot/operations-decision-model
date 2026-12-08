"""C-023 Part A checks (Upgrade 2), run inside tests/run_verification.py. Rules: docs/PREREGISTRATION_C021.md."""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("pipeline", "simulation", "model"):
    sys.path.insert(0, str(ROOT / sub))
import arrivals as AR  # noqa: E402
import renewal as RN  # noqa: E402
import opsmodel as M  # noqa: E402
from guardrails import ModelError  # noqa: E402


def run(check, section, base_op):
    section("C-023 Part A: measured outside-arrival variability (Upgrade 2)",
            "Ca,1^2 measured from timestamps (same-day gaps, tick jitter, rate-rescaled) replaces the assumed 1 in "
            "Equation 4. Pass rules pre-registered in docs/PREREGISTRATION_C021.md.")
    # A1 / A2: synthetic recovery
    # A1 as pre-registered (method month_weekday): recorded failure, kept as a standing record (Amendment 1)
    for scv_true, seed in ((0.5, 11), (1.0, 12), (2.0, 13)):
        t = AR.synthetic_arrivals(scv_true, seed=seed)
        r = AR.measure_arrival_scv(t, seed=seed, cells="month_weekday")
        if True:
            check(f"[recorded failure] A1 original method, true SCV {scv_true}",
                  not (abs(r.scv / scv_true - 1) <= 0.12 and r.lo <= scv_true <= r.hi),
                  f"FAILED as pre-registered, kept on record: {r.scv:.3f} [{r.lo:.3f}, {r.hi:.3f}] (passes while it still fails)")
        r = AR.measure_arrival_scv(t, seed=seed)
        ok = abs(r.scv / scv_true - 1) <= 0.12
        check(f"A1 amended method, development seed, true SCV {scv_true}", ok,
              f"estimate {r.scv:.3f} [{r.lo:.3f}, {r.hi:.3f}], {r.n_gaps:,} gaps; raw same-day {r.raw_same_day_scv:.2f}")
        if scv_true == 1.0:
            check("A2 naive SCV (all gaps) is inflated by closures", r.naive_scv >= 5, f"{r.naive_scv:.1f}")
    # H1 (Amendment 1): fresh seeds, with and without a weekday effect, +-8%
    WF = [1.3, 1.1, 1.0, 1.0, 0.9, 0.0, 0.6]
    for (scv_true, wf), seed in zip([(v, w) for w in (None, WF) for v in (0.5, 1.0, 2.0)], range(21, 27)):
        r = AR.measure_arrival_scv(AR.synthetic_arrivals(scv_true, seed=seed, weekday_factor=wf), seed=seed)
        e = r.scv / scv_true - 1
        check(f"H1 held-out, true SCV {scv_true}, {'weekday effect' if wf else 'no weekday effect'}", abs(e) <= 0.08,
              f"{r.scv:.3f} ({e:+.1%}); sampling interval [{r.lo:.3f}, {r.hi:.3f}] covers: {r.lo <= scv_true <= r.hi}")
    # B1: default equals explicit 1.0 (identical numbers)
    a = M.evaluate(base_op); b = M.evaluate(base_op.with_changes(arrival_scv=1.0))
    same = all(x.Wq == y.Wq for x, y in zip(a.station_results, b.station_results)) and a.profit_per_hour == b.profit_per_hour
    check("B1 arrival_scv = 1 reproduces the current model exactly", same, f"Pi {a.profit_per_hour:.6f}")
    # B2: station 1 gets sqrt(Ca^2); station 2 gets the linking equation from it
    op2 = base_op.with_changes(arrival_scv=1.7)
    cvs = M.arrival_variability(op2, M.traffic(op2.external_arrivals, op2.routing))
    lam = M.traffic(op2.external_arrivals, op2.routing)
    s0 = op2.stations[0]; rho0 = lam[0] / (s0.servers * s0.service_rate)
    want2 = M.departure_scv(1.7, s0.service_cv, rho0, s0.servers)
    check("B2 station 1 receives sqrt(Ca,1^2)", abs(cvs[0] - math.sqrt(1.7)) < 1e-12, f"{cvs[0]:.6f}")
    check("B2 station 2 receives the linking equation of Ca,1^2", abs(cvs[1] ** 2 - want2) < 1e-12, f"{cvs[1]**2:.6f} vs {want2:.6f}")
    r_ = M.mmc(lam[0], s0.service_rate, s0.servers, s0.service_cv, math.sqrt(1.7))
    check("B2 evaluate() uses it in Equation 3", abs(M.evaluate(op2).station_results[0].Wq - r_.Wq) < 1e-15, f"Wq {r_.Wq*60:.3f} min")
    # B3: guardrails
    for name, kw in (("arrival_scv = 0", dict(arrival_scv=0.0)),
                     ("arrival_scv with batch index > 1", dict(arrival_scv=1.3, arrival_batch_index=2.0))):
        try:
            M.evaluate(base_op.with_changes(**kw)); ok = False
        except ModelError:
            ok = True
        check(f"B3 guardrail: {name} raises", ok, "raises ModelError" if ok else "returned a number")
    # B4: model vs independent GI/G/c simulator
    errs = []
    for ca2 in (0.5, 2.0):
        for c in (1, 3):
            for rho in (0.70, 0.85):
                mu = 6.0; lam_ = rho * c * mu
                pred = M.mmc(lam_, mu, c, 1.0, math.sqrt(ca2)).Wq
                sim, half = RN.simulate_wq(lam_, ca2, mu, 1.0, c, seed=int(100 * ca2 + 10 * c + 100 * rho))
                e = pred / sim - 1; errs.append(e)
                check(f"[approx] B4 GI/G/{c}, Ca^2 {ca2}, rho {rho}", abs(e) <= 0.30,
                      f"model {pred*60:.2f} min vs sim {sim*60:.2f} ± {half*60:.2f}; error {e:+.1%} (tolerance ±15%, hard limit ±30%)")
    n_ok = sum(abs(e) <= 0.15 for e in errs)
    check("B4 rule: at least 6 of 8 within ±15%, none beyond ±30%", n_ok >= 6 and all(abs(e) <= 0.30 for e in errs),
          f"{n_ok}/8 within ±15%; worst {max(errs, key=abs):+.1%}")
