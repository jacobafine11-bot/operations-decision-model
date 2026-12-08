"""C-023 Part B engine checks (Upgrade 1), D1 to D4, run inside tests/run_verification.py."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
import compound as CP  # noqa: E402
import demand as DM  # noqa: E402
import opsmodel as M  # noqa: E402
from guardrails import ModelError  # noqa: E402


def run(check, section, base_op):
    section("C-023 Part B: Equation 8 for skewed demand (Upgrade 1)",
            "Same critical ratio p/(p+h); the distribution of D changes. Rules: docs/PREREGISTRATION_C021.md.")
    p_, h_ = 6.0, 1.5
    a = M.newsvendor_normal(500, 120, p_, h_); b = DM.newsvendor(DM.Normal(500, 120), p_, h_)
    check("D1 Normal family equals Equation 8 (newsvendor_normal)",
          max(abs(a.S_star - b.S_star), abs(a.expected_shortage - b.expected_shortage), abs(a.cost_per_cycle - b.cost_per_cycle)) < 1e-12,
          f"S* {b.S_star:.4f}, G {b.expected_shortage:.4f}")
    f = CP.size_pmf([1, 1, 2, 3, 3, 4, 6, 12, 12, 48, 120])
    a = CP.newsvendor_compound(9.0, f, p_, h_); b = DM.newsvendor(DM.CompoundNB(9.0, 1.0, tuple(f)), p_, h_)
    check("D1 CompoundNB at phi 1 equals compound.newsvendor_compound",
          a.S_star == b.S_star and abs(a.expected_shortage - b.expected_shortage) < 1e-12 and abs(a.cost_per_cycle - b.cost_per_cycle) < 1e-12,
          f"S* {b.S_star}, G {b.expected_shortage:.4f}")
    pm = CP.pmf_nb_fft(9.0, 2.5, f); S_ = int(np.searchsorted(np.cumsum(pm), p_ / (p_ + h_) - 1e-12))
    b = DM.newsvendor(DM.CompoundNB(9.0, 2.5, tuple(f)), p_, h_)
    check("D1 CompoundNB at phi 2.5 equals the pipeline's v3 stock level", b.S_star == S_, f"S* {b.S_star} vs {S_}")
    rng = np.random.default_rng(5)
    x = rng.negative_binomial(2, 0.05, 2000)
    e = DM.newsvendor(DM.Empirical(tuple(x)), 9.0, 1.0)     # CR 0.9 -> needs 100 periods
    Sd = int(np.sort(x)[int(math.ceil(0.9 * x.size)) - 1]); Gd = float(np.clip(x - e.S_star, 0, None).mean())
    check("D2 Empirical S* and G equal the direct computation", e.S_star == Sd and abs(e.expected_shortage - Gd) < 1e-12,
          f"S* {e.S_star} vs {Sd}; G {e.expected_shortage:.4f} vs {Gd:.4f}")
    try:
        DM.newsvendor(DM.Empirical(tuple(x[:52])), p_ * 30, h_); ok = False
    except ModelError:
        ok = True
    check("D2 Empirical refuses when n < 10/(1 - CR)", ok, "52 periods at CR 0.992")
    g = DM.GammaFit(40.0, 55.0); r = DM.newsvendor(g, p_, h_)
    draws = np.round(rng.gamma((40 / 55) ** 2, 55 ** 2 / 40, 200_000))
    sh = np.clip(draws - r.S_star, 0, None)
    check("D3 GammaFit mean within 1%", abs(r.mean / 40 - 1) < 0.01, f"{r.mean:.3f}")
    check("D3 GammaFit G within 4 SE of 200,000 simulated periods", abs(sh.mean() - r.expected_shortage) < 4 * sh.std() / math.sqrt(sh.size),
          f"{r.expected_shortage:.4f} vs {sh.mean():.4f} ± {sh.std()/math.sqrt(sh.size):.4f}")
    pr = base_op.products[0]
    a = M.evaluate(base_op); b = M.evaluate(base_op.with_changes(products=(M.Product(pr.name, pr.demand_mean, pr.demand_sd, pr.underage_cost, pr.overage_cost, demand=DM.Normal(pr.demand_mean, pr.demand_sd)),)))
    check("D4 evaluate(): demand=None and Normal family identical", a.profit_per_hour == b.profit_per_hour, f"{a.profit_per_hour:.6f}")
    dm = DM.CompoundNB(9.0, 2.5, tuple(f))
    c = M.evaluate(base_op.with_changes(products=(M.Product(pr.name, 0, 1, pr.underage_cost, pr.overage_cost, demand=dm),)))
    want = DM.newsvendor(dm, pr.underage_cost, pr.overage_cost).cost_per_cycle * pr.cycles_per_year / base_op.hours_per_year
    check("D4 evaluate(): CompoundNB cost enters Pi exactly", abs(c.inventory_cost_per_hour - want) < 1e-12, f"{want:.6f} $/hr")
