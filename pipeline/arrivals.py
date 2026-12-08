"""
arrivals.py: C-023 (filed as C-021), Upgrade 2. Measure the variability of OUTSIDE arrivals, Ca,1^2, from real timestamps.

Why: Equation 4 started every line at Ca,1 = 1 (Poisson). On a real order log the naive number is useless:
Year 1 of the case company gives SCV 58.9 if overnight and weekend gaps are included, 1.62 with same-day gaps
only, and about 1.1 once the time-of-day rate curve is removed. Only the last one measures clumping; the rest
is closures and the daily curve, which the model handles separately (rates by regime or hourly slot).
Counting the curve twice would overstate waits.

Method (pre-registered in docs/PREREGISTRATION_C021.md, Part A):
  1. gaps only between consecutive arrivals on the same calendar day;
  2. minute-rounded timestamps get uniform jitter inside their tick (fixed seed), so ties are not zero gaps;
  3. rate curve lambda(month, weekday, hour) = arrivals in the cell / calendar days with that month and weekday;
     each gap is rescaled to operational time by integrating the piecewise-constant rate exactly
     (time-rescaling: a nonhomogeneous Poisson stream becomes unit-rate Poisson, SCV 1);
  4. Ca,1^2 = variance / mean^2 of the rescaled gaps; 90% interval from 400 bootstrap resamples of whole days.
References: Brown et al. (2005), JASA 100(469); Kim and Whitt (2014), MSOM 16(3).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ArrivalSCV:
    scv: float                 # Ca,1^2 after removing closures and the rate curve (the model input)
    lo: float                  # 90% interval (bootstrap over days)
    hi: float
    raw_same_day_scv: float    # same-day gaps, no rescaling (contains the daily curve)
    naive_scv: float           # every gap, nights and weekends included (do not use)
    n_gaps: int
    n_days: int
    mean_rescaled_gap: float   # should be close to 1 (check on the rate curve)
    method: str


def _scv(x: np.ndarray) -> float:
    x = np.asarray(x, float)
    return float(x.var() / x.mean() ** 2)


def _jitter(t: pd.Series, tick_seconds: float | None, rng) -> pd.Series:
    if not tick_seconds:
        return t
    return t + pd.to_timedelta(rng.random(len(t)) * tick_seconds, unit="s")


def _cell_keys(s: pd.Series, cells: str) -> list:
    ym = s.dt.to_period("M").astype(str)
    if cells == "month":
        return list(ym)
    return list(zip(ym, s.dt.dayofweek))


def _cumulative_rate(t: pd.Series, cells: str = "month_weekday") -> np.ndarray:
    """Integrated rate from the start of each arrival's day to the arrival, in expected arrivals.
    cells: 'month_weekday' (pre-registered), 'month' (weekdays pooled; amendment A, see C-023) or
    'month_weekday_month' (amendment B: month x hour curve times a weekday level factor)."""
    hr = t.dt.hour.values
    day = t.dt.normalize()
    days = pd.Series(pd.date_range(day.min(), day.max(), freq="D"))
    base = "month" if cells in ("month", "month_weekday_month") else "month_weekday"
    key = _cell_keys(t, base)
    nd = pd.Series(1, index=_cell_keys(days, base)).groupby(level=0).sum()
    cnt = pd.Series(1, index=pd.MultiIndex.from_arrays([pd.Index(key, tupleize_cols=False), hr])).groupby(level=[0, 1]).sum()
    R = {}
    for (k, h), c in cnt.items():
        R.setdefault(k, np.zeros(24))[h] = c / nd[k]
    scale = np.ones(len(t))
    if cells == "month_weekday_month":
        # weekday level factor within each month: arrivals per (month, weekday) day / arrivals per month day
        ym = t.dt.to_period("M").astype(str).values; dw = t.dt.dayofweek.values
        per_mw = pd.Series(1, index=pd.MultiIndex.from_arrays([ym, dw])).groupby(level=[0, 1]).sum()
        dmw = pd.Series(1, index=pd.MultiIndex.from_arrays([days.dt.to_period("M").astype(str), days.dt.dayofweek])).groupby(level=[0, 1]).sum()
        per_m = pd.Series(1, index=ym).groupby(level=0).sum() / pd.Series(1, index=days.dt.to_period("M").astype(str)).groupby(level=0).sum()
        f = {(m, d): (per_mw[(m, d)] / dmw[(m, d)]) / per_m[m] for (m, d) in per_mw.index}
        scale = np.array([f[(m, d)] for m, d in zip(ym, dw)])
    frac = (t.dt.minute.values * 60 + t.dt.second.values + t.dt.microsecond.values / 1e6) / 3600.0
    out = np.empty(len(t))
    cache = {k: np.concatenate([[0.0], np.cumsum(r)]) for k, r in R.items()}
    for i, (k, h, f_) in enumerate(zip(key, hr, frac)):
        out[i] = (cache[k][h] + R[k][h] * f_) * scale[i]
    return out


def measure_arrival_scv(timestamps, tick_seconds: float | None = 60.0, n_boot: int = 400,
                        level: float = 0.90, seed: int = 0, cells: str = "month_weekday_month") -> ArrivalSCV:
    """timestamps: arrival times of outside orders (one per order). tick_seconds: recording resolution
    (60 for minute stamps; None if exact). Returns Ca,1^2 for Equation 4 with its interval."""
    rng = np.random.default_rng(seed)
    t = pd.Series(pd.to_datetime(pd.Series(timestamps)).values).sort_values(ignore_index=True)
    if len(t) < 50:
        raise ValueError("need at least 50 arrivals to measure arrival variability")
    naive = _scv(t.diff().dt.total_seconds().dropna().values)
    t = _jitter(t, tick_seconds, rng).sort_values(ignore_index=True)
    day = t.dt.normalize()
    same = day.eq(day.shift()).values
    raw = t.diff().dt.total_seconds().values[same]
    C = _cumulative_rate(t, cells)
    g = np.diff(C)[same[1:]]
    keep = g > 0
    g = g[keep]
    dkey = day.values[1:][same[1:]][keep]
    # bootstrap whole days
    codes, uniq = pd.factorize(dkey)
    s1 = np.bincount(codes, g); s2 = np.bincount(codes, g * g); n = np.bincount(codes).astype(float)
    k = len(uniq)
    idx = rng.integers(0, k, size=(n_boot, k))
    S1, S2, N = s1[idx].sum(1), s2[idx].sum(1), n[idx].sum(1)
    m = S1 / N
    boot = (S2 / N - m * m) / (m * m)
    a = (1 - level) / 2
    return ArrivalSCV(scv=_scv(g), lo=float(np.quantile(boot, a)), hi=float(np.quantile(boot, 1 - a)),
                      raw_same_day_scv=_scv(raw), naive_scv=naive, n_gaps=int(g.size), n_days=int(k),
                      mean_rescaled_gap=float(g.mean()), method=f"same-day gaps, tick jitter, rate-rescaled ({cells} x hour)")


# ------------------------------------------------------------------ synthetic data for check A1

def synthetic_arrivals(scv: float, days: int = 364, seed: int = 0, per_day: float = 64.0,
                       weekday_factor=None) -> pd.Series:
    """Gamma-renewal arrivals in operational time with the given SCV, mapped back to clock time through a
    daily curve shaped like the case company's (07:00 to 20:00, midday peak), a seasonal factor peaking in
    November, six open days a week (Saturday closed), recorded to the minute."""
    rng = np.random.default_rng(seed)
    shape = np.zeros(24)
    shape[7:20] = [0.3, 0.7, 1.1, 1.4, 1.6, 1.7, 1.5, 1.3, 1.1, 0.8, 0.5, 0.3, 0.2]
    shape /= shape.sum()
    start = pd.Timestamp("2009-12-01")
    out = []
    k = 1.0 / scv
    for d in range(days):
        day = start + pd.Timedelta(days=d)
        if day.dayofweek == 5:
            continue
        season = 1.0 + 0.8 * np.exp(-((day.month - 11) % 12) ** 2 / 4.0)
        wf = 1.0 if weekday_factor is None else weekday_factor[day.dayofweek]
        lam_h = per_day * season * wf * shape       # expected arrivals in each clock hour
        cum = np.concatenate([[0.0], np.cumsum(lam_h)])
        total = cum[-1]
        # renewal points in operational time [0, total); first point from the equilibrium excess
        pts, x = [], rng.gamma(k, 1.0 / k) * rng.random()
        while x < total:
            pts.append(x); x += rng.gamma(k, 1.0 / k)
        pts = np.array(pts)
        h = np.searchsorted(cum, pts, side="right") - 1
        hours = h + (pts - cum[h]) / np.where(lam_h[h] > 0, lam_h[h], 1.0)
        out.append(day + pd.to_timedelta(hours, unit="h"))
    t = pd.Series(np.concatenate([o.values for o in out]))
    return t.dt.floor("min")
