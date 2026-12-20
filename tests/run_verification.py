"""
run_verification.py — the full verification suite.

Layer 1: closed form vs. known textbook values (exact arithmetic).
Layer 2: each result vs. a second, independent computation
         (matrix solve vs. iteration; Erlang B recursion vs. direct sum;
          critical ratio vs. brute-force cost minimization).
Layer 3: model vs. discrete-event simulation. Exact formulas are judged
         by TOST equivalence tests (pre-registered margin ±5% relative,
         alpha = 0.05; see docs/STATS_STUDY.md). Approximations are
         judged against their stated tolerance and labeled as
         approximations. Assumption-breaking runs measure where the
         model's assumptions bend; gaps are findings, not failures.
Layer 0 (new): the statistical machinery itself is validated — TOST
         against its independent CI formulation, scipy's t quantiles
         against the hard-coded table, KS and chi-square against data
         that should pass and data that should fail.

Plus unit-invariance tests (hours vs. minutes must agree) and guardrail
tests (invalid inputs must raise, not return numbers).

Writes docs/VERIFICATION_REPORT.md and results/run_record_<date>.json;
exits nonzero on any failure.
"""

from __future__ import annotations

import json
import math
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
sys.path.insert(0, str(ROOT / "simulation"))

import numpy as np
import pandas as pd  # noqa: E402
from scipy import stats as sp  # noqa: E402

import des as D  # noqa: E402
import opsmodel as M  # noqa: E402
import compound as CP  # noqa: E402
import stats as ST  # noqa: E402
from guardrails import ModelError  # noqa: E402

T0 = time.time()
REPORT: list[str] = []
FAILURES: list[str] = []
N_CHECKS = 0

EXACT_MARGIN = 0.05   # pre-registered relative equivalence margin
ALPHA = 0.05
BATCHES = 20          # batch-means batches -> df = 19


def check(name: str, ok: bool, detail: str) -> None:
    global N_CHECKS
    N_CHECKS += 1
    status = "PASS" if ok else "FAIL"
    REPORT.append(f"| {name} | {status} | {detail} |")
    if not ok:
        FAILURES.append(f"{name}: {detail}")


def section(title: str, note: str = "") -> None:
    REPORT.append("")
    REPORT.append(f"### {title}")
    if note:
        REPORT.append("")
        REPORT.append(note)
    REPORT.append("")
    REPORT.append("| Check | Result | Detail |")
    REPORT.append("|---|---|---|")


# =====================================================================
# Layer 0 — validate the statistical machinery itself
# =====================================================================
section("Layer 0: the statistical tests, tested",
        "Before any test is trusted to judge the model, it is judged itself: "
        "against an independent formulation of the same decision, and against "
        "data constructed to pass and data constructed to fail.")

# scipy t quantiles vs. the hard-coded table used by the simulator's CIs.
worst = max(abs(float(sp.t.ppf(0.975, df)) - D.t975(df)) for df in range(1, 31))
check("scipy t(0.975) vs. hard-coded table (df 1-30)", worst < 5e-4,
      f"worst abs diff {worst:.1e}")

# TOST decision vs. the 90%-CI criterion (mathematically identical).
rng = np.random.default_rng(3)
agree = 0
trials = 400
for _ in range(trials):
    mean = rng.normal(1.0, 0.05)
    se = rng.uniform(0.005, 0.05)
    m = rng.uniform(0.01, 0.10)
    t1 = ST.tost_one_sample(mean, se, 19, 1.0, m)
    agree += (t1.equivalent == ST.tost_ci_criterion(mean, se, 19, 1.0, m))
check("TOST decision == 90% CI criterion (400 random cases)", agree == trials,
      f"{agree}/{trials} agreements")

# TOST calibration: when the true difference EQUALS the margin, the
# equivalence claim should fire at ~alpha (here, with known-variance-ish
# large df, close to 5%).
rng = np.random.default_rng(11)
fires = 0
reps = 4000
for _ in range(reps):
    x = rng.normal(1.05, 0.10, 400)          # true diff exactly at margin 0.05
    se = x.std(ddof=1) / math.sqrt(len(x))
    fires += ST.tost_one_sample(x.mean(), se, len(x) - 1, 1.0, 0.05).equivalent
rate = fires / reps
check("TOST type-I rate at the margin ~ alpha", 0.03 < rate < 0.07,
      f"fired {rate:.3f} (target 0.05)")

# KS: true exponential gaps must pass; uniform gaps must fail.
rng = np.random.default_rng(5)
ks_good = ST.ks_exponential(rng.exponential(0.25, 2500), seed=1)
ks_bad = ST.ks_exponential(rng.uniform(0, 0.5, 2500), seed=2)
check("KS passes true exponential gaps", ks_good.p_value > ALPHA,
      f"D={ks_good.statistic:.4f}, p={ks_good.p_value:.3f}")
check("KS rejects uniform gaps", ks_bad.p_value < ALPHA,
      f"D={ks_bad.statistic:.4f}, p={ks_bad.p_value:.3f}")

# Chi-square: Poisson counts must pass; constant counts must fail.
chi_good = ST.chi2_poisson(rng.poisson(6.0, 400))
chi_bad = ST.chi2_poisson(np.full(400, 6))
check("Chi-square passes Poisson counts", chi_good.p_value > ALPHA,
      f"chi2={chi_good.statistic:.2f}, df={chi_good.df}, p={chi_good.p_value:.3f}")
check("Chi-square rejects constant counts", chi_bad.p_value < ALPHA,
      f"chi2={chi_bad.statistic:.2f}, df={chi_bad.df}, p={chi_bad.p_value:.4f}")

# =====================================================================
# Layer 1 — textbook reductions (exact)
# =====================================================================
section("Layer 1: closed form vs. textbook values")

r = M.mm1(2.0, 3.0)
check("M/M/1 rho (lam=2, mu=3)", abs(r.rho - 2 / 3) < 1e-12, f"rho={r.rho:.6f}, expect 0.666667")
check("M/M/1 L", abs(r.L - 2.0) < 1e-12, f"L={r.L:.6f}, expect 2")
check("M/M/1 W", abs(r.W - 1.0) < 1e-12, f"W={r.W:.6f}, expect 1")
check("M/M/1 Lq", abs(r.Lq - 4 / 3) < 1e-12, f"Lq={r.Lq:.6f}, expect 1.333333")
check("M/M/1 Wq", abs(r.Wq - 2 / 3) < 1e-12, f"Wq={r.Wq:.6f}, expect 0.666667")
check("Little's law L = lam W", abs(r.L - 2.0 * r.W) < 1e-12, "internal consistency")
check("Little's law Lq = lam Wq", abs(r.Lq - 2.0 * r.Wq) < 1e-12, "internal consistency")

c_hand = M.erlang_c(3, 2.0)
check("Erlang C (c=3, a=2) = 4/9 (worked by hand in D4)",
      abs(c_hand - 4 / 9) < 1e-12, f"C={c_hand:.9f}")

r1, rc = M.mm1(2.0, 3.0), M.mmc(2.0, 3.0, 1)
ok = all(abs(getattr(r1, f) - getattr(rc, f)) < 1e-12
         for f in ("rho", "p_wait", "Lq", "Wq", "L", "W"))
check("M/M/c (c=1) == M/M/1", ok, "all six outputs identical")

