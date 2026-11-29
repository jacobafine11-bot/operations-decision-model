/* engine.js: the Operations Decision Model, its independent simulators,
   and the statistical tests, ported to JavaScript so they run in the browser.
   Mirrors model/opsmodel.py, model/uncertainty.py, simulation/des.py and
   model/stats.py in the project repository. Simulators share no code with
   the model functions, exactly as in the Python version. */
(function (G) {
  "use strict";

  // ------------------------------------------------------------ random numbers
  // Seeded generator (mulberry32) so every run can be repeated.
  function rng(seed) {
    let a = (seed >>> 0) || 1;
    const u = () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    let spare = null;
    const normal = () => { if (spare !== null) { const s = spare; spare = null; return s; }
      let x, y, r; do { x = 2 * u() - 1; y = 2 * u() - 1; r = x * x + y * y; } while (r === 0 || r >= 1);
      const f = Math.sqrt(-2 * Math.log(r) / r); spare = y * f; return x * f; };
    const exp = (mean) => -mean * Math.log(1 - u());
    // Gamma(shape k, scale) by Marsaglia-Tsang
    const gamma = (k, scale) => {
      if (k < 1) { const g = gamma(k + 1, 1); return scale * g * Math.pow(u(), 1 / k); }
      const d = k - 1 / 3, c = 1 / Math.sqrt(9 * d);
      for (;;) { let x, v; do { x = normal(); v = 1 + c * x; } while (v <= 0);
        v = v * v * v; const uu = u();
        if (uu < 1 - 0.0331 * x * x * x * x) return scale * d * v;
        if (Math.log(uu) < 0.5 * x * x + d * (1 - v + Math.log(v))) return scale * d * v; }
    };
    // work time with a given mean and coefficient of variation
    const work = (mean, cv) => (Math.abs(cv - 1) < 1e-9 ? exp(mean) : gamma(1 / (cv * cv), mean * cv * cv));
    return { u, normal, exp, gamma, work };
  }

  // ------------------------------------------------------------ special functions
  function lgamma(x) {
    const c = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155,
      0.1208650973866179e-2, -0.5395239384953e-5];
    let y = x, tmp = x + 5.5; tmp -= (x + 0.5) * Math.log(tmp);
    let ser = 1.000000000190015; for (let j = 0; j < 6; j++) ser += c[j] / ++y;
    return -tmp + Math.log(2.5066282746310005 * ser / x);
  }
  function betacf(a, b, x) {
    const MAXIT = 300, EPS = 3e-14, FPMIN = 1e-300;
    let qab = a + b, qap = a + 1, qam = a - 1, c = 1, d = 1 - qab * x / qap;
    if (Math.abs(d) < FPMIN) d = FPMIN; d = 1 / d; let h = d;
    for (let m = 1; m <= MAXIT; m++) {
      const m2 = 2 * m; let aa = m * (b - m) * x / ((qam + m2) * (a + m2));
      d = 1 + aa * d; if (Math.abs(d) < FPMIN) d = FPMIN; c = 1 + aa / c; if (Math.abs(c) < FPMIN) c = FPMIN;
      d = 1 / d; h *= d * c; aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
      d = 1 + aa * d; if (Math.abs(d) < FPMIN) d = FPMIN; c = 1 + aa / c; if (Math.abs(c) < FPMIN) c = FPMIN;
      d = 1 / d; const del = d * c; h *= del; if (Math.abs(del - 1) < EPS) break;
    }
    return h;
  }
  function ibeta(a, b, x) { // regularized incomplete beta I_x(a,b)
    if (x <= 0) return 0; if (x >= 1) return 1;
    const bt = Math.exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * Math.log(x) + b * Math.log(1 - x));
    return x < (a + 1) / (a + b + 2) ? bt * betacf(a, b, x) / a : 1 - bt * betacf(b, a, 1 - x) / b;
  }
  function tcdf(t, df) { const x = df / (df + t * t); const tail = 0.5 * ibeta(df / 2, 0.5, x); return t > 0 ? 1 - tail : tail; }
  function tinv(p, df) { let lo = -60, hi = 60; for (let i = 0; i < 200; i++) { const m = (lo + hi) / 2; if (tcdf(m, df) < p) lo = m; else hi = m; } return (lo + hi) / 2; }
  function gammainc(a, x) { // regularized lower incomplete gamma P(a,x)
    if (x <= 0) return 0;
    if (x < a + 1) { let sum = 1 / a, del = sum, ap = a; for (let n = 0; n < 500; n++) { ap++; del *= x / ap; sum += del; if (Math.abs(del) < Math.abs(sum) * 1e-15) break; }
      return sum * Math.exp(-x + a * Math.log(x) - lgamma(a)); }
    let b = x + 1 - a, c = 1e300, d = 1 / b, h = d;
    for (let i = 1; i < 500; i++) { const an = -i * (i - a); b += 2; d = an * d + b; if (Math.abs(d) < 1e-300) d = 1e-300; c = b + an / c; if (Math.abs(c) < 1e-300) c = 1e-300; d = 1 / d; const del = d * c; h *= del; if (Math.abs(del - 1) < 1e-15) break; }
    return 1 - Math.exp(-x + a * Math.log(x) - lgamma(a)) * h;
  }
  const chi2sf = (x, k) => 1 - gammainc(k / 2, x / 2);
  const Phi = (z) => 0.5 * (1 + erf(z / Math.SQRT2));
  function erf(x) { // Abramowitz-Stegun 7.1.26 is too coarse; use series/continued fraction via gammainc
    const s = x < 0 ? -1 : 1; return s * gammainc(0.5, x * x);
  }
  function PhiInv(p) { let lo = -12, hi = 12; for (let i = 0; i < 200; i++) { const m = (lo + hi) / 2; if (Phi(m) < p) lo = m; else hi = m; } return (lo + hi) / 2; }
  const phi = (z) => Math.exp(-0.5 * z * z) / Math.sqrt(2 * Math.PI);
  const normalLoss = (z) => phi(z) - z * (1 - Phi(z));

  // ------------------------------------------------------------ E2: queue formulas
  class ModelError extends Error {}
  function erlangB(c, a) { let b = 1; for (let k = 1; k <= c; k++) b = a * b / (k + a * b); return b; }
  function erlangC(c, a) { const rho = a / c; if (!(rho < 1)) throw new ModelError("unstable"); const b = erlangB(c, a); return b / (1 - rho * (1 - b)); }
  function mmc(lam, mu, c, cs = 1, ca = 1) {
    const a = lam / mu, rho = a / c;
    if (!(lam > 0) || !(mu > 0) || c < 1) throw new ModelError("invalid input");
    if (!(rho < 1)) throw new ModelError(`utilization ${rho.toFixed(3)} is not below 1`);
    const C = erlangC(c, a), varf = (ca * ca + cs * cs) / 2;
    const Wq = C / (c * mu - lam) * varf, W = Wq + 1 / mu;
    return { rho, pwait: C, Wq, Lq: lam * Wq, W, L: lam * W };
  }
  function erlangA(lam, mu, c, theta) { // M/M/c+M
    // unnormalized probabilities by birth-death recursion
    const p = [1]; let k = 0, tail = 1, sum = 1;
    while (k < 100000) { k++; const death = k <= c ? k * mu : c * mu + (k - c) * theta;
      const pk = p[k - 1] * lam / death; p.push(pk); sum += pk; if (k > c && pk / sum < 1e-16) break; }
    let Lq = 0, busy = 0, pw = 0;
    for (let i = 0; i < p.length; i++) { const q = p[i] / sum; if (i > c) Lq += (i - c) * q; busy += Math.min(i, c) * q; if (i >= c) pw += q; }
    return { pwait: pw, Lq, Wq: Lq / lam, pabandon: theta * Lq / lam, busy };
  }
  const departureScv = (ca2, cs, rho, c) => 1 + (1 - rho * rho) * (ca2 - 1) + rho * rho * (cs * cs - 1) / Math.sqrt(c);

  // ------------------------------------------------------------ E1-E7 for a serial line
  // op = { lam, stations:[{name, mu, c, cv}], margin, cw, K, T, rhoMax }
  function evaluate(op, opts = {}) {
    const qna = opts.qna !== false;
    let scv = 1; const res = [];
    for (const s of op.stations) {
      const ca = qna ? Math.sqrt(Math.max(scv, 1e-12)) : 1;
      const r = mmc(op.lam, s.mu, s.c, s.cv, ca); r.ca = ca; res.push(r);
      scv = Math.max(departureScv(scv, s.cv, Math.min(r.rho, 0.999999), s.c), 1e-12);
    }
    const cap = Math.min(...op.stations.map((s) => (op.rhoMax ?? 0.95) * s.c * s.mu));
    const X = Math.min(op.lam, cap);
    const waiting = op.cw * res.reduce((a, r) => a + r.L, 0);
    const pi = op.margin * X - waiting - op.K;
    let bi = 0; res.forEach((r, i) => { if (r.rho > res[bi].rho) bi = i; });
    return { stations: res, X, revenue: op.margin * X, waiting, pi, bottleneck: op.stations[bi].name, bi,
      totalTime: res.reduce((a, r) => a + r.W, 0), totalWait: res.reduce((a, r) => a + r.Wq, 0) };
  }
  // change = { name, station, kind:"speed"|"workers", amount, install, annual, years }
  function applyChanges(op, changes) {
    const st = op.stations.map((s) => ({ ...s }));
    for (const ch of changes) { const s = st.find((x) => x.name === ch.station);
      if (ch.kind === "speed") s.mu *= ch.amount; else s.c += ch.amount; }
    return { ...op, stations: st };
  }
  const annualized = (ch) => ch.install / Math.max(ch.years, 1e-9) + ch.annual;
  function valueOf(op, changes) {
    const b = evaluate(op), a = evaluate(applyChanges(op, changes));
    const gross = op.T * (a.pi - b.pi), cost = changes.reduce((x, c) => x + annualized(c), 0);
    const install = changes.reduce((x, c) => x + c.install, 0);
    return { names: changes.map((c) => c.name), value: gross - cost, gross, cost,
      payback: gross > 0 ? install / gross : Infinity, piBefore: b.pi, piAfter: a.pi };
  }
  function bestPlan(op, cands, budget = Infinity) {
    const base = evaluate(op);
    const ranked = [{ names: [], value: 0, gross: 0, cost: 0, payback: Infinity, piBefore: base.pi, piAfter: base.pi }];
    const n = cands.length;
    for (let mask = 1; mask < (1 << n); mask++) {
      const sub = cands.filter((_, i) => mask & (1 << i));
      if (sub.reduce((x, c) => x + c.install, 0) > budget) continue;
      try { ranked.push(valueOf(op, sub)); } catch (e) { if (!(e instanceof ModelError)) throw e; }
    }
    ranked.sort((a, b) => b.value - a.value);
    return ranked;
  }
  function interaction(op, a, b) { return valueOf(op, [a, b]).value - valueOf(op, [a]).value - valueOf(op, [b]).value; }
  function flipPoint(op, A, B, param, lo, hi, steps = 200) {
    const diff = (x) => { const t = { ...op, [param]: x }; return valueOf(t, A).value - valueOf(t, B).value; };
    let px = lo, ps = diff(lo) > 0;
    for (let i = 1; i <= steps; i++) { const x = lo + (hi - lo) * i / steps, s = diff(x) > 0;
      if (s !== ps) { let a = px, b = x; for (let k = 0; k < 60; k++) { const m = (a + b) / 2; if ((diff(m) > 0) === ps) a = m; else b = m; } return (a + b) / 2; }
      px = x; ps = s; }
    return null;
  }
  // C-011/C-012 uncertainty ranges
  function intervals(op, nJobs, nArr, opts = {}) {
    const draws = opts.draws || 600, level = opts.level || 0.9, R = rng(opts.seed || 1);
    const k = op.stations.length, W = Array.from({ length: k }, () => []), T = [];
    const sd = op.stations.map((_, j) => (opts.approx === false ? 0 : j === 0 ? 0.055 : 0.115));
    for (let d = 0; d < draws; d++) {
      const fl = Math.max(1 + R.normal() / Math.sqrt(nArr), 1e-6);
      const trial = { ...op, lam: op.lam * fl, stations: op.stations.map((s, j) => ({ ...s, mu: s.mu / Math.max(1 + R.normal() * s.cv / Math.sqrt(nJobs[j]), 1e-6) })) };
      try { const b = evaluate(trial); let tot = 0;
        b.stations.forEach((r, j) => { const w = r.Wq * Math.exp(R.normal() * sd[j]); W[j].push(w); tot += w + (r.W - r.Wq); }); T.push(tot);
      } catch (e) { for (let j = 0; j < k; j++) W[j].push(Infinity); T.push(Infinity); }
    }
    const a = (1 - level) / 2, q = (xs, p) => { const s = [...xs].sort((x, y) => x - y); const h = (s.length - 1) * p, i = Math.floor(h); return s[i] + (h - i) * ((s[Math.min(i + 1, s.length - 1)] ?? s[i]) - s[i]) || s[i]; };
    const base = evaluate(op);
    return { waits: base.stations.map((r, j) => ({ point: r.Wq, lo: q(W[j], a), hi: q(W[j], 1 - a) })),
      total: { point: base.totalTime, lo: q(T, a), hi: q(T, 1 - a) } };
  }
  function newsvendor(mean, sd, p, h, S) {
    const cr = p / (p + h); if (S === undefined) S = mean + sd * PhiInv(cr);
    const z = (S - mean) / sd, short = sd * normalLoss(z), excess = S - mean + short;
    return { S, cr, short, excess, cost: h * excess + p * short };
  }

  // ------------------------------------------------------------ simulators (no model code used)
  // One FIFO crew: earliest-free-server rule. Returns waits and system times (hours).
  function simCrew(lam, mu, c, cv, n, seed) {
    const R = rng(seed), free = new Float64Array(c); let t = 0;
    const waits = new Float64Array(n), times = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      t += R.exp(1 / lam);
      let j = 0; for (let k = 1; k < c; k++) if (free[k] < free[j]) j = k;
      const start = Math.max(t, free[j]), s = R.work(1 / mu, cv);
      free[j] = start + s; waits[i] = start - t; times[i] = free[j] - t;
    }
    return { waits, times };
  }
  // Serial line of crews: each order's departure from one station is its arrival at the next.
  function simLine(lam, stations, n, seed) {
    const R = rng(seed); let arr = new Float64Array(n), t = 0;
    for (let i = 0; i < n; i++) { t += R.exp(1 / lam); arr[i] = t; }
    const first = arr.slice(); const waitsBy = [];
    for (const s of stations) {
      const order = Array.from(arr.keys()).sort((a, b) => arr[a] - arr[b]);
      const free = new Float64Array(s.c), dep = new Float64Array(n), w = new Float64Array(n);
      for (const i of order) { let j = 0; for (let k = 1; k < s.c; k++) if (free[k] < free[j]) j = k;
        const start = Math.max(arr[i], free[j]); free[j] = start + R.work(1 / s.mu, s.cv); dep[i] = free[j]; w[i] = start - arr[i]; }
      waitsBy.push(w); arr = dep;
    }
    const total = new Float64Array(n); for (let i = 0; i < n; i++) total[i] = arr[i] - first[i];
    return { waitsBy, total };
  }
  // Batch means after a 10% warmup: mean, standard error, df.
  function batchMeans(xs, B = 20, warm = 0.1) {
    const s = Math.floor(xs.length * warm), m = Math.floor((xs.length - s) / B), bm = [];
    for (let b = 0; b < B; b++) { let a = 0; for (let i = s + b * m; i < s + (b + 1) * m; i++) a += xs[i]; bm.push(a / m); }
    const mean = bm.reduce((a, b) => a + b, 0) / B, v = bm.reduce((a, b) => a + (b - mean) ** 2, 0) / (B - 1);
    return { mean, se: Math.sqrt(v / B), df: B - 1, batches: bm };
  }
  function newsvendorBrute(mean, sd, p, h, draws, seed) {
    const R = rng(seed), D = new Float64Array(draws); for (let i = 0; i < draws; i++) D[i] = mean + sd * R.normal();
    const grid = []; for (let k = 0; k <= 120; k++) { const S = mean - 1.5 * sd + 4 * sd * k / 120; let c = 0;
      for (let i = 0; i < draws; i++) { const d = D[i]; c += d > S ? p * (d - S) : h * (S - d); } grid.push([S, c / draws]); }
    let best = grid[0]; for (const g of grid) if (g[1] < best[1]) best = g; return { grid, best };
  }

  // ------------------------------------------------------------ statistical tests
  function tost(mean, se, df, target, margin, alpha = 0.05) {
    const d = mean - target, t1 = (d + margin) / se, t2 = (d - margin) / se;
    const p1 = 1 - tcdf(t1, df), p2 = tcdf(t2, df), p = Math.max(p1, p2);
    return { d, rel: d / target, p1, p2, p, equivalent: p < alpha, t1, t2 };
  }
  function ttest1(mean, se, df, target) { const t = (mean - target) / se; return { t, p: 2 * (1 - tcdf(Math.abs(t), df)) }; }
  function poissonPmf(k, m) { return Math.exp(k * Math.log(m) - m - lgamma(k + 1)); }
  function chi2Poisson(counts, minExp = 5) {
    const n = counts.length; if (n < 30) throw new Error("Need at least 30 blocks. Pick a wider window or smaller blocks.");
    const mean = counts.reduce((a, b) => a + b, 0) / n, kmax = Math.max(...counts);
    const probs = []; for (let k = 0; k <= kmax; k++) probs.push(mean > 0 ? poissonPmf(k, mean) : (k === 0 ? 1 : 0));
    probs.push(Math.max(1 - probs.reduce((a, b) => a + b, 0), 0));
    const obs = new Array(kmax + 2).fill(0); counts.forEach((c) => obs[c]++);
    const om = [], em = []; let ao = 0, ae = 0;
    for (let i = 0; i < obs.length; i++) { ao += obs[i]; ae += probs[i] * n; if (ae >= minExp) { om.push(ao); em.push(ae); ao = ae = 0; } }
    if (ae > 0 && em.length) { om[om.length - 1] += ao; em[em.length - 1] += ae; }
    const so = om.reduce((a, b) => a + b, 0), se = em.reduce((a, b) => a + b, 0);
    const e2 = em.map((e) => e * so / se); let stat = 0; om.forEach((o, i) => stat += (o - e2[i]) ** 2 / e2[i]);
    const df = om.length - 2; if (df < 1) throw new Error("Too few groups after merging. Pick a wider window.");
    return { stat, df, p: chi2sf(stat, df), bins: om.length, mean, obs: om, exp: e2 };
  }
  function ksStat(xs, rate) { const s = [...xs].sort((a, b) => a - b), n = s.length; let D = 0;
    s.forEach((x, i) => { const F = 1 - Math.exp(-rate * x); D = Math.max(D, (i + 1) / n - F, F - i / n); }); return D; }
  function ksExponential(xs, nBoot = 499, seed = 1) {
    const n = xs.length, mean = xs.reduce((a, b) => a + b, 0) / n, d = ksStat(xs, 1 / mean), R = rng(seed);
    let ge = 0; for (let b = 0; b < nBoot; b++) { const x = []; for (let i = 0; i < n; i++) x.push(R.exp(mean));
      const m = x.reduce((a, c) => a + c, 0) / n; if (ksStat(x, 1 / m) >= d) ge++; }
    return { D: d, p: (ge + 1) / (nBoot + 1), n };
  }

  G.ODM = { rng, tcdf, tinv, chi2sf, Phi, PhiInv, normalLoss, ModelError, erlangB, erlangC, mmc, erlangA,
    departureScv, evaluate, applyChanges, valueOf, bestPlan, interaction, flipPoint, intervals, newsvendor,
    simCrew, simLine, batchMeans, newsvendorBrute, tost, ttest1, chi2Poisson, ksExponential, annualized };
})(typeof window !== "undefined" ? window : globalThis);
