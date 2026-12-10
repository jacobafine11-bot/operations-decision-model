"""D16 checks (C-026): supplier lead times in the stock rule. Called from run_verification.py."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model"))
import compound as CP  # noqa: E402
import demand as DM  # noqa: E402


def run(check, section, *_):
    section("C-026 / D16: supplier lead times, (R, S) policy",
            "Stock covers demand over the review period plus the lead time, at p / (p + R h).")
    f = CP.size_pmf([1, 1, 2, 3, 12, 1, 2, 6, 24, 1])
    dm = DM.CompoundNB(2.5, 1.0, tuple(f))
    a, b = DM.newsvendor(dm, 4.0, 0.03), DM.reorder_level(dm, 1, 0, 4.0, 0.03)
    check("D16 R=1, L=0 is exactly today's stock level (D13)", a.S_star == b.S_star and abs(a.prob_no_stockout - b.prob_no_stockout) < 1e-15, f"S = {a.S_star}")
    for k, phi in ((3, 1.0), (2, 2.2), (5, 1.7)):
        d = DM.CompoundNB(2.5, phi, tuple(f)); w = d.pmf(); c = np.array([1.0])
        for _ in range(k):
            c = np.convolve(c, w)
        o = DM.over_interval(d, k).pmf(); n = min(c.size, o.size)
        err = float(np.abs(c[:n] - o[:n]).max() + c[n:].sum() + o[n:].sum())
        check(f"D16 {k}-week demand (phi {phi}) equals the {k}-fold convolution of one week", err < 1e-12, f"max diff {err:.1e}")
    g = DM.over_interval(DM.GammaFit(10.0, 7.0), 4)
    check("D16 gamma over 4 weeks: mean x 4, variance x 4", abs(g.mean - 40) < 1e-12 and abs(g.sd ** 2 - 4 * 49) < 1e-9, f"mean {g.mean}, sd {g.sd:.3f}")
    nrm = DM.over_interval(DM.Normal(10.0, 7.0), 4)
    check("D16 normal over 4 weeks: mean x 4, sd x 2", abs(nrm.mean - 40) < 1e-12 and abs(nrm.sd - 14) < 1e-12, f"sd {nrm.sd}")
    e = DM.Empirical(tuple([0, 1, 1, 2, 5, 0, 3, 1] * 3)); t = DM.over_interval(e, 2)
    m1 = float((np.arange(e.pmf().size) * e.pmf()).sum()); m2 = float((np.arange(len(t.probs)) * np.asarray(t.probs)).sum())
    check("D16 empirical over 2 weeks: mean doubles and probabilities sum to 1", abs(m2 - 2 * m1) < 1e-12 and abs(sum(t.probs) - 1) < 1e-12, f"{m1:.3f} -> {m2:.3f}")
    s = [DM.reorder_level(dm, 1, L, 4.0, 0.03).S_star for L in (0, 1, 2, 4)]
    check("D16 longer lead time never lowers the order-up-to level", all(x <= y for x, y in zip(s, s[1:])), f"S for L = 0,1,2,4: {s}")
    r2 = DM.reorder_level(dm, 2, 1, 4.0, 0.03)
    check("D16 target uses R h: two-week review lowers the target ratio", abs(r2.critical_ratio - 4.0 / (4.0 + 0.06)) < 1e-15, f"{r2.critical_ratio:.5f}")