# C-004 reduction: cv = 1 must reproduce plain M/M/c exactly.
ra, rb = M.mmc(10.0, 4.0, 3), M.mmc(10.0, 4.0, 3, service_cv=1.0)
ok = all(abs(getattr(ra, f) - getattr(rb, f)) < 1e-15
         for f in ("rho", "p_wait", "Lq", "Wq", "L", "W"))
check("Kingman factor at cv=1 changes nothing (C-004 reduction)", ok,
      "corrected model collapses to M/M/c exactly")

# C-004 exactness at c=1: the correction equals Pollaczek-Khinchine.
lam_, mu_, cv_ = 4.0, 6.0, 1.5
pk = (lam_ / mu_) / (mu_ - lam_) * (1 + cv_ ** 2) / 2
got = M.mmc(lam_, mu_, 1, service_cv=cv_).Wq
check("M/G/1 correction == Pollaczek-Khinchine (algebra)",
      abs(got - pk) < 1e-12, f"Wq={got:.6f}, PK={pk:.6f}")

# C-009 QNA linking equation: exact limiting cases.
check("QNA: Poisson in + exponential service -> Poisson out (Burke)",
      abs(M.departure_scv(1.0, 1.0, 0.85, 3) - 1.0) < 1e-12,
      f"Cd^2 = {M.departure_scv(1.0, 1.0, 0.85, 3):.12f}")
check("QNA: idle single server passes arrivals through (rho -> 0)",
      abs(M.departure_scv(0.37, 0.5, 0.0, 1) - 0.37) < 1e-12,
      f"Cd^2 = {M.departure_scv(0.37, 0.5, 0.0, 1):.12f}")
check("QNA: saturated single server passes service through (rho -> 1)",
      abs(M.departure_scv(1.9, 0.6, 1.0, 1) - 0.36) < 1e-12,
      f"Cd^2 = {M.departure_scv(1.9, 0.6, 1.0, 1):.12f}")
ra, rb = M.mmc(10.0, 4.0, 3, 0.7), M.mmc(10.0, 4.0, 3, 0.7, arrival_cv=1.0)
check("arrival_cv = 1 changes nothing (C-009 reduction)",
      abs(ra.Wq - rb.Wq) < 1e-15, "identical to the C-004 model")
_net = M.Operation(stations=(M.Station("a", 5.0, 2), M.Station("b", 9.0, 1)),
                   external_arrivals=(4.0, 1.0), routing=((0.0, 1.0), (0.0, 0.0)))
check("Non-serial network keeps random arrivals (documented limit)",
      M.arrival_variability(_net, M.traffic(_net.external_arrivals, _net.routing)) == [1.0, 1.0],
      "outside orders enter two stations, so no propagation is attempted")

# C-011/C-012 uncertainty ranges: exact limiting behavior.
import uncertainty as U  # noqa: E402
_lineop = M.Operation(stations=(M.Station("P", 8.0, 3, 0.8), M.Station("K", 13.0, 2, 0.6)),
                      external_arrivals=(20.0, 0.0), routing=((0, 1), (0, 0)))
_iv = U.intervals(_lineop, [10**12, 10**12], 10**12, include_approx=False, draws=200)
_pt = M.evaluate(_lineop).station_results[0].Wq
check("Ranges collapse to the point with unlimited data (C-011)",
      abs(_iv.waits[0].lo - _pt) / _pt < 1e-4 and abs(_iv.waits[0].hi - _pt) / _pt < 1e-4,
      f"[{_iv.waits[0].lo*60:.4f}, {_iv.waits[0].hi*60:.4f}] min around {_pt*60:.4f}")
_w = [(lambda r: r.waits[0].hi - r.waits[0].lo)(U.intervals(_lineop, [n, n], n, include_approx=False, draws=400))
      for n in (1_000, 10_000, 100_000)]
check("Ranges narrow as data grows (C-011)", _w[0] > _w[1] > _w[2],
      f"widths {[round(x*60, 2) for x in _w]} min for 1k, 10k, 100k orders")
_a = U.intervals(_lineop, [10**12, 10**12], 10**12, include_approx=True, draws=4000, seed=3)
_lr = np.log(_a.waits[1].hi / M.evaluate(_lineop).station_results[1].Wq)
check("Approximation term alone gives the measured spread (C-012)",
      abs(_lr - 1.645 * U.APPROX_SD_DOWNSTREAM) < 0.02,
      f"log(upper/point) {_lr:.3f} vs 1.645 x {U.APPROX_SD_DOWNSTREAM} = {1.645 * U.APPROX_SD_DOWNSTREAM:.3f}")

# C-022 regression: draws past capacity must give an unbounded range, never nan.
import math as _m  # noqa: E402
_tight = M.Operation(stations=(M.Station("P", 8.0, 3, 0.8), M.Station("K", 13.0, 2, 0.6), M.Station("L", 25.0, 1, 1.0)),
                     external_arrivals=(20.0, 0.0, 0.0), routing=((0, 1, 0), (0, 0, 1), (0, 0, 0)))
_iv2 = U.intervals(_tight, [30, 30, 30], 30, draws=1000, seed=1)
_vals = [x for w in _iv2.waits for x in (w.lo, w.hi)] + [_iv2.total.lo, _iv2.total.hi]
check("Ranges with past-capacity draws are unbounded, not nan (C-022)",
      not any(_m.isnan(v) for v in _vals) and _iv2.total.hi == _m.inf and _iv2.total.p_unstable > 0.05,
      f"{_iv2.total.p_unstable:.0%} of draws past capacity; total range {_iv2.total.lo*60:.1f} to {_iv2.total.hi} min")
_iv3 = U.intervals(_tight, [10**6] * 3, 10**6, draws=400, seed=1)
check("Fully stable inputs keep finite ranges after the fix (C-022)",
      all(_m.isfinite(w.hi) for w in _iv3.waits) and _m.isfinite(_iv3.total.hi), "1,000,000 observations per input")

# C-022 regression: estimator refuses, with a reason, inputs it cannot estimate (was a crash).
import tempfile as _tf  # noqa: E402
sys.path.insert(0, str(ROOT / "pipeline"))
from estimate import estimate_stations as _es  # noqa: E402
_t = pd.Timestamp("2027-01-12 08:00")
_df = pd.DataFrame({"order_id": ["a", "b"], "station": ["s", "s"], "arrived_at": [_t, _t],
                    "started_at": [_t, _t], "finished_at": [_t + pd.Timedelta(minutes=5), _t + pd.Timedelta(minutes=7)]})
with _tf.TemporaryDirectory() as _d:
    _df.to_parquet(_d + "/o.parquet", index=False)
    try:
        _es(_d + "/o.parquet"); _msg = None
    except ModelError as _e:
        _msg = str(_e)
check("Estimator refuses a station whose orders all arrive at once, with the reason (C-022)",
      _msg is not None and "same moment" in _msg, _msg or "no error raised")

# C-006 Erlang A exact identities.
ea, ec = M.erlang_a(10.0, 4.0, 3, 1e-9), M.mmc(10.0, 4.0, 3)
check("Erlang A with theta -> 0 equals Erlang C (C-006)",
      abs(ea.Wq_all - ec.Wq) / ec.Wq < 1e-6,
      f"Wq {ea.Wq_all:.9f} vs {ec.Wq:.9f}")
