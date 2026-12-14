"""
demand.py: C-023 (filed as C-021), Upgrade 1. Equation 8 for skewed and lumpy demand.

Equation 8 as written, S* = D + sigma Phi^-1(p/(p+h)), assumes a bell curve. Wholesale demand per product is
right-skewed and lumpy (Year 1: median weekly skewness 2.78; 1,589 of 3,070 products "lumpy"). Every family
below keeps the same critical-ratio logic,

    S* = smallest S with F(S) >= p / (p + h),    G(S) = E[(D - S)^+] = sum_k (k - S)^+ P(D = k),

which is exact for any discrete distribution, so only the distribution of D changes.

Families (rules fixed in docs/PREREGISTRATION_C021.md, Part B):
  Normal      Equation 8 as written (delegates to opsmodel.newsvendor_normal).
  CompoundNB  D = X_1 + ... + X_N, N negative binomial (phi = 1: Poisson), X from the product's real line sizes
              (delegates to compound.py; derivations D11, D15). Resamples at the order-line level, where a
              product has hundreds of observations, instead of the weekly level, where it has 12 to 52.
  Empirical   the sample of period totals itself; refuses unless n >= 10 / (1 - CR), because a quantile
              beyond the data cannot be read from it (about 1,400 periods at CR 0.993).
  GammaFit    gamma by moments, on integers: P(D = k) = F(k + 1/2) - F(k - 1/2). For thin history.

Bulk orders: split_bulk() flags lines above the product's 99th percentile of earlier line sizes (>= 100 lines).
Treatment "split" stocks for the rest and fills bulk lines by special order. Deleting bulk lines from
history without that policy would understate stock: those orders still arrive.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats as sp

try:
    from . import compound as CP
    from .guardrails import ModelError
except ImportError:  # pragma: no cover
    import compound as CP  # type: ignore
    from guardrails import ModelError  # type: ignore


@dataclass(frozen=True)
class StockResult:
    family: str
    S_star: float
    critical_ratio: float
    prob_no_stockout: float    # F(S*): predicted coverage
    expected_shortage: float   # G
    expected_excess: float
    cost_per_cycle: float
    fill_rate: float
    mean: float


class DemandModel:
    family = "abstract"

    def pmf(self) -> np.ndarray:  # pragma: no cover
        raise NotImplementedError

    def describe(self) -> dict:  # pragma: no cover
        raise NotImplementedError

    def min_periods(self, cr: float) -> int:
        return 0


@dataclass(frozen=True)
class Normal(DemandModel):
    mean: float
    sd: float
    family = "normal"

    def describe(self):
        return {"family": self.family, "mean": self.mean, "sd": self.sd}


@dataclass(frozen=True)
class CompoundNB(DemandModel):
    lines_per_period: float
    phi: float
    size_pmf: tuple            # f[0..m], f[0] = 0
    family = "compound_nb"

    def pmf(self):
        return CP.pmf_nb_fft(self.lines_per_period, max(1.0, self.phi), np.asarray(self.size_pmf))

    def describe(self):
        f = np.asarray(self.size_pmf); j = np.arange(f.size)
        return {"family": self.family, "lines_per_period": self.lines_per_period, "phi": self.phi,
                "mean_line_size": float((j * f).sum()), "largest_line": int(f.size - 1)}


@dataclass(frozen=True)
class Empirical(DemandModel):
    periods: tuple
    family = "empirical"

    def min_periods(self, cr):
        return int(math.ceil(10.0 / (1.0 - cr)))

    def pmf(self):
        x = np.asarray(self.periods, float)
        if (x < 0).any() or not np.allclose(x, np.round(x)):
            raise ModelError("empirical demand must be whole, non-negative units")
        f = np.bincount(np.round(x).astype(int)).astype(float)
        return f / f.sum()

    def describe(self):
        return {"family": self.family, "n": len(self.periods)}


@dataclass(frozen=True)
class GammaFit(DemandModel):
    mean: float
    sd: float
    family = "gamma"

    def pmf(self):
        if self.mean <= 0:
            return np.array([1.0])
        if self.sd <= 0:
            k = int(round(self.mean)); p = np.zeros(k + 1); p[k] = 1.0
            return p
        shape = (self.mean / self.sd) ** 2
        scale = self.sd ** 2 / self.mean
        K = int(math.ceil(self.mean + 40 * self.sd)) + 2
        edges = np.arange(K + 1) + 0.5
        cdf = sp.gamma.cdf(edges, shape, scale=scale)
        p = np.diff(np.concatenate([[0.0], cdf]))
        p[-1] += 1.0 - p.sum()                     # tail beyond 40 sd folded into the last point
        return np.clip(p, 0.0, None)

    def describe(self):
        return {"family": self.family, "mean": self.mean, "sd": self.sd}


def _discrete(pm: np.ndarray, cr: float, p: float, h: float, S, family: str) -> StockResult:
    cdf = np.cumsum(pm)
    if S is None:
        S = int(np.searchsorted(cdf, cr - 1e-12))
    k = np.arange(pm.size)
    mean = float((k * pm).sum())
    short = float((np.clip(k - S, 0, None) * pm).sum())
    excess = S - mean + short
    return StockResult(family, int(S), cr, float(cdf[min(int(S), cdf.size - 1)]), short, excess,
                       h * excess + p * short, 1.0 - short / mean if mean > 0 else 1.0, mean)


def newsvendor(dm: DemandModel, underage_cost: float, overage_cost: float, S=None) -> StockResult:
    """Equation 8 for any demand family: same critical ratio, true distribution of D."""
    if underage_cost <= 0 or overage_cost <= 0:
        raise ModelError("costs must be positive")
    cr = underage_cost / (underage_cost + overage_cost)
    if isinstance(dm, Normal):
        import opsmodel as M
        r = M.newsvendor_normal(dm.mean, dm.sd, underage_cost, overage_cost, S)
        return StockResult("normal", r.S_star, cr, float(sp.norm.cdf((r.S_star - dm.mean) / dm.sd)),
                           r.expected_shortage, r.expected_excess, r.cost_per_cycle, r.fill_rate, dm.mean)
    need = dm.min_periods(cr)
    if need and len(dm.periods) < need:
        raise ModelError(f"empirical quantile at CR {cr:.4f} needs at least {need} periods, has {len(dm.periods)}")
    return _discrete(dm.pmf(), cr, underage_cost, overage_cost, S, dm.family)


# ------------------------------------------------------------------ selection rule and bulk flag (pre-registered)

def split_bulk(line_history, min_lines: int = 100, q: float = 0.99):
    """Returns (threshold T or None, share of lines <= T). T = q-quantile of earlier line sizes."""
    x = np.asarray(line_history)
    if x.size < min_lines:
        return None, 1.0
    T = float(np.quantile(x, q))
    return T, float((x <= T).mean())


def choose_demand_model(line_history, window_line_counts, period_totals, cr: float, bulk: str = "keep"):
    """Pre-registered selection rule. Returns (model, reason) or raises ModelError with a flag.
    bulk: 'keep' (all lines) or 'split' (lines above the bulk threshold go to special orders)."""
    lh = np.asarray(line_history, dtype=float)
    lw = np.asarray(window_line_counts, dtype=float)
    tot = np.asarray(period_totals, dtype=float)
    if lh.size >= 20 and lw.mean() > 0:
        phi = max(1.0, float(lw.var(ddof=1) / lw.mean())) if lw.size > 1 else 1.0
        rate, sizes = float(lw.mean()), lh
        if bulk == "split":
            T, share = split_bulk(lh)
            if T is not None:
                sizes, rate = lh[lh <= T], rate * share
        return CompoundNB(rate, phi, tuple(CP.size_pmf(sizes.astype(int)))), "compound (>= 20 lines)"
    if tot.size >= math.ceil(10.0 / (1.0 - cr)):
        return Empirical(tuple(tot)), "empirical (enough periods for the quantile)"
    if (tot > 0).sum() >= 4:
        return GammaFit(float(tot.mean()), float(tot.std(ddof=1))), "gamma (thin history)"
    raise ModelError("too little history to set a stock level by rule; set it by judgment (flagged)")


# ------------------------------------------------------------------ D16: supplier lead times (C-026)

@dataclass(frozen=True)
class Tabulated(DemandModel):
    """A demand distribution given directly as a pmf (used for k-fold sums of empirical demand)."""
    probs: tuple
    family = "tabulated"

    def pmf(self):
        return np.asarray(self.probs, float)

    def describe(self):
        pm = np.asarray(self.probs); j = np.arange(pm.size)
        return {"family": self.family, "mean": float((j * pm).sum())}


def over_interval(dm: DemandModel, k: int) -> DemandModel:
    """Demand over k independent periods (D16). Exact for compound Poisson / negative binomial with a common phi,
    empirical (k-fold convolution) and normal; moment-matched for gamma."""
    if k < 1 or int(k) != k:
        raise ModelError("the protection interval must be a whole number of periods, at least 1")
    k = int(k)
    if k == 1:
        return dm
    if isinstance(dm, CompoundNB):
        return CompoundNB(dm.lines_per_period * k, dm.phi, dm.size_pmf)
    if isinstance(dm, Normal):
        return Normal(dm.mean * k, dm.sd * math.sqrt(k))
    if isinstance(dm, GammaFit):
        return GammaFit(dm.mean * k, dm.sd * math.sqrt(k))
    pm = np.asarray(dm.pmf(), float); out = np.array([1.0])
    for _ in range(k):
        out = np.convolve(out, pm)
    return Tabulated(tuple(out))


def reorder_level(dm: DemandModel, review_periods: int, lead_periods: int, underage_cost: float,
                  holding_cost_per_period: float) -> StockResult:
    """D16: order-up-to level S for an (R, S) policy with lead time L. Covers demand over R + L periods at the target
    p / (p + R h). R = 1, L = 0 is exactly D13."""
    if review_periods < 1 or lead_periods < 0:
        raise ModelError("review period must be at least 1 and lead time at least 0")
    return newsvendor(over_interval(dm, review_periods + lead_periods), underage_cost,
                      review_periods * holding_cost_per_period)


def _pmf_of(dm: DemandModel) -> np.ndarray:
    """Whole-unit pmf of any demand model (normal is discretised at half-unit edges, negative mass folded into 0)."""
    if isinstance(dm, Normal):
        if dm.sd <= 0:
            k = max(int(round(dm.mean)), 0); p = np.zeros(k + 1); p[k] = 1.0
            return p
        K = int(math.ceil(dm.mean + 40 * dm.sd)) + 2
        cdf = sp.norm.cdf((np.arange(K + 1) + 0.5 - dm.mean) / dm.sd)
        p = np.diff(np.concatenate([[0.0], cdf])); p[-1] += 1.0 - p.sum()
        return np.clip(p, 0.0, None)
    return np.asarray(dm.pmf(), float)


def reorder_level_random_lead(dm: DemandModel, review_periods: int, lead_pmf: dict, underage_cost: float,
                              holding_cost_per_period: float) -> StockResult:
    """D17: order-up-to level when the supplier lead time is itself random, L ~ lead_pmf {L: P(L)}.
    Demand over the protection interval is the mixture  P(D <= s) = sum_L P(L) P(D_{R+L} <= s)  (Hadley-Whitin
    style, lead time independent of demand). A one-point lead_pmf is exactly D16."""
    if review_periods < 1 or not lead_pmf:
        raise ModelError("review period must be at least 1 and the lead-time distribution non-empty")
    w = {int(L): float(q) for L, q in lead_pmf.items() if q > 0}
    if min(w) < 0 or abs(sum(w.values()) - 1.0) > 1e-9:
        raise ModelError("lead-time probabilities must be on whole periods >= 0 and sum to 1")
    parts = [(q, _pmf_of(over_interval(dm, review_periods + L))) for L, q in w.items()]
    n = max(p.size for _, p in parts); mix = np.zeros(n)
    for q, p in parts:
        mix[:p.size] += q * p
    cr = underage_cost / (underage_cost + review_periods * holding_cost_per_period)
    return _discrete(mix, cr, underage_cost, review_periods * holding_cost_per_period, None, "lead_mixture")
