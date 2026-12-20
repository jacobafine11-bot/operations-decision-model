"""C-028 checks: forecast-error spread (Fix A), track-record calibration (Fix B), and the FFT precision fix."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for sub in ("model", "analysis"):
    sys.path.insert(0, str(ROOT / sub))
import compound as CP  # noqa: E402
import is3_pipeline as PL  # noqa: E402


def run(check, section, *_):
    section("C-028: forecast error in the spread and track-record calibration",
            "Fix A adds the forecast's own error to the spread; Fix B recalibrates the target from past coverage.")
    f = CP.size_pmf([1, 2, 3, 12, 100, 200] * 10)
    a = CP.pmf_nb_fft(0.26, 1.0000313, f); b = CP.pmf_nb_panjer(0.26, 1.0000313, f, a.size - 1)
    check("NB FFT matches Panjer when the dispersion is barely above 1 (precision fix)", float(np.abs(a[:b.size] - b).max()) < 1e-10, f"{float(np.abs(a[:b.size] - b).max()):.1e}")
    rng = np.random.default_rng(28)
    m = rng.uniform(0.5, 20, 200_000); kappa_true = 0.2
    rate = m * rng.gamma(1 / kappa_true, kappa_true, m.size); n = rng.poisson(rate)
    k_hat = PL.forecast_error_kappa(n, m, np.ones_like(m))
    check("Fix A recovers a known forecast error (kappa 0.20) from 200,000 product-weeks", abs(k_hat - kappa_true) < 0.01, f"{k_hat:.4f}")
    pits, cov_raw = [], []
    for _ in range(4000):
        mu = rng.uniform(2, 15); y = rng.poisson(mu * rng.gamma(4, 0.25))
        cdf = np.cumsum(np.exp(-mu) * np.cumprod(np.r_[1, mu / np.arange(1, 200)]))
        pits.append(PL.randomized_pit(cdf, y, rng.random()))
    q = PL.recalibrated_target(pits, 0.95)
    hits = []
    for _ in range(20000):
        mu = rng.uniform(2, 15); y = rng.poisson(mu * rng.gamma(4, 0.25))
        cdf = np.cumsum(np.exp(-mu) * np.cumprod(np.r_[1, mu / np.arange(1, 200)]))
        hits.append(y <= int(np.searchsorted(cdf, q - 1e-12))); cov_raw.append(y <= int(np.searchsorted(cdf, 0.95 - 1e-12)))
    check("Fix B turns a too-narrow forecast's coverage back to the 95% target on fresh draws (within 1 point)",
          abs(np.mean(hits) - 0.95) < 0.01, f"raw {np.mean(cov_raw):.1%} -> calibrated {np.mean(hits):.1%}")
    row = SimpleNamespace(F0=4.0, F2=5.0, qh=[1, 1, 2, 6, 12], lam=3.0, phi=1.8, price=2.5, qs=[1, 2])
    s3, _ = PL.stock(row, "v3", 0.4, 0.25); sab, _ = PL.stock(row, "v3AB", 0.4, 0.25, kappa=0.0, qstar=None)
    check("Calibrated mode with no forecast error and no recalibration equals v3", s3 == sab, f"S = {s3}")
    s_wide, _ = PL.stock(row, "v3AB", 0.4, 0.25, kappa=0.3, qstar=None)
    check("Adding forecast error raises the stock level", s_wide >= s3, f"{s3} -> {s_wide}")
