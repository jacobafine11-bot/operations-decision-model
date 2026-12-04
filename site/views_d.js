/* views_d.js: C-017 (orders that arrive in waves) and the stress benchmark (C-018).
   Loads stress.json (written by site/export_stress.py). The live lab uses its own
   wave simulator below, which shares no code with the formulas it checks. */
(function () {
  "use strict";
  const { $, esc, fmt, chip, table, explain, register, tabs, bars, legend, sleep } = UI;
  let S = null;

  // ------------------------------------------------------------ the formulas (C-017)
  function waveWait(lam, mu, c, cs, I) { // hours; returns {none, point, lo, hi, exact}
    const a = lam / mu, rho = a / c;
    if (!(rho < 1)) throw new ODM.ModelError(`utilization ${rho.toFixed(3)} is not below 1`);
    const C = ODM.erlangC(c, a), base = C / (c * mu - lam);
    const none = base * (1 + cs * cs) / 2;
    const b2 = base * ((1 + (I - 1) / rho) + cs * cs) / 2, b3 = base * ((1 + (I - 1) / C) + cs * cs) / 2;
    return { none, point: Math.sqrt(b2 * b3), lo: Math.min(b2, b3), hi: Math.max(b2, b3), exact: c === 1, rho };
  }
  // ------------------------------------------------------------ independent wave simulator
  function waveSizes(R, kind, mean) {
    if (kind === "fixed") return () => Math.max(1, Math.round(mean));
    if (kind === "mixed") { const w = Math.max(2, Math.round(2 * mean - 1)); return () => (R.u() < 0.5 ? 1 : w); }
    const p = 1 / mean; return () => Math.max(1, Math.ceil(Math.log(1 - R.u()) / Math.log(1 - p)));
  }
  function simWaves(lam, mu, c, cv, kind, mean, n, seed) {
    const R = ODM.rng(seed), size = waveSizes(R, kind, mean);
    // pilot: the real mean wave size, so the order rate is exactly lam
    let s = 0; const P = 20000; for (let i = 0; i < P; i++) s += size(); const ex = s / P;
    const rateB = lam / ex, free = new Float64Array(c), waits = new Float64Array(n);
    let t = 0, i = 0, sx = 0, sx2 = 0, nb = 0;
    while (i < n) { t += R.exp(1 / rateB); const k = size(); sx += k; sx2 += k * k; nb++;
      for (let q = 0; q < k && i < n; q++, i++) { let j = 0; for (let m = 1; m < c; m++) if (free[m] < free[j]) j = m;
        const st = Math.max(t, free[j]); free[j] = st + R.work(1 / mu, cv); waits[i] = st - t; } }
    return { waits, I: sx2 / sx };
  }

  register({ id: "stress", key: "", title: "Waves and stress tests", group: "How we know it works", render(el) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">After IS2 · making the model survive real behavior</span><h1>Orders that come in waves, and companies that break the rules</h1>
      <p class="lede">The real footwear warehouse created 32,634 orders in only 768 different minutes, up to 594 at once. The model assumed orders arrive one at a time. This page shows the new formula for waves (C-017), lets you test it live, and reports a new benchmark of 40 sealed companies built to break the model's assumptions on purpose (C-018).</p></section>
      <div id="st-body"></div>`;
    const body = $("#st-body", el);
    tabs(body, ["The wave formula", "Try it live", "Stress benchmark", "Held-out test of the formula"], (i, pane) => [math, lab, bench, heldout][i](pane), "stress");
  } });

  // ------------------------------------------------------------ tab 1
  function math(el) {
    el.innerHTML = `<h2>Why waves cause waiting the old formula cannot see</h2>
      <p>Picture 6 orders printed at the same instant. Even if the crew is idle, the sixth order waits for the five in front of it. The old formula (E2) only knows how uneven the <i>gaps</i> between orders are. When orders share a timestamp, that idea breaks.</p>
      <h3>Step 1: one number for how wave-like arrivals are</h3>
      <p>Group orders that share a timestamp into waves. If a wave holds X orders, the <b>wave size</b> (batch index) is</p>
      <div class="eq"><div class="display">$$I_b=\\frac{E[X^2]}{E[X]}$$</div></div>
      <p>It equals 1 when orders come one at a time and k when every wave has exactly k orders. Big or uneven waves push it up, because the formula weights each wave by its own size: an order is more likely to be in a big wave.</p>
      <h3>Step 2: one worker, derived exactly</h3>
      <p>An order in a wave waits for two things:</p>
      <ol><li><b>Work already there when its wave arrives.</b> Treat the whole wave as one big job and use the Pollaczek-Khinchine formula for one worker.</li>
        <li><b>Orders ahead of it in its own wave.</b> A randomly chosen order sits in a wave of size k with chance proportional to k, and is equally likely to be in any spot, so on average there are \\((I_b-1)/2\\) orders in front of it.</li></ol>
      <p>Adding the two and simplifying:</p>
      <div class="eq"><div class="display">$$W_q=\\frac{1}{\\mu(1-\\rho)}\\left[\\frac{\\rho\\,(1+c_s^2)}{2}+\\frac{I_b-1}{2}\\right]$$</div></div>
      <p>With \\(I_b=1\\) this is the textbook formula, which is a good check. Matching it to E2 gives the arrival unevenness that makes E2 exact for one worker:</p>
      <div class="eq"><div class="display">$$c_a^2=1+\\frac{I_b-1}{\\rho}$$</div></div>
      <h3>Step 3: crews (an approximation, labeled so)</h3>
      <p>With several workers there is no exact formula. Two bounds come from how a wave meets the crew:</p>
      <div class="grid g2x"><div class="card"><h4>Low bound (b2)</h4><p class="small">Use the one-worker answer, \\(c_a^2=1+(I_b-1)/\\rho\\). Too low for big crews, because it scales the in-wave delay down.</p></div>
        <div class="card"><h4>High bound (b3)</h4><p class="small">Assume every wave meets a fully busy crew, so the orders ahead of you are cleared at the whole crew's speed: \\(c_a^2=1+(I_b-1)/C(c,a)\\). Too high when workers are often idle.</p></div></div>
      <p>The model uses the <b>geometric mean</b> of the two waits, \\(\\sqrt{W_{b2}\\,W_{b3}}\\). At one worker \\(C=\\rho\\), so both bounds and the mean collapse to the exact formula. The geometric mean was chosen on an 81-case practice grid, then tested once on held-out cases (last tab).</p>
      <h3>Step 4: lines</h3>
      <p>The wave station's effective arrival unevenness is passed down the line by the same linking equation as before (C-009). This is the weakest piece: the station right after a wave station can be off by a lot (see the held-out tab).</p>
      ${explain("How the wave formula is built, from one worker (exact) to crews (approximate).", "The new input is one number, the wave size \\(I_b\\), measured from timestamps. Everything else is the model you already know.", "model/batch.py; docs/CHANGELOG.md C-017.")}`;
  }

  // ------------------------------------------------------------ tab 2
  function lab(el) {
    el.innerHTML = `<p>Pick a station and a wave pattern. Your browser simulates it order by order with its own code, then compares the result with the old formula (waves ignored) and the new one.</p>
      <div class="controls">
        <div class="ctl"><label for="w-lam">Orders per hour</label><input id="w-lam" type="number" value="24" min="1" step="1"></div>
        <div class="ctl"><label for="w-mu">Orders per worker-hour</label><input id="w-mu" type="number" value="10" min="0.5" step="0.5"></div>
        <div class="ctl"><label for="w-c">Workers</label><input id="w-c" type="number" value="3" min="1" max="20" step="1"></div>
        <div class="ctl"><label for="w-cv">Work unevenness (cv)</label><input id="w-cv" type="number" value="1" min="0.2" max="2" step="0.1"></div>
        <div class="ctl"><label for="w-kind">Wave pattern</label><select id="w-kind"><option value="geometric">Random sizes (geometric)</option><option value="fixed">Fixed size</option><option value="mixed">Half singles, half big waves</option></select></div>
        <div class="ctl"><label for="w-mean">Average wave size</label><input id="w-mean" type="number" value="4" min="1" max="20" step="0.5"></div>
        <div class="ctl"><label for="w-n">Orders to simulate</label><select id="w-n"><option>100000</option><option selected>300000</option><option>1000000</option></select></div>
        <div class="ctl"><button id="w-go" class="btn" type="button">Run the simulation</button></div></div>
      <div id="w-out"></div>`;
    $("#w-go", el).onclick = async () => {
      const g = (id) => +$(id, el).value, out = $("#w-out", el);
      const lam = g("#w-lam"), mu = g("#w-mu"), c = Math.round(g("#w-c")), cv = g("#w-cv"), kind = $("#w-kind", el).value, mean = g("#w-mean"), n = g("#w-n");
      if (!(lam / (c * mu) < 1)) { out.innerHTML = `<div class="note">The workers are busy ${fmt.pct(lam / (c * mu), 0)} of the time. At 100% or more the line grows forever, so the model refuses to answer. Add workers or lower the order rate.</div>`; return; }
      out.innerHTML = `<p class="muted">Simulating ${fmt.int(n)} orders...</p>`; await sleep(30);
      const sim = simWaves(lam, mu, c, cv, kind, mean, n, 20261204), bm = ODM.batchMeans(Array.from(sim.waits));
      const f = waveWait(lam, mu, c, cv, sim.I), err = (x) => x / bm.mean - 1;
      const t = f.exact ? ODM.tost(bm.mean, bm.se, bm.df, f.point, 0.05 * f.point) : null;
      out.innerHTML = `<div class="grid g4">
          <div class="card stat"><span class="v">${fmt.min(bm.mean)}</span><span class="l">simulated wait in line (± ${fmt.min(1.96 * bm.se)})</span></div>
          <div class="card stat"><span class="v">${fmt.min(f.point)}</span><span class="l">new formula (${f.exact ? "exact, one worker" : "crew approximation"}): ${fmt.spct(err(f.point))}</span></div>
          <div class="card stat"><span class="v">${fmt.min(f.none)}</span><span class="l">old formula, waves ignored: ${fmt.spct(err(f.none))}</span></div>
          <div class="card stat"><span class="v">${fmt.n(sim.I, 2)}</span><span class="l">wave size \\(I_b\\) measured from the simulated waves</span></div></div>
        <div id="w-ch"></div>
        ${legend([["Simulation", "var(--sim)"], ["New formula", "var(--model)"], ["Old formula", "var(--ink3)"]])}
        ${f.exact ? `<div class="card"><h4>Equivalence test (TOST) at ±5%</h4><p>${chip(t.equivalent, "Equivalent within ±5%", "Not shown equivalent")} p = ${fmt.p(t.p)}. One worker is the case where the formula is exact, so it should pass whenever enough orders are simulated.</p></div>`
          : `<div class="card"><h4>Crew check</h4><p>For crews the formula is an approximation. The two bounds were ${fmt.min(f.lo)} and ${fmt.min(f.hi)}; the simulation ${bm.mean >= f.lo && bm.mean <= f.hi ? "fell between them" : "fell outside them"}. On the held-out grid the median error was 4.5%.</p></div>`}
        ${explain("One simulated station fed by waves, compared with two formulas.", "The closer a bar is to the green simulation bar, the better. Waves add waiting that the old formula cannot see, so it usually lands far too low.", "Browser simulation (views_d.js, its own code); formulas from model/batch.py ported to JavaScript.")}`;
      bars($("#w-ch", out), { cats: ["Wait in line (minutes)"], series: [{ name: "Simulation", color: "var(--sim)", values: [bm.mean * 60] }, { name: "New formula", color: "var(--model)", values: [f.point * 60] }, { name: "Old formula", color: "var(--ink3)", values: [f.none * 60] }], height: 220, yf: (v) => v.toFixed(1), tf: (v) => v.toFixed(2) + " min" });
      UI.typeset(out);
    };
  }

  // ------------------------------------------------------------ tab 3
  async function bench(el) {
    el.innerHTML = `<p class="muted">Loading results...</p>`;
    try { if (!S) S = await (await fetch("stress.json")).json(); } catch (e) { el.innerHTML = `<div class="note">Could not load stress.json.</div>`; return; }
    const H = S.hypotheses, BV = S.by_violation, pass = Object.values(H).filter((h) => h.pass).length;
    const val = (k, h) => (k === "S2" ? "p = " + fmt.p(h.value) : k === "S4" ? (h.value >= 0 ? "+" : "") + h.value : fmt.pct(h.value, 0));
    el.innerHTML = `<div class="grid g4">
        <div class="card stat"><span class="v">${pass}/4</span><span class="l">pre-registered rules passed</span></div>
        <div class="card stat"><span class="v">${S.n}</span><span class="l">sealed companies; ${S.n - S.n_clean} broke at least one assumption, ${S.n_clean} broke none (a control)</span></div>
        <div class="card stat"><span class="v">${S.m1_near}/${S.n}</span><span class="l">near-best plans, refined model (old model ${S.m0_near}, rule of thumb ${S.rule_near})</span></div>
        <div class="card stat"><span class="v">${fmt.pct(S.wave_err_m1, 0)}</span><span class="l">median time error on wave companies with C-017 (without: ${fmt.pct(S.wave_err_m0, 0)})</span></div></div>
      <h2>What breaks</h2>
      <p>The IS2 benchmark's companies followed the model's own assumptions. Here each company's true behavior was drawn to break them: <b>waves</b> (orders released in batches), <b>rush hours</b> (the order rate swings up and down each hour), <b>lognormal work times</b> (more very long tasks than the model's gamma shape), and <b>absences</b> (each worker misses some days). The model still saw only a 30,000-order history through the real pipeline, and never saw which rules were broken.</p>
      <p>Two versions were graded on the same companies: the frozen IS2 model (<b>old</b>, waves ignored) and the <b>refined</b> model with C-017, which measures the wave size from the history's timestamps.</p>
      <h2>Scorecard</h2>
      ${table(["ID", "Claim", "Result", "Pass if", ""], Object.entries(H).map(([k, h]) => [k, esc(h.criterion) + (h.detail ? `<br><span class="small muted">${esc(h.detail)}</span>` : ""), val(k, h), esc(h.pass_if), chip(h.pass)]))}
      <div class="note"><b>Rules first.</b> These rules were committed to git (${esc(S.prereg_commit)}) before the sealed companies were run, and the run happened once. Nothing in the model changed because of these results.</div>
      <h2>By what was broken</h2>
      <p>Median error in time through the line, and near-best plans, for each kind of violation. A company can be in more than one row.</p>
      ${table(["Violation", "Companies", "Time error, old", "Time error, refined", "Near-best, old", "Near-best, refined", "Near-best, rule of thumb"], Object.entries(BV).map(([g, v]) => [esc(g), v.companies, fmt.pct(v.M0_total_err, 1), fmt.pct(v.M1_total_err, 1), `${v.M0_near_best}/${v.companies}`, `${v.M1_near_best}/${v.companies}`, `${v.rule_near_best}/${v.companies}`]), { align: ["", "r", "r", "r", "r", "r", "r"] })}
      <div id="sb-ch"></div>${legend([["Old model", "var(--ink3)"], ["Refined model", "var(--model)"]])}
      ${explain("Median error in predicted time through the line, by what each company broke.", "Lower is better. Waves are where C-017 should help; elsewhere the two versions should be about equal, because the refined model reduces to the old one when the measured wave size is 1.", "results/stress_sealed.json (analysis/stress_benchmark.py).")}
      ${S.findings ? `<h2>What it found</h2>${S.findings.map((f) => `<p>${f}</p>`).join("")}` : ""}`;
    const ks = Object.keys(BV);
    bars($("#sb-ch", el), { cats: ks, series: [{ name: "Old model", color: "var(--ink3)", values: ks.map((k) => BV[k].M0_total_err * 100) }, { name: "Refined model", color: "var(--model)", values: ks.map((k) => BV[k].M1_total_err * 100) }], height: 260, yf: (v) => v.toFixed(0) + "%", tf: (v) => v.toFixed(1) + "%", yl: "Median time error" });
  }

  // ------------------------------------------------------------ tab 4
  async function heldout(el) {
    el.innerHTML = `<p class="muted">Loading results...</p>`;
    try { if (!S) S = await (await fetch("stress.json")).json(); } catch (e) { el.innerHTML = `<div class="note">Could not load stress.json.</div>`; return; }
    const C = S.c017;
    el.innerHTML = `<p>Before the formula was used anywhere, it was tested once on cases it had never seen, with pass rules committed first (commit ${esc(C.prereg_commit)}). Result: <b>${esc(C.score)}</b>.</p>
      <h3>H1: one worker, where the formula should be exact</h3>
      ${table(["Arrivals", "Wave size I", "Formula (min)", "Simulated (min)", "Difference", "TOST p", ""], C.H1.map((r) => [esc(r.batches), fmt.n(r.I, 2), fmt.n(r.theory * 60, 2), fmt.n(r.sim * 60, 2), fmt.spct(r.rel, 1), fmt.p(r.p), chip(r.pass_)]), { align: ["", "r", "r", "r", "r", "r", ""] })}
      <h3>H2: crews of 4 to 8, 36 cases</h3>
      <div id="ho-ch"></div>
      ${explain("Median absolute error of each way of handling waves for crews, across 36 held-out cases.", `Ignoring waves was off by ${fmt.pct(C.H2.median_abs_none, 0)}. The method the model uses was off by ${fmt.pct(C.H2.median_abs, 1)} (90th percentile ${fmt.pct(C.H2.p90_abs, 1)}), and beat ignoring waves in ${fmt.pct(C.H2.beats_none, 0)} of cases.`, "results/c017_heldout.json.")}
      <h3>H3: eight three-station lines</h3>
      <p>Time through the whole line: median error <b>${fmt.pct(C.H3.median_abs_total, 1)}</b> (ignoring waves: ${fmt.pct(C.H3.median_abs_total_ignoring, 0)}). Waits at stations after the wave station: <b>${fmt.pct(C.H3.median_abs_downstream, 1)}</b>, just inside the 20% limit.</p>
      <div class="note"><b>Weak point, found after the results.</b> The station right after a wave station can be off by up to +103% when the wave station is lightly loaded: the linking equation passes too much of the wave pattern down the line. Total time stays accurate because the first station dominates. Fixing it needs a new derivation and its own test.</div>`;
    const M = [C.H2.median_abs_none, C.H2.median_abs_b2, C.H2.median_abs_b3, C.H2.median_abs];
    bars($("#ho-ch", el), { cats: ["Ignoring waves", "Low bound b2", "High bound b3", "Geometric mean"], series: [{ name: "Median error", color: "var(--model)", values: M.map((x) => x * 100) }], height: 240, yf: (v) => v.toFixed(0) + "%", tf: (v) => v.toFixed(1) + "%" });
  }
})();
