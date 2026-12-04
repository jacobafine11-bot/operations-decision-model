"""
c019_heldout.py: the pre-registered held-out test of C-019
(docs/PREREGISTRATION_C019.md). Run once. Grid values and seeds differ from
the development grid (analysis/c019_dev.py).
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import numpy as np  # noqa: E402

from c019_dev import grid, run_case  # noqa: E402

OUT = ROOT / "results/c019_heldout.json"

if __name__ == "__main__":
    if OUT.exists():
        print("Refusing: the C-019 held-out grid has already been run."); raise SystemExit(2)
    cases = grid(290_000, c1s=(3, 12, 30), rho1s=(0.2, 0.45, 0.75, 0.9), c2s=(3, 5), rho2s=(0.7, 0.85),
                 batches=(("geometric", 4.0), ("mixed", 3.0), ("fixed", 6.0)))
    with Pool(2) as pool:
        rows = pool.map(run_case, cases, chunksize=2)
    e = lambda r, k, j: r[k][j] / r["sim"][j] - 1  # noqa: E731
    nxt = np.array([e(r, "E", 1) for r in rows]); nxtA = np.array([e(r, "A", 1) for r in rows])
    tot = np.array([r["E_total"] / r["sim_total"] - 1 for r in rows])
    H = {
        "H1": {"what": "No blow-up: worst next-station overprediction", "value": float(nxt.max()), "pass_if": "<= +150%", "pass": bool(nxt.max() <= 1.5)},
        "H2": {"what": "Next station, median absolute error", "value": float(np.median(np.abs(nxt))), "pass_if": "<= 15%", "pass": bool(np.median(np.abs(nxt)) <= 0.15)},
        "H3a": {"what": "Total time, median absolute error", "value": float(np.median(np.abs(tot))), "pass_if": "<= 8%", "pass": bool(np.median(np.abs(tot)) <= 0.08)},
        "H3b": {"what": "Total time, 90th percentile absolute error", "value": float(np.quantile(np.abs(tot), 0.9)), "pass_if": "<= 15%", "pass": bool(np.quantile(np.abs(tot), 0.9) <= 0.15)},
        "H4": {"what": "Beats the C-017 rule at the next station", "value": float(np.mean(np.abs(nxt) < np.abs(nxtA))), "pass_if": ">= 90% of lines", "pass": bool(np.mean(np.abs(nxt) < np.abs(nxtA)) >= 0.90)},
    }
    rep = {"lines": len(rows), "hypotheses": H, "score": f"{sum(h['pass'] for h in H.values())}/{len(H)}",
           "reference": {"C017_next_median": float(np.median(np.abs(nxtA))), "C017_next_max": float(nxtA.max()),
                         "third_median_E": float(np.median([abs(e(r, 'E', 2)) for r in rows]))}, "rows": rows}
    OUT.write_text(json.dumps(rep, indent=1))
    for k, v in H.items():
        print(k, v)
    print(rep["score"], rep["reference"])
