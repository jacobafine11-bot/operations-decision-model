"""Writes site/stress.json for the 'Waves and stress tests' page: C-017 held-out,
C-018 sealed stress benchmark, C-019 held-out grid and the C-019 replication."""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
J = lambda f: json.loads((ROOT / "results" / f).read_text())  # noqa: E731


def near(v, best):
    return (best - v) <= max(0.10 * max(best, 0.0), 2000.0)


def summarize(R, prereg):
    rows = [r for r in R["rows"] if not r["M0"].get("refused") and not r["M1"].get("refused")]
    waves = [r for r in rows if r["profile"]["process"] == "batch"]
    err = lambda r, m: abs(r[m]["pred_total_h"] / r["true_total_h"] - 1)  # noqa: E731
    clean = [r for r in rows if r["profile"]["process"] == "poisson" and r["profile"]["dist"] == "gamma" and r["profile"]["p_absent"] == 0]
    return {"prereg_commit": prereg, "code_revision": R["code_revision"], "n": len(R["rows"]), "n_clean": len(clean),
            "m0_near": sum(near(r["M0"]["pick_true_value"], r["best_true_value"]) for r in rows),
            "m1_near": sum(near(r["M1"]["pick_true_value"], r["best_true_value"]) for r in rows),
            "rule_near": sum(near(r["rule_value"], r["best_true_value"]) for r in rows),
            "wave_err_m0": float(np.median([err(r, "M0") for r in waves])), "wave_err_m1": float(np.median([err(r, "M1") for r in waves])),
            "worst_over_m1": max(r["M1"]["pred_total_h"] / r["true_total_h"] - 1 for r in rows),
            "hypotheses": R["hypotheses"], "by_violation": R["by_violation"],
            "points": [{"id": f"{r['band']}{r['idx']}", "waves": r["profile"]["process"] == "batch", "absent": r["profile"]["p_absent"] > 0,
                        "m0": r["M0"]["pred_total_h"] / r["true_total_h"] - 1, "m1": r["M1"]["pred_total_h"] / r["true_total_h"] - 1} for r in rows]}


C = J("c017_heldout.json"); H = J("c019_heldout.json"); RS = J("stress_sealed_rescored.json")["summary"]
rows = H["rows"]
by_load = {}
for r1 in (0.2, 0.45, 0.75, 0.9):
    g = [r for r in rows if abs(r["lam"] / (r["sts"][0][0] * r["sts"][0][1]) - r1) < 1e-6]
    e = lambda r, k: r[k][1] / r["sim"][1] - 1  # noqa: E731
    by_load[str(r1)] = {"lines": len(g), "wins": sum(abs(e(r, "E")) < abs(e(r, "A")) for r in g),
                        "new_median": float(np.median([abs(e(r, "E")) for r in g])), "old_median": float(np.median([abs(e(r, "A")) for r in g]))}
out = {"sealed": summarize(J("stress_sealed.json"), "53a6c13"), "replication": summarize(J("stress_replication.json"), "066c25b"),
       "rescore": RS,
       "c019": {"prereg_commit": "066c25b", "score": H["score"], "lines": H["lines"], "hypotheses": H["hypotheses"], "reference": H["reference"], "by_load": by_load},
       "c017": {"prereg_commit": C["prereg_commit"], "score": C["score"], "H1": C["H1"]["rows"],
                "H2": {k: v for k, v in C["H2"].items() if k != "rows"}, "H3": {k: v for k, v in C["H3"].items() if k != "rows"}}}
(ROOT / "site/stress.json").write_text(json.dumps(out, indent=1))
print({k: out["replication"][k] for k in ("n", "m1_near", "m0_near", "rule_near", "wave_err_m0", "wave_err_m1", "worst_over_m1")})
