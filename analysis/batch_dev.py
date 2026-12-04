"""Development grid for C-017: which crew approximation for batch arrivals?
Candidates inside E2 (Allen-Cunneen form):
  none : c_a^2 = 1               (the current model: ignores batches)
  qna  : c_a^2 = I               (index of dispersion, QNA style)
  b2   : c_a^2 = 1 + (I-1)/rho   (exact at one worker, derived in model/batch.py)
Truth: simulation/stress.py, 400,000 orders per case. Development only; the
held-out confirmation grid is pre-registered in docs/PREREGISTRATION_C017.md."""
import json, sys, itertools, time
import numpy as np
sys.path[:0] = ['.', 'model']
import opsmodel as M, batch as B
from simulation.stress import stress_line, StressStation

def run(grid, n=400_000, seed0=100):
    rows = []
    for k, (c, rho, cv, (kind, mean)) in enumerate(grid):
        mu = 10.0; lam = rho * c * mu
        w, _, first = stress_line(lam, [StressStation('s', mu, c, cv)], n, seed0 + k, process='batch', batch_kind=kind, batch_mean=mean, return_raw=True)
        I = B.batch_index(B.batches_from_timestamps(first))
        sim = float(w[0].mean())
        pred = {}
        for name, ca2 in [('none', 1.0), ('qna', I), ('b2', B.batch_arrival_scv(I, rho))]:
            pred[name] = M.mmc(lam, mu, c, cv, np.sqrt(ca2)).Wq
        rows.append(dict(c=c, rho=rho, cv=cv, kind=kind, mean=mean, I=I, sim=sim, **{f'err_{k2}': v / sim - 1 for k2, v in pred.items()}))
    return rows

if __name__ == '__main__':
    grid = list(itertools.product([2, 3, 6], [0.6, 0.8, 0.9], [0.5, 1.0, 1.4], [('geometric', 2), ('geometric', 4), ('fixed', 3)]))
    t = time.time(); rows = run(grid)
    out = {'n_cases': len(rows), 'rows': rows}
    for name in ['none', 'qna', 'b2']:
        e = np.array([r[f'err_{name}'] for r in rows])
        out[name] = dict(median_abs=float(np.median(np.abs(e))), p90_abs=float(np.percentile(np.abs(e), 90)), max_abs=float(np.max(np.abs(e))), mean=float(e.mean()))
        print(name, out[name])
    by = {}
    for r in rows:
        by.setdefault(r['c'], []).append(abs(r['err_b2']))
    print('b2 median abs by c', {k: round(float(np.median(v)), 4) for k, v in by.items()})
    json.dump(out, open('results/c017_dev.json', 'w'), indent=1)
    print(f'{time.time()-t:.0f}s')
