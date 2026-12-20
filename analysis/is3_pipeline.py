"""is3_pipeline.py: the IS3 inventory pipeline in one place, so the lookalike rehearsal, the real
company and the year-2 backtest run identical code.

Steps for every product-week: features from the 12-week window -> F2 LightGBM forecast (retrained every
4 weeks on finished weeks only) -> line rate scaled by the forecast -> size distribution -> line-count
spread -> stock level at the target. Variants:
  old : normal rule (E3) at tau 0.90 from the window's weekly totals
  v1  : D13 (target = critical ratio), sizes from the window, Poisson counts
  v2  : D13 + D14 (sizes from the product's full history before the week)
  v3  : D13 + D14 + D15 (negative-binomial counts if the window's line counts are overdispersed)
  v3AB: v3 + forecast error in the spread + track-record calibration (C-028, optional calibrated mode)
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
import compound as CP  # noqa: E402
import lightgbm as lgb  # noqa: E402

WIN, SEED = 12, 20261204
FEAT = ["lag1", "lag2", "lag3", "lag4", "m4", "m12", "lines_wk", "size_mean", "size_med", "zero_share", "price", "r", "c_last"]


def features(U, Lc, lines, price, start, end):
    """Rows for every eligible product-week i in [start, end). price: (P, W) mean price per week or (P,) fixed."""
    C = U.sum(0); rows = []
    P, W = U.shape
    for i in range(WIN, end):
        r_i = C[i - 4:i].mean() / C[i - WIN:i].mean()
        for p in range(P):
            lw = Lc[p, i - WIN:i]
            if i < start or lw.sum() < 6 or (U[p, i - WIN:i] > 0).sum() < 4:
                continue
            qs = [q for j in range(i - WIN, i) for q in lines.get((p, j), [])]
            qh = [q for j in range(0, i) for q in lines.get((p, j), [])]
            u = U[p, i - WIN:i]
            pr = price[p] if np.ndim(price) == 1 else float(np.nanmean(price[p, i - WIN:i]))
            rows.append({"p": p, "i": i, "y": U[p, i], "F0": u.mean(), "sd": u.std(ddof=1), "lag1": U[p, i - 1], "lag2": U[p, i - 2],
                         "lag3": U[p, i - 3], "lag4": U[p, i - 4], "m4": U[p, i - 4:i].mean(), "m12": u.mean(), "lines_wk": lw.sum() / WIN,
                         "size_mean": float(np.mean(qs)), "size_med": float(np.median(qs)), "zero_share": float((u == 0).mean()), "price": pr,
                         "r": r_i, "c_last": C[i - 1], "lam": lw.sum() / WIN, "phi": float(lw.var(ddof=1) / lw.mean()) if lw.mean() > 0 else 1.0,
                         "qs": qs, "qh": qh})
    return pd.DataFrame(rows)


def add_f2(D, first_week, train_rows=None):
    """Rolling LightGBM: model for weeks [k0, k0+4) trained on rows with i < k0 (finished weeks).
    train_rows: extra earlier rows (e.g. year 1) available as training data."""
    D = D.copy(); D["F2"] = np.nan
    pool = D if train_rows is None else pd.concat([train_rows, D], ignore_index=True)
    for k0 in range(first_week, int(D.i.max()) + 1, 4):
        tr = pool[pool.i < k0]
        if tr.i.nunique() < 8:
            continue
        m = lgb.LGBMRegressor(objective="tweedie", tweedie_variance_power=1.3, n_estimators=300, learning_rate=0.05, num_leaves=31,
                              min_child_samples=50, random_state=SEED, verbose=-1, deterministic=True, force_row_wise=True)
        m.fit(tr[FEAT], tr.y)
        sel = (D.i >= k0) & (D.i < k0 + 4)
        if sel.any():
            D.loc[sel, "F2"] = m.predict(D.loc[sel, FEAT])
    return D


def forecast_error_kappa(n, m, phi):
    """C-028 Fix A: pooled squared relative error of the line-rate forecast, net of the count noise already in phi.
    n, m, phi: arrays over finished product-weeks (observed line counts, forecast line means, window dispersions)."""
    n, m, phi = (np.asarray(x, float) for x in (n, m, phi))
    den = float((m * m).sum())
    return max(0.0, float(((n - m) ** 2 - phi * m).sum()) / den) if den > 0 else 0.0


def recalibrated_target(pits, cr, min_n=2000):
    """C-028 Fix B: the cr-quantile of finished weeks' randomized PIT values (quantile recalibration)."""
    pits = np.asarray(pits, float)
    return float(np.clip(np.quantile(pits, cr), 0.5, 1 - 1e-6)) if pits.size >= min_n else cr


def randomized_pit(cdf, y, v):
    """u = F(y-1) + v [F(y) - F(y-1)] for a whole-unit outcome y and a uniform draw v."""
    Fy1 = float(cdf[y - 1]) if 0 < y <= cdf.size else (0.0 if y <= 0 else 1.0)
    Fy = float(cdf[y]) if y < cdf.size else 1.0
    return Fy1 + v * (Fy - Fy1)


def stock(row, variant, margin, hold, tau_old=0.90, kappa=0.0, qstar=None):
    """Returns (S, estimated pmf used) for one product-week.
    v3AB (C-028, calibrated mode): dispersion phi + kappa * m and target qstar (from recalibrated_target)."""
    if variant == "old":
        return int(np.ceil(row.F0 + sp.norm.ppf(tau_old) * row.sd - 1e-9)), None
    ratio = row.F2 / row.F0 if row.F0 > 0 else 0.0
    if not np.isfinite(ratio) or ratio <= 0:
        return 0, np.array([1.0])
    f = CP.size_pmf(row.qs if variant == "v1" else row.qh)
    m = row.lam * ratio
    cr = CP.critical_ratio(row.price, margin, hold)
    if variant == "v3AB":
        phi = max(1.0, row.phi)
        pm = CP.pmf_nb_fft(m, phi + kappa * m, f) if kappa > 0 else CP.pmf_nb_fft(m, phi, f)
        return int(np.searchsorted(np.cumsum(pm), (cr if qstar is None else qstar) - 1e-12)), pm
    pm = CP.pmf_nb_fft(m, max(1.0, row.phi), f) if variant == "v3" else CP.pmf_fft(m, f)
    return int(np.searchsorted(np.cumsum(pm), cr - 1e-12)), pm


def exp_cost(S, pmf, price, margin, hold):
    k = np.arange(pmf.size)
    over = float((np.clip(S - k, 0, None) * pmf).sum()); short = float((np.clip(k - S, 0, None) * pmf).sum())
    return hold * (1 - margin) * price / 52 * over + margin * price * short


def realized_cost(S, y, price, margin, hold):
    return hold * (1 - margin) * price / 52 * max(S - y, 0) + margin * price * max(y - S, 0)
