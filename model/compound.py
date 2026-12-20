"""
compound.py: E3c, the stock rule for lumpy demand (IS3, derivation D11).

Why: the year-1 audit of the case company showed that orders arrive close to independently
(within-hour dispersion 1.22) but the units on an order line have a long tail (median 4,
99th percentile 120, largest 19,152). A bell curve with the same mean and spread misplaces
the stock level for products like that. This module models one period's demand as

    D = X_1 + X_2 + ... + X_N,   N ~ Poisson(lam) order lines,   X_i iid sizes with pmf f

(a compound Poisson distribution) and computes its exact distribution two independent ways:

  * Panjer recursion (D11):  p_0 = exp(-lam (1 - f_0)),
        p_k = (lam / k) * sum_{j=1..k} j f_j p_{k-j}         for k >= 1
    from differentiating the probability generating function G_D(s) = exp(lam (G_X(s) - 1)):
    G_D'(s) = lam G_X'(s) G_D(s), then matching the coefficient of s^(k-1) on both sides.

  * FFT:  the pmf is the inverse transform of exp(lam (F - 1)), where F is the transform of f
    on a grid long enough that probability wrapping past its end is below 1e-12.

Mean and variance (exact, used as checks): E[D] = lam E[X],  Var[D] = lam E[X^2].

Nothing in model/opsmodel.py changes; E3 (normal newsvendor) stays available for comparison.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from guardrails import ModelError


def _check_inputs(lam: float, f: np.ndarray) -> np.ndarray:
    f = np.asarray(f, dtype=float)
    if not np.isfinite(lam) or lam <= 0:
        raise ModelError(f"order-line rate lam must be positive and finite, got {lam}")
    if f.ndim != 1 or f.size < 2:
        raise ModelError("size pmf must be a 1-D array f[0..m] with m >= 1")
    if (f < 0).any() or not np.isfinite(f).all():
        raise ModelError("size pmf has negative or non-finite entries")
    if abs(f.sum() - 1.0) > 1e-9:
        raise ModelError(f"size pmf must sum to 1, sums to {f.sum():.12f}")
    if f[0] > 0:
        raise ModelError("size pmf puts mass on 0 units; an order line has at least 1 unit")
    return f


def size_pmf(quantities) -> np.ndarray:
    """Empirical pmf of order-line sizes (positive integers) -> f[0..max]."""
    q = np.asarray(quantities)
    if q.size == 0:
        raise ModelError("no order lines to estimate a size distribution from")
    if (q <= 0).any() or not np.all(q == np.round(q)):
        raise ModelError("order-line sizes must be positive whole numbers")
    q = q.astype(np.int64)
    f = np.bincount(q).astype(float)
    return f / f.sum()


def moments(lam: float, f) -> tuple[float, float]:
    f = _check_inputs(lam, f)
    j = np.arange(f.size)
    return lam * float((j * f).sum()), lam * float((j * j * f).sum())


def pmf_panjer(lam: float, f, kmax: int) -> np.ndarray:
    """Exact pmf p[0..kmax] by the Panjer recursion (D11)."""
    f = _check_inputs(lam, f)
    if kmax < 0:
        raise ModelError("kmax must be >= 0")
    p = np.zeros(kmax + 1)
    p[0] = np.exp(-lam * (1.0 - f[0]))
    if p[0] == 0.0:
        raise ModelError("lam too large for direct recursion (p_0 underflows); use pmf_fft")
    jf = np.arange(f.size) * f
    m = f.size - 1
    for k in range(1, kmax + 1):
        js = np.arange(1, min(k, m) + 1)
        p[k] = lam / k * float((jf[js] * p[k - js]).sum())
    return p


def _grid_length(lam: float, f: np.ndarray) -> int:
    mean, var = moments(lam, f)
    # Generous: far past the mean, plus the largest single line, rounded up to a power of 2.
    need = mean + 40.0 * np.sqrt(var) + 4 * (f.size - 1) + 64
    return int(2 ** np.ceil(np.log2(need)))


def pmf_fft(lam: float, f, L: int | None = None) -> np.ndarray:
    """pmf p[0..L-1] via FFT of exp(lam (F - 1)). Doubles L until wrap-around error < 1e-12."""
    f = _check_inputs(lam, f)
    L = L or _grid_length(lam, f)
    for _ in range(8):
        if L < f.size:
            L = int(2 ** np.ceil(np.log2(f.size + 1)))
        g = np.zeros(L)
        g[: f.size] = f
        p = np.fft.irfft(np.exp(lam * (np.fft.rfft(g) - 1.0)), n=L)
        p = np.clip(p, 0.0, None)
        tail = p[int(0.9 * L):].sum()  # mass that would sit near the end if wrapping occurred
        if tail < 1e-12:
            return p
        L *= 2
    raise ModelError("FFT grid could not be made long enough (demand too spread out)")


def quantile(lam: float, f, tau: float) -> int:
    """Smallest S with P(D <= S) >= tau: the order-up-to level for a no-stockout target tau."""
    if not 0.0 < tau < 1.0:
        raise ModelError(f"target tau must be strictly between 0 and 1, got {tau}")
    p = pmf_fft(lam, f)
    return int(np.searchsorted(np.cumsum(p), tau - 1e-12))


@dataclass(frozen=True)
class CompoundInventoryResult:
    S_star: int
    critical_ratio: float
    prob_no_stockout: float
    expected_shortage: float
    expected_excess: float
    cost_per_cycle: float
    fill_rate: float


def newsvendor_compound(lam: float, f, underage_cost: float, overage_cost: float,
                        S: int | None = None) -> CompoundInventoryResult:
    """Newsvendor for compound Poisson demand, computed exactly on the integer grid.
    Optimal S* = smallest S with P(D <= S) >= p/(p+h) (critical ratio), as in D5,
    but with the true distribution of D instead of a bell curve."""
    if underage_cost <= 0 or overage_cost <= 0:
        raise ModelError("costs must be positive")
    p = pmf_fft(lam, f)
    cdf = np.cumsum(p)
    cr = underage_cost / (underage_cost + overage_cost)
    if S is None:
        S = int(np.searchsorted(cdf, cr - 1e-12))
    k = np.arange(p.size)
    mean = float((k * p).sum())
    shortage = float((np.clip(k - S, 0, None) * p).sum())
    excess = S - mean + shortage
    return CompoundInventoryResult(
        S_star=int(S), critical_ratio=cr, prob_no_stockout=float(cdf[min(S, cdf.size - 1)]),
        expected_shortage=shortage, expected_excess=excess,
        cost_per_cycle=overage_cost * excess + underage_cost * shortage,
        fill_rate=1.0 - shortage / mean if mean > 0 else 1.0)


# ---------------------------------------------------------------------------------------------
# D15: line counts with extra spread (negative binomial), sizes as before.
# N ~ NegBin with mean m and variance-to-mean ratio phi > 1:  G_N(s) = (1 - (phi - 1)(s - 1))^(-m/(phi - 1)).
# phi -> 1 recovers Poisson. D = X_1 + ... + X_N has G_D(s) = G_N(G_X(s)); computed by FFT.
# Independent check: Panjer's (a, b) recursion for the negative binomial, a = q, b = (r - 1) q,
# with r = m / (phi - 1), q = (phi - 1) / phi, p_0 = (1 - q (1 - f_0)) ^ -r ... see pmf_nb_panjer.
# ---------------------------------------------------------------------------------------------

def pmf_nb_fft(mean_lines: float, phi: float, f, L: int | None = None) -> np.ndarray:
    f = _check_inputs(mean_lines, f)
    if not np.isfinite(phi) or phi < 1:
        raise ModelError(f"dispersion phi must be >= 1, got {phi}")
    if phi - 1 < 1e-9:
        return pmf_fft(mean_lines, f, L)
    r = mean_lines / (phi - 1)
    mean = mean_lines * float((np.arange(f.size) * f).sum())
    var_x = float((np.arange(f.size) ** 2 * f).sum())
    var = mean_lines * var_x + mean_lines * (phi - 1) * float((np.arange(f.size) * f).sum()) ** 2
    L = L or int(2 ** np.ceil(np.log2(mean + 40 * np.sqrt(var) + 4 * f.size + 64)))
    for _ in range(14):                      # very spread-out demand (large phi) has a slowly decaying tail
        if L < f.size:
            L = int(2 ** np.ceil(np.log2(f.size + 1)))
        if L > 2 ** 24:
            break
        g = np.zeros(L); g[: f.size] = f
        Fx = np.fft.rfft(g)
        # pgf (1 - (phi-1)(F-1))^(-r) via exp(-r log1p(.)): stable when phi is barely above 1 and r is huge
        p = np.fft.irfft(np.exp(-r * np.log1p(-(phi - 1.0) * (Fx - 1.0))), n=L)
        noise = float(-p[p < 0].sum())          # negative values can only be rounding error: the grid's noise floor
        p = np.clip(p, 0.0, None)
        if p[int(0.9 * L):].sum() < 1e-12 + 10 * noise:
            return p
        L *= 2
    raise ModelError("FFT grid could not be made long enough")


def pmf_nb_panjer(mean_lines: float, phi: float, f, kmax: int) -> np.ndarray:
    """Independent computation: Panjer (a, b, 0) recursion for negative-binomial counts.
    a = q, b = (r - 1) q, with q = (phi - 1) / phi, r = mean / (phi - 1); f_0 = 0 so p_0 = (1 - q)^r."""
    f = _check_inputs(mean_lines, f)
    if phi <= 1:
        raise ModelError("pmf_nb_panjer needs phi > 1")
    q, r = (phi - 1) / phi, mean_lines / (phi - 1)
    a, b = q, (r - 1) * q
    p = np.zeros(kmax + 1); p[0] = (1 - q) ** r
    m = f.size - 1
    for k in range(1, kmax + 1):
        js = np.arange(1, min(k, m) + 1)
        p[k] = float(((a + b * js / k) * f[js] * p[k - js]).sum())
    return p


def critical_ratio(price: float, margin: float, hold_rate_per_year: float, periods_per_year: float = 52.0) -> float:
    """D13: p / (p + h), p = margin x price (lost margin per unit short),
    h = hold_rate x unit cost / periods (unit cost = (1 - margin) x price)."""
    if not (0 < margin < 1) or hold_rate_per_year <= 0 or price <= 0:
        raise ModelError("need 0 < margin < 1, positive holding rate and price")
    p = margin * price; h = hold_rate_per_year * (1 - margin) * price / periods_per_year
    return p / (p + h)