ea = M.erlang_a(12.0, 3.0, 3, 3.0)   # theta == mu -> N ~ Poisson(lam/mu)
pois = sp.poisson(4.0)
lq_pois = float(sum((k - 3) * pois.pmf(k) for k in range(4, 200)))
check("Erlang A with theta == mu matches Poisson identity (C-006)",
      abs(ea.Lq - lq_pois) < 1e-10, f"Lq {ea.Lq:.12f} vs {lq_pois:.12f}")
check("Erlang A flow balance: busy servers == throughput / mu",
      abs(ea.L_busy - ea.throughput / 3.0) < 1e-10,
      f"{ea.L_busy:.10f} vs {ea.throughput/3.0:.10f}")
ea = M.erlang_a(14.0, 4.0, 3, 3.0)   # overloaded: lam > c mu
check("Erlang A answers an overloaded system (lam > c mu)",
      0 < ea.p_abandon < 1 and math.isfinite(ea.Wq_all),
      f"P(abandon)={ea.p_abandon:.4f}; Erlang C would refuse")

lam = M.traffic([2.0, 0.0], [[0.0, 1.0], [0.0, 0.0]])
L_each = [M.mm1(l, mu).L for l, mu in zip(lam, (3.0, 4.0))]
check("Jackson tandem L_total (2;3,4)", abs(sum(L_each) - 3.0) < 1e-12,
      f"L={sum(L_each):.6f}, expect 3")

inv = M.newsvendor_normal(100.0, 20.0, 5.0, 5.0)
check("Newsvendor symmetric S* = mean", abs(inv.S_star - 100.0) < 1e-6,
      f"S*={inv.S_star:.4f}, expect 100")
check("Normal loss G(0) = 0.398942",
      abs(M.normal_loss(0.0) - 1 / math.sqrt(2 * math.pi)) < 1e-12,
      f"G(0)={M.normal_loss(0.0):.6f}")

# =====================================================================
# Layer 2 — independent second computations
# =====================================================================
section("Layer 2: independent second computations")

gamma = [10.0, 0.0, 2.0]
P = [[0.0, 0.8, 0.0], [0.1, 0.0, 0.7], [0.0, 0.05, 0.0]]
lam_solve = M.traffic(gamma, P)
lam_iter = M.traffic_by_iteration(gamma, P)
diff = float(np.max(np.abs(lam_solve - lam_iter)))
check("E1 solve vs. iteration (rework loop)", diff < 1e-9,
      f"max diff {diff:.2e}; lambda={np.round(lam_solve, 4).tolist()}")

out_flow = float(sum(l * (1 - sum(row)) for l, row in zip(lam_solve, P)))
check("E1 flow conservation", abs(out_flow - sum(gamma)) < 1e-9,
      f"out={out_flow:.6f}, in={sum(gamma):.6f}")

worst = 0.0
for c in (1, 2, 3, 5, 8, 15, 40, 100):
    for rho in (0.3, 0.6, 0.85, 0.95, 0.99):
        a = rho * c
        worst = max(worst, abs(M.erlang_c(c, a) - M.erlang_c_direct(c, a)))
check("Erlang C recursion vs. direct sum (40 cases)", worst < 1e-10,
      f"worst abs diff {worst:.2e}")

worst = max(abs(M._Phi(M._Phi_inv(p)) - p) for p in
            (0.01, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99, 0.999))
check("Normal inverse cdf round trip", worst < 1e-10, f"worst {worst:.2e}")
worst = max(abs(M._Phi_inv(p) - float(sp.norm.ppf(p))) for p in
            (0.01, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99))
check("Normal inverse cdf vs. scipy", worst < 1e-8, f"worst {worst:.2e}")

t0 = time.time()
S_bf, S_grid, costs = D.newsvendor_brute_force(100.0, 20.0, 9.0, 3.0)
inv = M.newsvendor_normal(100.0, 20.0, 9.0, 3.0)
grid_step = S_grid[1] - S_grid[0]
check("Newsvendor S* vs. brute force (1M draws)",
      abs(S_bf - inv.S_star) <= 3 * grid_step,
      f"closed form {inv.S_star:.2f}, brute force {S_bf:.2f} "
      f"(grid step {grid_step:.2f}, {time.time()-t0:.1f}s)")

i_near = int(np.argmin(np.abs(S_grid - inv.S_star)))
inv_at = M.newsvendor_normal(100.0, 20.0, 9.0, 3.0, S=float(S_grid[i_near]))
rel = abs(costs[i_near] - inv_at.cost_per_cycle) / inv_at.cost_per_cycle
check("Newsvendor expected cost vs. simulated cost", rel < 0.01,
      f"closed form ${inv_at.cost_per_cycle:.2f}, simulated ${costs[i_near]:.2f} "
      f"(rel diff {rel:.3%})")

# =====================================================================
# Layer 3 — model vs. discrete-event simulation
# =====================================================================
SIM_ROWS: list[str] = []      # exact theory: TOST table
APPROX_ROWS: list[str] = []   # approximations: tolerance table


def equiv_check(name: str, theory: float, est: D.Estimate) -> None:
    """Exact theory vs. simulation, judged by TOST at the pre-registered
    ±5% relative margin."""
    se = est.half_width / D.t975(BATCHES - 1)
    res = ST.tost_one_sample(est.mean, se, BATCHES - 1, theory,
                             margin=EXACT_MARGIN * abs(theory), alpha=ALPHA)
    verdict = "equivalent" if res.equivalent else "NOT shown equivalent"
    SIM_ROWS.append(
        f"| {name} | {theory:.5f} | {est.mean:.5f} ± {est.half_width:.5f} "
        f"| ±{EXACT_MARGIN:.0%} | {res.p_value:.2e} | {verdict} |")
    check(f"[sim] {name}", res.equivalent,
          f"theory {theory:.5f}, sim {est.mean:.5f} ± {est.half_width:.5f}, "
          f"rel diff {res.rel_diff:+.2%}, TOST p={res.p_value:.2e}")


def approx_check(name: str, predicted: float, est: D.Estimate,
                 tol: float, basis: str) -> None:
    """Approximation vs. simulation: judged against its stated tolerance
    and labeled as an approximation, never as proven equivalence."""
    rel = abs(est.mean - predicted) / predicted
    ok = rel < tol
    APPROX_ROWS.append(
        f"| {name} | {predicted:.5f} | {est.mean:.5f} ± {est.half_width:.5f} "
        f"| {rel:.1%} | {tol:.0%} | {basis} |")
    check(f"[approx] {name}", ok,
          f"predicted {predicted:.5f}, sim {est.mean:.5f}, rel {rel:.2%} "
          f"(tolerance {tol:.0%})")


