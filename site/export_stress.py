"""Writes site/stress.json for the 'Waves and stress tests' page from
results/stress_sealed.json (C-018) and results/c017_heldout.json (C-017)."""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "results/stress_sealed.json").read_text())
C = json.loads((ROOT / "results/c017_heldout.json").read_text())


def near(v, best):
    return (best - v) <= max(0.10 * max(best, 0.0), 2000.0)


rows = [r for r in R["rows"] if not r["M0"].get("refused") and not r["M1"].get("refused")]
waves = [r for r in rows if r["profile"]["process"] == "batch"]
err = lambda r, m: abs(r[m]["pred_total_h"] / r["true_total_h"] - 1)  # noqa: E731
clean = [r for r in rows if r["profile"]["process"] == "poisson" and r["profile"]["dist"] == "gamma" and r["profile"]["p_absent"] == 0]
out = {
    "prereg_commit": "53a6c13", "code_revision": R["code_revision"], "n": len(R["rows"]), "refused": len(R["rows"]) - len(rows),
    "n_clean": len(clean),
    "m0_near": sum(near(r["M0"]["pick_true_value"], r["best_true_value"]) for r in rows),
    "m1_near": sum(near(r["M1"]["pick_true_value"], r["best_true_value"]) for r in rows),
    "rule_near": sum(near(r["rule_value"], r["best_true_value"]) for r in rows),
    "wave_err_m0": float(np.median([err(r, "M0") for r in waves])), "wave_err_m1": float(np.median([err(r, "M1") for r in waves])),
    "hypotheses": R["hypotheses"], "by_violation": R["by_violation"], "findings": R.get("findings_html", []),
    "c017": {"prereg_commit": C["prereg_commit"], "score": C["score"], "H1": C["H1"]["rows"],
             "H2": {k: v for k, v in C["H2"].items() if k != "rows"}, "H3": {k: v for k, v in C["H3"].items() if k != "rows"}},
}
(ROOT / "site/stress.json").write_text(json.dumps(out, indent=1))
print({k: v for k, v in out.items() if not isinstance(v, (dict, list))})
