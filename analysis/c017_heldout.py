"""C-017 held-out confirmation, exactly as pre-registered in
docs/PREREGISTRATION_C017.md (commit a9bb8a7). Run once."""
import itertools, json, sys, time, subprocess
import numpy as np
sys.path[:0] = ['.', 'model']
import opsmodel as M, batch as B, stats as ST
from simulation.stress import stress_line, StressStation

def bmeans(x, nb=20):
    m = len(x) // nb
    b = np.array([x[i * m:(i + 1) * m].mean() for i in range(nb)])
    return float(b.mean()), float(b.std(ddof=1) / np.sqrt(nb))

def I_of(first):
    return B.batch_index(B.batches_from_timestamps(first))

out = {'prereg_commit': 'a9bb8a7', 'code_revision': subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD']).decode().strip()}
t0 = time.time()
# ---- H1 exact one worker
h1 = []
for k, (lam, mu, cv, kind, mean) in enumerate([(5, 10, 1.0, 'fixed', 2), (7, 10, 0.6, 'geometric', 3), (8.5, 10, 1.3, 'geometric', 2), (6, 10, 0.8, 'mixed', 3)]):
    w, _, first = stress_line(lam, [StressStation('s', mu, 1, cv)], 2_000_000, 9000 + k, process='batch', batch_kind=kind, batch_mean=mean, return_raw=True)
    I = I_of(first); th = B.mxg1_wq(lam, mu, cv, I); m, se = bmeans(w[0])
    r = ST.tost_one_sample(m, se, 19, th, 0.05 * th) if hasattr(ST, 'tost_one_sample') else None
    lo, hi = th * 0.95, th * 1.05
    from scipy import stats as sps
    p1 = sps.t.sf((m - lo) / se, 19); p2 = sps.t.cdf((m - hi) / se, 19); p = max(p1, p2)
    h1.append(dict(lam=lam, mu=mu, cv=cv, batches=f'{kind} {mean}', I=I, theory=th, sim=m, se=se, rel=m / th - 1, p=float(p), pass_=bool(p < 0.05)))
    print('H1', h1[-1])
out['H1'] = dict(rows=h1, passed=all(r['pass_'] for r in h1))
# ---- H2 crews
h2 = []
grid = list(itertools.product([4, 5, 8], [0.7, 0.85], [0.7, 1.2], [('geometric', 3), ('mixed', 3), ('fixed', 5)]))
for k, (c, rho, cv, (kind, mean)) in enumerate(grid):
    mu = 10.0; lam = rho * c * mu
    w, _, first = stress_line(lam, [StressStation('s', mu, c, cv)], 400_000, 9200 + k, process='batch', batch_kind=kind, batch_mean=mean, return_raw=True)
    I = I_of(first); sim = float(w[0].mean())
    C = M.erlang_c(c, lam / mu)
    pt, b_lo, b_hi = B.crew_batch_wq(lam, mu, c, cv, I, C)
    none = M.mmc(lam, mu, c, cv, 1.0).Wq
    b2 = M.mmc(lam, mu, c, cv, np.sqrt(B.batch_arrival_scv(I, rho))).Wq
    b3 = M.mmc(lam, mu, c, cv, np.sqrt(1 + (I - 1) / C)).Wq
    h2.append(dict(c=c, rho=rho, cv=cv, batches=f'{kind} {mean}', I=I, sim=sim, err=pt / sim - 1, err_none=none / sim - 1, err_b2=b2 / sim - 1, err_b3=b3 / sim - 1))
e = np.array([r['err'] for r in h2]); en = np.array([r['err_none'] for r in h2])
out['H2'] = dict(rows=h2, median_abs=float(np.median(abs(e))), p90_abs=float(np.percentile(abs(e), 90)),
                 beats_none=float(np.mean(abs(e) < abs(en))), median_abs_none=float(np.median(abs(en))),
                 median_abs_b2=float(np.median(np.abs([r['err_b2'] for r in h2]))), median_abs_b3=float(np.median(np.abs([r['err_b3'] for r in h2]))))
out['H2']['pass'] = dict(H2a=out['H2']['median_abs'] <= 0.10, H2b=out['H2']['p90_abs'] <= 0.25, H2c=out['H2']['beats_none'] >= 0.95)
print('H2', {k: v for k, v in out['H2'].items() if k != 'rows'})
# ---- H3 lines
rng = np.random.default_rng(9100); h3 = []
for k in range(8):
    cs = rng.integers(2, 6, 3); rhos = rng.uniform(0.6, 0.9, 3); cvs = rng.uniform(0.5, 1.3, 3); bmean = float(rng.integers(2, 6))
    lam = 20.0; mus = lam / (rhos * cs)
    sts = [StressStation(f's{j}', float(mus[j]), int(cs[j]), float(cvs[j])) for j in range(3)]
    w, tot, first = stress_line(lam, sts, 200_000, 9300 + k, process='batch', batch_kind='geometric', batch_mean=bmean, return_raw=True)
    I = I_of(first)
    op = M.Operation(stations=tuple(M.Station(s.name, s.service_rate, s.workers, s.cv) for s in sts), external_arrivals=(lam, 0, 0),
                     routing=((0, 1, 0), (0, 0, 1), (0, 0, 0)), arrival_batch_index=I)
    ev = M.evaluate(op); sr = ev.station_results
    pred_tot = sum(r.W for r in sr); sim_tot = float(tot.mean())
    ds = [dict(station=j + 1, sim=float(w[j].mean()), pred=sr[j].Wq, err=sr[j].Wq / float(w[j].mean()) - 1) for j in range(3)]
    op0 = M.Operation(stations=op.stations, external_arrivals=op.external_arrivals, routing=op.routing)
    pred0 = sum(r.W for r in M.evaluate(op0).station_results)
    h3.append(dict(line=k, crews=[int(x) for x in cs], rhos=[float(x) for x in rhos], cvs=[float(x) for x in cvs], batch_mean=bmean, I=I,
                   total_sim=sim_tot, total_pred=pred_tot, total_err=pred_tot / sim_tot - 1, total_err_ignoring=pred0 / sim_tot - 1, stations=ds))
    print('H3', k, round(h3[-1]['total_err'], 4), [round(d['err'], 3) for d in ds])
te = np.array([r['total_err'] for r in h3]); de = [abs(d['err']) for r in h3 for d in r['stations'][1:] if d['sim'] >= 0.01]
out['H3'] = dict(rows=h3, median_abs_total=float(np.median(abs(te))), median_abs_downstream=float(np.median(de)) if de else None, n_downstream=len(de),
                 median_abs_total_ignoring=float(np.median(np.abs([r['total_err_ignoring'] for r in h3]))))
out['H3']['pass'] = dict(H3a=out['H3']['median_abs_total'] <= 0.10, H3b=(out['H3']['median_abs_downstream'] or 1) <= 0.20)
print('H3', {k: v for k, v in out['H3'].items() if k != 'rows'})
crit = [out['H1']['passed'], *out['H2']['pass'].values(), *out['H3']['pass'].values()]
out['score'] = f'{sum(crit)}/{len(crit)}'; out['seconds'] = time.time() - t0
print('SCORE', out['score'])
json.dump(out, open('results/c017_heldout.json', 'w'), indent=1, default=float)