# Exact cases: M/M/1, M/M/c, tandem Jackson, and M/G/1 via P-K (C-004).
# Sample sizes scale with utilization: high-rho queues are strongly
# autocorrelated, and TOST needs the 90% CI inside ±5%, which sets a
# power requirement (se below ~2.9% relative). See SIMULATION_METHODS.
for lam_, mu_, n_ in ((2.0, 3.0, 400_000), (9.0, 10.0, 2_500_000)):
    th = M.mm1(lam_, mu_)
    s = D.simulate_mmc(lam_, mu_, 1, seed=int(lam_ * 10),
                       n_customers=n_, warmup=n_ // 10)
    equiv_check(f"M/M/1 Wq (lam={lam_}, mu={mu_})", th.Wq, s.Wq)
    equiv_check(f"M/M/1 L (lam={lam_}, mu={mu_})", th.L, s.L_little)

for lam_, mu_, c_, n_ in ((10.0, 4.0, 3, 400_000), (20.0, 4.0, 6, 1_600_000),
                          (3.0, 4.0, 2, 400_000)):
    th = M.mmc(lam_, mu_, c_)
    s = D.simulate_mmc(lam_, mu_, c_, seed=c_, n_customers=n_, warmup=n_ // 10)
    equiv_check(f"M/M/{c_} Wq (lam={lam_}, mu={mu_})", th.Wq, s.Wq)
    equiv_check(f"M/M/{c_} P(wait)", th.p_wait, s.p_wait)

lam_t, mus = 2.0, (3.0, 4.0, 5.0)
th_W = sum(M.mm1(lam_t, mu).W for mu in mus)
s = D.simulate_tandem(lam_t, mus, seed=5)
equiv_check("Tandem 3-station W_total (Jackson)", th_W, s.W_total)

# M/G/1 with the C-004 correction is EXACT (Pollaczek-Khinchine): test
# it against simulation at high and low variability.
for cv_ in (1.5, 0.5):
    th = M.mmc(4.0, 6.0, 1, service_cv=cv_)
    s = D.simulate_mmc(4.0, 6.0, 1, cv_service=cv_, seed=int(cv_ * 100),
                       n_customers=600_000, warmup=60_000)
    equiv_check(f"M/G/1 Wq, cv={cv_} (P-K exact, C-004)", th.Wq, s.Wq)

# Erlang A (C-006) vs. the independent abandonment simulator, including
# an overloaded system Erlang C cannot describe.
for lam_, mu_, c_, th_ in ((10.0, 4.0, 3, 6.0), (14.0, 4.0, 3, 3.0),
                           (20.0, 3.0, 8, 2.0)):
    th = M.erlang_a(lam_, mu_, c_, th_)
    s = D.simulate_mmc_abandon(lam_, mu_, c_, th_, seed=int(lam_ * 7),
                               n_customers=1_000_000, warmup=100_000)
    equiv_check(f"Erlang A Wq_all (lam={lam_}, mu={mu_}, c={c_}, theta={th_})",
                th.Wq_all, s.Wq_all)
    equiv_check(f"Erlang A P(abandon) (lam={lam_}, c={c_}, theta={th_})",
                th.p_abandon, s.p_abandon)

# Approximations: the multi-server Kingman factor, now the model default.
th = M.mmc(10.0, 4.0, 3, service_cv=0.5)
s_lowvar = D.simulate_mmc(10.0, 4.0, 3, cv_service=0.5, seed=99)
approx_check("M/G/3 Wq, cv=0.5 (Kingman, C-004)", th.Wq, s_lowvar.Wq,
             tol=0.12, basis="Allen-Cunneen/Kingman factor; raw M/M/c was 35% off")
th = M.mmc(10.0, 4.0, 3, service_cv=1.4)
s_hivar = D.simulate_mmc(10.0, 4.0, 3, cv_service=1.4, seed=101,
                         n_customers=600_000, warmup=60_000)
approx_check("M/G/3 Wq, cv=1.4 (Kingman, C-004)", th.Wq, s_hivar.Wq,
             tol=0.12, basis="Allen-Cunneen/Kingman factor, high variability")

# C-009: serial line with non-exponential crews, QNA-corrected model vs.
# event-log simulation (approximation: labeled, held to tolerance).
from eventlog import StationTruth, generate_orders, observed_station_times  # noqa: E402
_sts = [StationTruth("P", 8.0, 3, 0.8), StationTruth("K", 13.0, 2, 0.6),
        StationTruth("L", 30.0, 1, 1.0)]
_op = M.Operation(stations=tuple(M.Station(s.name, s.service_rate, s.workers, s.cv) for s in _sts),
                  external_arrivals=(22.0, 0.0, 0.0),
                  routing=((0, 1, 0), (0, 0, 1), (0, 0, 0)))
_obs = observed_station_times(generate_orders(22.0, _sts, 200_000, 77)).set_index("station")
for _s, _r in zip(_sts, M.evaluate(_op).station_results):
    _o = float(_obs.loc[_s.name, "obs_wait_h"])
    approx_check(f"Serial line wait at {_s.name} (QNA, C-009)", _r.Wq,
                 D.Estimate(_o, 0.0), tol=0.20,
                 basis="QNA linking equation + Kingman; event-log simulation, 200k orders")

# Absenteeism: binomial mixture of Erlang C as the model's approximation.
lam_, mu_, c_, p_abs = 10.0, 4.0, 3, 0.08
mix_th, mass = 0.0, 0.0
for k in range(1, c_ + 1):
    pk_ = math.comb(c_, k) * (1 - p_abs) ** k * p_abs ** (c_ - k)
    try:
        mix_th += pk_ * M.mmc(lam_, mu_, k).Wq
        mass += pk_
    except ModelError:
        pass
s_abs = D.simulate_mmc_absenteeism(lam_, mu_, c_, p_abs, seed=47)
APPROX_ROWS.append(
    f"| Absenteeism 8%, crew of 3 | {mix_th:.5f} (mixture, stable crews = {mass:.0%} of days) "
    f"| {s_abs.mean:.5f} ± {s_abs.half_width:.5f} | {(s_abs.mean-mix_th)/mix_th:+.1%} | finding | "
    f"Mixture understates: short-crew days have no steady state; use simulation for staffing under absence |")

section("Layer 3a: exact theory vs. simulation (TOST equivalence)",
        f"Pre-registered margin ±{EXACT_MARGIN:.0%} relative, alpha = {ALPHA}. "
        "'Equivalent' means the TOST null (difference at least the margin) is "
        "rejected: positive evidence the model is within ±5% of the simulation. "
        "docs/STATS_STUDY.md defends this choice; docs/SIMULATION_METHODS.md "
        "documents how each simulation ran.")
REPORT.pop()  # replace the default check-table header for this section
REPORT.pop()
REPORT.append("| Scenario | Theory | Simulation (95% CI) | Margin | TOST p | Verdict |")
REPORT.append("|---|---|---|---|---|---|")
REPORT.extend(SIM_ROWS)

REPORT.append("")
REPORT.append("**Layer 3b: approximations and findings** (judged against stated "
              "tolerance; never claimed as proven equivalence):")
REPORT.append("")
REPORT.append("| Scenario | Model prediction | Simulation (95% CI) | Gap | Tolerance | Basis |")
REPORT.append("|---|---|---|---|---|---|")
REPORT.extend(APPROX_ROWS)

# =====================================================================
# Unit invariance
# =====================================================================
section("Unit invariance: hours vs. minutes")

th_hr = M.mmc(20.0, 8.0, 3, service_cv=0.7)
th_min = M.mmc(20.0 / 60, 8.0 / 60, 3, service_cv=0.7)
check("rho identical", abs(th_hr.rho - th_min.rho) < 1e-12,
      f"{th_hr.rho:.6f} vs {th_min.rho:.6f}")
check("P(wait) identical", abs(th_hr.p_wait - th_min.p_wait) < 1e-12,
      f"{th_hr.p_wait:.6f} vs {th_min.p_wait:.6f}")
check("L identical (counts are unitless)", abs(th_hr.L - th_min.L) < 1e-9,
      f"{th_hr.L:.6f} vs {th_min.L:.6f}")
check("W converts by exactly 60", abs(th_hr.W * 60 - th_min.W) < 1e-9,
      f"{th_hr.W*60:.6f} min vs {th_min.W:.6f} min")
check("cv is dimensionless (same correction in both unit systems)",
      abs(th_hr.Wq * 60 - th_min.Wq) < 1e-9,
      f"Wq {th_hr.Wq*60:.6f} min vs {th_min.Wq:.6f} min")


def _op(unit_scale: float, hours_per_year: float) -> M.Operation:
    return M.Operation(
        stations=(M.Station("pick", 8.0 * unit_scale, 3, service_cv=0.8),
                  M.Station("pack", 13.0 * unit_scale, 2, service_cv=0.6),
                  M.Station("load", 25.0 * unit_scale, 1, service_cv=1.0)),
        external_arrivals=(20.0 * unit_scale, 0.0, 0.0),
        routing=((0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, 0.0)),
        products=(M.Product("liners", 500, 120, 6.0, 1.5),),
        margin=9.0,
        waiting_cost=4.0 * unit_scale,
        hourly_overhead=120.0 * unit_scale,
        hours_per_year=hours_per_year,
    )


op_hr = _op(1.0, 2000.0)
op_min = _op(1.0 / 60, 2000.0 * 60)
pi_hr = M.evaluate(op_hr)
pi_min = M.evaluate(op_min)
check("E5 profit: $/hr == 60 x $/min",
      abs(pi_hr.profit_per_hour - 60 * pi_min.profit_per_hour) < 1e-6,
      f"${pi_hr.profit_per_hour:.4f}/hr vs ${60*pi_min.profit_per_hour:.4f}/hr")
check("E5 bottleneck named identically", pi_hr.bottleneck == pi_min.bottleneck,
      f"'{pi_hr.bottleneck}' vs '{pi_min.bottleneck}'")


def _faster_pick(factor: float):
    def apply(op: M.Operation) -> M.Operation:
        from dataclasses import replace as _rep
        sts = list(op.stations)
        sts[0] = _rep(sts[0], service_rate=sts[0].service_rate * factor)
        return op.with_changes(stations=tuple(sts))
    return apply


ch_hr = M.Change("re-slot", _faster_pick(1.25), install_cost=3000.0)
v_hr = M.value_of_changes(op_hr, [ch_hr]).value_per_year
v_min = M.value_of_changes(op_min, [ch_hr]).value_per_year
check("E6 value identical across units", abs(v_hr - v_min) < 1e-4,
      f"${v_hr:,.2f}/yr vs ${v_min:,.2f}/yr")

# =====================================================================
# Decision layer (E5–E7) behavior
# =====================================================================
section("Decision layer: E5–E7 behavior")

base = M.evaluate(op_hr)
check("Bottleneck is picking (highest rho)", base.bottleneck == "pick",
      f"loads {['%.2f' % r.rho for r in base.station_results]}")


def _faster_pack(op: M.Operation) -> M.Operation:
    from dataclasses import replace as _rep
    sts = list(op.stations)
    sts[1] = _rep(sts[1], service_rate=sts[1].service_rate * 1.3)
    return op.with_changes(stations=tuple(sts))


ch_pack = M.Change("faster packing", _faster_pack, install_cost=5000.0)
v_pick = M.value_of_changes(op_hr, [ch_hr])
v_pack = M.value_of_changes(op_hr, [ch_pack])
check("Bottleneck fix beats non-bottleneck fix",
      v_pick.value_per_year > v_pack.value_per_year,
      f"pick ${v_pick.value_per_year:,.0f}/yr vs pack ${v_pack.value_per_year:,.0f}/yr")

best, ranked = M.best_plan(op_hr, [ch_hr, ch_pack], budget=10_000)
check("E7 never ranks below 'do nothing'", best.value_per_year >= 0,
      f"best = {list(best.names) or 'do nothing'} at ${best.value_per_year:,.0f}/yr")

inter = M.interaction(op_hr, ch_hr, ch_pack)
check("Interaction term computed and finite", math.isfinite(inter),
      f"I(pick,pack) = ${inter:,.0f}/yr "
      f"({'complements' if inter > 0 else 'substitutes' if inter < 0 else 'independent'})")

pi_more = M.evaluate(M.apply_changes(op_hr, [ch_hr])).profit_per_hour
check("More bottleneck capacity never lowers Pi",
      pi_more >= base.profit_per_hour - 1e-9,
      f"{base.profit_per_hour:.2f} -> {pi_more:.2f} $/hr")

flip = M.sensitivity(op_hr, [ch_hr], [ch_pack], "waiting_cost", 0.5, 40.0)
check("Sensitivity sweep runs", flip is None or 0.5 <= flip <= 40.0,
      f"flip point: {'none in range' if flip is None else f'${flip:.2f}/order-hr'}")

# =====================================================================
# Guardrails: invalid inputs must raise
# =====================================================================
section("Guardrails: invalid inputs must raise")


def must_raise(name: str, fn):
    try:
        fn()
    except ModelError as e:
        check(name, True, f"raised: {str(e)[:70]}")
    except Exception as e:
        check(name, False, f"raised wrong type {type(e).__name__}: {e}")
    else:
        check(name, False, "returned a number instead of raising")


must_raise("Unstable M/M/1 (lam >= mu)", lambda: M.mm1(5.0, 4.0))
must_raise("Unstable crew (rho >= 1)", lambda: M.mmc(13.0, 4.0, 3))
must_raise("Negative arrival rate", lambda: M.mm1(-1.0, 4.0))
must_raise("Zero or negative service cv", lambda: M.mmc(2.0, 4.0, 1, service_cv=0.0))
must_raise("Routing rows sum > 1", lambda: M.traffic([1.0, 0.0], [[0.6, 0.6], [0.0, 0.0]]))
must_raise("Flow-trapping routing", lambda: M.traffic([1.0, 1.0], [[0.0, 1.0], [1.0, 0.0]]))
must_raise("Zero service rate", lambda: M.mm1(1.0, 0.0))
must_raise("Negative abandonment rate", lambda: M.erlang_a(2.0, 4.0, 1, -1.0))
must_raise("Network with overloaded station",
           lambda: M.evaluate(op_hr.with_changes(external_arrivals=(30.0, 0.0, 0.0))))


# =====================================================================
# IS3, D11: compound-Poisson demand (E3c), the stock rule for lumpy orders
# =====================================================================
section("IS3 D11: compound demand (E3c)",
        "Weekly demand = a Poisson number of order lines, each with a size drawn from the "
        "product's own order-size history. Exact pmf two ways (Panjer recursion, FFT), "
        "checked against textbook special cases and an independent Monte Carlo simulation.")
_rng = np.random.default_rng(20261204)
for lam_, tau_ in [(0.5, 0.8), (3.0, 0.9), (40.0, 0.95)]:
    f1 = np.array([0.0, 1.0])
    got, want = CP.quantile(lam_, f1, tau_), int(sp.poisson.ppf(tau_, lam_))
    check(f"L1 all sizes 1 -> Poisson quantile (lam={lam_}, tau={tau_})", got == want, f"{got} vs scipy {want}")
for r_, q_ in [(2.0, 0.6), (0.7, 0.9)]:
    m_ = 4000
    j_ = np.arange(m_ + 1, dtype=float)
    flog = np.zeros(m_ + 1); flog[1:] = -(q_ ** j_[1:]) / (j_[1:] * np.log(1 - q_)); flog /= flog.sum()
    lamlog = -r_ * np.log(1 - q_)
    pp = CP.pmf_panjer(lamlog, flog, 300)
    nb = sp.nbinom.pmf(np.arange(301), r_, 1 - q_)
    err = float(np.abs(pp - nb).max())
    check(f"L1 logarithmic sizes -> negative binomial (r={r_}, q={q_})", err < 1e-10, f"max |diff| {err:.1e}")
# a heavy-tailed size distribution shaped like the case company's order lines
_sizes = np.concatenate([_rng.choice([1, 2, 3, 4, 6, 8, 12, 24], 900, p=[.2, .15, .1, .2, .1, .05, .15, .05]),
                         _rng.choice([48, 72, 96, 144, 288, 600], 100)])
fh = CP.size_pmf(_sizes)
for lam_ in [0.3, 3.0, 30.0]:
    pf_ = CP.pmf_fft(lam_, fh)
    pp_ = CP.pmf_panjer(lam_, fh, pf_.size - 1)
    err = float(np.abs(pp_ - pf_).max())
    check(f"L2 Panjer vs FFT, heavy-tailed sizes (lam={lam_})", err < 1e-12, f"max |diff| {err:.1e}")
    mu_, var_ = CP.moments(lam_, fh); k_ = np.arange(pf_.size)
    em, ev = float((k_ * pf_).sum()), float((k_ * k_ * pf_).sum() - (k_ * pf_).sum() ** 2)
    check(f"L2 mean and variance = lam E[X], lam E[X^2] (lam={lam_})",
          abs(em / mu_ - 1) < 1e-9 and abs(ev / var_ - 1) < 1e-9, f"mean {em:.4f} vs {mu_:.4f}; var {ev:.2f} vs {var_:.2f}")
# Layer 3: independent simulation (shares no code with compound.py)
for lam_, tau_ in [(0.8, 0.8), (4.0, 0.9), (25.0, 0.95)]:
    S_ = CP.quantile(lam_, fh, tau_)
    exact = float(np.cumsum(CP.pmf_fft(lam_, fh))[S_])
    n_ = 400_000
    N_ = _rng.poisson(lam_, n_)
    draws = _rng.choice(_sizes, N_.sum())
    Dsim = np.bincount(np.repeat(np.arange(n_), N_), weights=draws, minlength=n_)
    mc = float((Dsim <= S_).mean()); se = np.sqrt(exact * (1 - exact) / n_)
    check(f"L3 P(D <= S) exact vs 400,000 simulated weeks (lam={lam_}, tau={tau_})", abs(mc - exact) < 4 * se,
          f"S={S_}: exact {exact:.4f}, simulated {mc:.4f} (4 se = {4*se:.4f})")
    if lam_ == 4.0:
        h_, p_ = 1.0, 4.0
        res = CP.newsvendor_compound(lam_, fh, p_, h_)
        grid = np.arange(max(0, res.S_star - 40), res.S_star + 41)
        cost = [h_ * np.clip(s - Dsim, 0, None).mean() + p_ * np.clip(Dsim - s, 0, None).mean() for s in grid]
        best = int(grid[int(np.argmin(cost))])
        gap = (cost[list(grid).index(res.S_star)] - min(cost)) / min(cost)
        check("L3 newsvendor S* vs brute-force search over simulated weeks (p=4, h=1)", gap < 0.005,
              f"formula S*={res.S_star}, brute force best {best}; cost gap {gap:.2%}")
must_raise("E3c: non-positive order-line rate", lambda: CP.quantile(0.0, fh, 0.9))
must_raise("E3c: size pmf with mass on 0 units", lambda: CP.pmf_fft(1.0, np.array([0.5, 0.5])))
must_raise("E3c: size pmf not summing to 1", lambda: CP.pmf_fft(1.0, np.array([0.0, 0.7, 0.2])))
must_raise("E3c: target outside (0, 1)", lambda: CP.quantile(2.0, fh, 1.0))


section("IS3 D13-D15: cost-based target and extra spread in line counts",
        "D15: negative-binomial line counts with Panjer (a, b) recursion as the independent check.")
for m_, phi_ in [(0.7, 1.8), (4.0, 3.0), (25.0, 1.4)]:
    pf_ = CP.pmf_nb_fft(m_, phi_, fh)
    pp_ = CP.pmf_nb_panjer(m_, phi_, fh, pf_.size - 1)
    err = float(np.abs(pf_ - pp_).max())
    check(f"L2 NB compound: FFT vs Panjer (a,b) (mean {m_}, phi {phi_})", err < 1e-12, f"max |diff| {err:.1e}")
    k_ = np.arange(pf_.size); ex = float((np.arange(fh.size) * fh).sum()); ex2 = float((np.arange(fh.size) ** 2 * fh).sum())
    v_true = m_ * ex2 + m_ * (phi_ - 1) * ex ** 2
    ev = float((k_ * k_ * pf_).sum() - (k_ * pf_).sum() ** 2)
    check(f"L2 NB compound variance = m E[X^2] + m (phi-1) E[X]^2 (mean {m_}, phi {phi_})", abs(ev / v_true - 1) < 1e-8, f"{ev:.2f} vs {v_true:.2f}")
f1_ = np.array([0.0, 1.0])
for m_, phi_ in [(3.0, 2.0), (12.0, 4.0)]:
    r_, q_ = m_ / (phi_ - 1), (phi_ - 1) / phi_
    got = CP.pmf_nb_fft(m_, phi_, f1_)[:200]; want = sp.nbinom.pmf(np.arange(200), r_, 1 - q_)
    check(f"L1 sizes all 1 -> negative binomial (mean {m_}, phi {phi_})", float(np.abs(got - want).max()) < 1e-12, "matches scipy nbinom")
check("L1 phi = 1 recovers Poisson compound", float(np.abs(CP.pmf_nb_fft(3.0, 1.0, fh) - CP.pmf_fft(3.0, fh)).max()) < 1e-15, "identical")
m_, phi_ = 4.0, 2.5
r_, q_ = m_ / (phi_ - 1), (phi_ - 1) / phi_
Nn = _rng.negative_binomial(r_, 1 - q_, 400_000)
Ds = np.bincount(np.repeat(np.arange(Nn.size), Nn), weights=_rng.choice(_sizes, Nn.sum()), minlength=Nn.size)
cdf_ = np.cumsum(CP.pmf_nb_fft(m_, phi_, fh)); S_ = int(np.searchsorted(cdf_, 0.95))
mc = float((Ds <= S_).mean()); se = np.sqrt(cdf_[S_] * (1 - cdf_[S_]) / Nn.size)
check("L3 NB compound P(D <= S) vs 400,000 simulated weeks", abs(mc - cdf_[S_]) < 4 * se, f"exact {cdf_[S_]:.4f}, simulated {mc:.4f}")
cr_ = CP.critical_ratio(10.0, 0.4, 0.25)
check("L1 D13 critical ratio = 0.4/(0.4 + 0.25 x 0.6 / 52)", abs(cr_ - 0.4 / (0.4 + 0.25 * 0.6 / 52)) < 1e-15, f"{cr_:.6f}")
must_raise("D15: phi below 1", lambda: CP.pmf_nb_fft(2.0, 0.5, fh))
must_raise("D13: margin outside (0, 1)", lambda: CP.critical_ratio(10.0, 1.2, 0.25))

section("C-017: batch (wave) arrivals",
        "Orders released in batches; batch index I = E[X^2]/E[X] measured from timestamps. "
        "Simulator: simulation/stress.py (no shared code with model/batch.py).")
import batch as BA
from stress import stress_line as _sl, StressStation as _SS
check("L1 batch index of fixed batches of 4 = 4", abs(BA.batch_index([4] * 50) - 4) < 1e-15, f"{BA.batch_index([4] * 50)}")
check("L1 batches from timestamps: [0,0,0,1,2,2] -> sizes 3,1,2", list(BA.batches_from_timestamps([0, 0, 0, 1, 2, 2])) == [3, 1, 2], "grouping")
for lam_, mu_, cv_ in [(4.0, 10.0, 1.0), (7.0, 10.0, 0.5)]:
    pk = M.mmc(lam_, mu_, 1, cv_).Wq
    check(f"L1 (B1) with I = 1 equals Pollaczek-Khinchine (rho {lam_/mu_:.1f}, cv {cv_})", abs(BA.mxg1_wq(lam_, mu_, cv_, 1.0) - pk) < 1e-12, f"{pk:.6f}")
for I_ in (2.0, 5.0):
    lam_, mu_, cv_ = 6.0, 10.0, 0.8
    C_ = M.erlang_c(1, lam_ / mu_)
    pt_, lo_, hi_ = BA.crew_batch_wq(lam_, mu_, 1, cv_, I_, C_)
    ex_ = BA.mxg1_wq(lam_, mu_, cv_, I_)
    check(f"L2 crew formula at one worker = exact (B1), I = {I_}", max(abs(pt_ - ex_), abs(lo_ - ex_), abs(hi_ - ex_)) < 1e-12, f"{pt_:.6f} vs {ex_:.6f}")
    e2_ = M.mmc(lam_, mu_, 1, cv_, math.sqrt(BA.batch_arrival_scv(I_, lam_ / mu_))).Wq
    check(f"L2 E2 with (B2) arrival SCV = exact (B1), I = {I_}", abs(e2_ - ex_) < 1e-12, f"{e2_:.6f}")
_opA = M.Operation(stations=(M.Station("a", 8.0, 3, 0.8), M.Station("b", 12.0, 2, 0.6)), external_arrivals=(20.0, 0.0), routing=((0, 1), (0, 0)))
_opB = M.Operation(stations=_opA.stations, external_arrivals=_opA.external_arrivals, routing=_opA.routing, arrival_batch_index=1.0)
check("L2 batch index 1 leaves the model unchanged", M.evaluate(_opA).profit_per_hour == M.evaluate(_opB).profit_per_hour, "identical")
_opC = M.Operation(stations=_opA.stations, external_arrivals=_opA.external_arrivals, routing=_opA.routing, arrival_batch_index=4.0)
check("L2 larger batches never shorten the first station's wait", M.evaluate(_opC).station_results[0].Wq > M.evaluate(_opA).station_results[0].Wq, "monotone")
for k_, (lam_, mu_, cv_, kind_, mean_) in enumerate([(6.0, 10.0, 1.0, "fixed", 3), (7.0, 10.0, 0.6, "geometric", 3)]):
    w_, _, first_ = _sl(lam_, [_SS("s", mu_, 1, cv_)], 1_000_000, 777 + k_, process="batch", batch_kind=kind_, batch_mean=mean_, return_raw=True)
    I_ = BA.batch_index(BA.batches_from_timestamps(first_))
    m_ = len(w_[0]) // BATCHES; bm_ = np.array([w_[0][i * m_:(i + 1) * m_].mean() for i in range(BATCHES)])
    est_ = D.Estimate(float(bm_.mean()), float(D.t975(BATCHES - 1) * bm_.std(ddof=1) / math.sqrt(BATCHES)))
    equiv_check(f"M^X/G/1 Wq, {kind_} batches mean {mean_}, cv {cv_} (C-017 B1)", BA.mxg1_wq(lam_, mu_, cv_, I_), est_)
w_, _, first_ = _sl(34.0, [_SS("s", 10.0, 4, 1.2)], 400_000, 790, process="batch", batch_kind="geometric", batch_mean=3, return_raw=True)
I_ = BA.batch_index(BA.batches_from_timestamps(first_)); C_ = M.erlang_c(4, 3.4)
pt_ = BA.crew_batch_wq(34.0, 10.0, 4, 1.2, I_, C_)[0]
m_ = len(w_[0]) // BATCHES; bm_ = np.array([w_[0][i * m_:(i + 1) * m_].mean() for i in range(BATCHES)])
approx_check("Crew of 4 with batch arrivals (C-017 crew approximation)", pt_, D.Estimate(float(bm_.mean()), float(D.t975(BATCHES - 1) * bm_.std(ddof=1) / math.sqrt(BATCHES))), 0.15, "held-out median 4.5%")
must_raise("C-017: batch SCV needs 0 < rho < 1", lambda: BA.batch_arrival_scv(3.0, 1.2))

section("C-018: the stress simulator, checked before it is used as truth",
        "simulation/stress.py builds the stress benchmark's companies. Each mechanic is checked against a known answer.")
from stress import stress_orders as _so, arrivals as _arr
w_, _, _ = _sl(24.0, [_SS("s", 10.0, 3, 1.0)], 3_000_000, 801, return_raw=True)
m_ = len(w_[0]) // BATCHES; bm_ = np.array([w_[0][i * m_:(i + 1) * m_].mean() for i in range(BATCHES)])
equiv_check("Stress simulator with nothing broken = Erlang C (M/M/3, rho 0.8)", M.mmc(24.0, 10.0, 3).Wq,
            D.Estimate(float(bm_.mean()), float(D.t975(BATCHES - 1) * bm_.std(ddof=1) / math.sqrt(BATCHES))))
_o = _so(20.0, [_SS("s", 30.0, 1)], 120_000, 802, process="batch", batch_kind="geometric", batch_mean=4.0)
_t = (_o["arrived_at"] - _o["arrived_at"].min()).dt.total_seconds().to_numpy() / 3600.0
_I = BA.batch_index(BA.batches_from_timestamps(_t))
check("Wave size measured from exported millisecond timestamps = theory (geometric mean 4: I = 2m - 1 = 7)", abs(_I / 7.0 - 1) < 0.03, f"{_I:.3f}")
_a = _arr(np.random.default_rng(803), 30.0, 300_000, "rush", rush_amp=0.4)
_rate = len(_a) / _a[-1]
_odd = np.mean(np.floor(_a) % 2 == 0)
check("Rush hours keep the daily average rate (30/hr within 1%)", abs(_rate / 30.0 - 1) < 0.01, f"{_rate:.2f}/hr")
check("Rush hours put 70% of orders in peak hours at amplitude 0.4", abs(_odd - 0.7) < 0.01, f"{_odd:.3f}")
_w0 = _sl(16.0, [_SS("s", 10.0, 2)], 200_000, 804)[0][0]
_w1 = _sl(16.0, [_SS("s", 10.0, 2)], 200_000, 804, p_absent=0.05)[0][0]
check("Absences lengthen the wait (same seed)", _w1 > _w0, f"{_w0*60:.2f} -> {_w1*60:.2f} min")
_lg = np.random.default_rng(805)
from stress import work_times as _wt
_x = _wt(_lg, 10.0, 0.8, 2_000_000, "lognormal")
check("Lognormal work times keep the stated mean and cv", abs(_x.mean() * 10 - 1) < 0.005 and abs(_x.std() / _x.mean() / 0.8 - 1) < 0.01, f"mean {_x.mean()*60:.3f} min, cv {_x.std()/_x.mean():.3f}")

section("C-019: the station after a wave station",
        "Pass on the wave stream's long-run dispersion I; blend 'smoothed' and 'intact' by the linking equation's weights.")
_C = M.erlang_c(3, 2.4); _lk = M.departure_scv(6.0, 0.9, 0.5, 4)
_wi = BA.crew_batch_wq(24.0, 10.0, 3, 0.9, 6.0, _C)[0]; _ws = _C / (30.0 - 24.0) * (_lk + 0.81) / 2
check("L1 idle wave station (rho_w = 0): next station gets the waves intact", abs(BA.after_wave_wq(24.0, 10.0, 3, 0.9, 6.0, _C, _lk, 0.0) - _wi) < 1e-15, f"{_wi:.6f}")
check("L1 saturated wave station (rho_w = 1): next station gets the smoothed stream", abs(BA.after_wave_wq(24.0, 10.0, 3, 0.9, 6.0, _C, _lk, 1.0) - _ws) < 1e-15, f"{_ws:.6f}")
_mid = BA.after_wave_wq(24.0, 10.0, 3, 0.9, 6.0, _C, _lk, 0.6)
check("L1 in between, the blend lies between the two mechanisms", min(_wi, _ws) <= _mid <= max(_wi, _ws), f"{_mid:.6f}")
_mk = lambda I: M.Operation(stations=(M.Station("w", 4.0, 30, 1.0), M.Station("n", 10.0, 3, 0.9), M.Station("t", 8.0, 4, 1.0)),
                            external_arrivals=(24.0, 0.0, 0.0), routing=((0, 1, 0), (0, 0, 1), (0, 0, 0)), arrival_batch_index=I)
_r1, _r6 = M.evaluate(_mk(1.0)).station_results, M.evaluate(_mk(6.0)).station_results
_cw = M.erlang_c(30, 6.0); _w0 = BA.crew_batch_wq(24.0, 4.0, 30, 1.0, 6.0, _cw)[0]
check("L2 wave station's own wait unchanged from C-017", abs(_r6[0].Wq - _w0) < 1e-12, f"{_w0*60:.4f} min")
check("L2 C-018 blow-up case (idle crew of 30): next-station wait stays bounded by the 'intact' mechanism",
      _r6[1].Wq <= BA.crew_batch_wq(24.0, 10.0, 3, 0.9, 6.0, M.erlang_c(3, 2.4))[0] * (1 + 1e-12), f"{_r6[1].Wq*60:.2f} min")
check("L2 batch index 1 still leaves a line unchanged", all(abs(a.Wq - b.Wq) < 1e-15 for a, b in zip(_r1, M.evaluate(M.Operation(stations=_mk(1.0).stations, external_arrivals=(24.0, 0.0, 0.0), routing=_mk(1.0).routing)).station_results)), "identical")
w_, _, first_ = _sl(24.0, [_SS("w", 4.0, 30, 1.0), _SS("n", 10.0, 3, 0.9), _SS("t", 8.0, 4, 1.0)], 600_000, 901, process="batch", batch_kind="fixed", batch_mean=6, return_raw=True)
_I = BA.batch_index(BA.batches_from_timestamps(first_)); _p = M.evaluate(_mk(_I)).station_results[1].Wq
m_ = len(w_[1]) // BATCHES; bm_ = np.array([w_[1][i * m_:(i + 1) * m_].mean() for i in range(BATCHES)])
approx_check("Next station after an idle wave crew of 30 (C-019; the old rule was off by orders of magnitude here)", _p,
             D.Estimate(float(bm_.mean()), float(D.t975(BATCHES - 1) * bm_.std(ddof=1) / math.sqrt(BATCHES))), 0.25, "held-out median 11.3% at the next station")

# =====================================================================
# Report + run record
# =====================================================================
# C-023 (filed as C-021 on its branch) Part A (Upgrade 2): measured outside-arrival variability
sys.path.insert(0, str(ROOT / "tests"))
import c021_upgrade2  # noqa: E402
c021_upgrade2.run(check, section, op_hr)
import c021_upgrade1  # noqa: E402
c021_upgrade1.run(check, section, op_hr)
import c026_leadtime  # noqa: E402
c026_leadtime.run(check, section, op_hr)
c026_leadtime.run_d17(check, section, op_hr)
import c028_calibration  # noqa: E402
c028_calibration.run(check, section, op_hr)

n_fail = len(FAILURES)
elapsed = time.time() - T0

try:
    git_rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             cwd=ROOT, capture_output=True, text=True,
                             timeout=10).stdout.strip() or "no-git"
except Exception:
    git_rev = "no-git"

now = datetime.now(timezone.utc)
header = [
    "# Verification Report",
    "",
    f"Generated by `tests/run_verification.py` on {now:%Y-%m-%d %H:%M UTC} "
    f"(code revision `{git_rev}`, {elapsed:.0f}s wall time). "
    f"**{N_CHECKS - n_fail} / {N_CHECKS} checks passed.**",
    "",
    "Verification layers: (0) the statistical tests themselves are validated "
    "against independent formulations and against data built to pass and to "
    "fail; (1) closed forms against textbook values, exactly; (2) every result "
    "against a second, algorithmically independent computation; (3) the model "
    "against a discrete-event simulation that shares no code with it — exact "
    "formulas judged by TOST equivalence at a pre-registered ±5% margin, "
    "approximations judged against stated tolerances and labeled as such. "
    "Unit invariance and guardrail behavior are enforced throughout. "
    "Methods: docs/SIMULATION_METHODS.md. Test choice: docs/STATS_STUDY.md. "
    "Changes: docs/CHANGELOG.md.",
]
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs" / "VERIFICATION_REPORT.md").write_text("\n".join(header + REPORT) + "\n")

(ROOT / "results").mkdir(exist_ok=True)
record = {
    "generated_utc": now.isoformat(timespec="seconds"),
    "code_revision": git_rev,
    "python": platform.python_version(),
    "platform": platform.platform(),
    "packages": {"numpy": np.__version__,
                 "scipy": __import__("scipy").__version__},
    "checks_total": N_CHECKS,
    "checks_failed": n_fail,
    "failures": FAILURES,
    "equivalence_margin_relative": EXACT_MARGIN,
    "alpha": ALPHA,
    "batch_means_batches": BATCHES,
    "wall_time_s": round(elapsed, 1),
}
(ROOT / "results" / f"run_record_{now:%Y%m%d_%H%M%S}.json").write_text(
    json.dumps(record, indent=2))

print(f"{N_CHECKS - n_fail}/{N_CHECKS} checks passed in {elapsed:.0f}s "
      f"(rev {git_rev})")
if FAILURES:
    print("FAILURES:")
    for f in FAILURES:
        print("  -", f)
    sys.exit(1)
