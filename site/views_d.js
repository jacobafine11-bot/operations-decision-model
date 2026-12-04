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
      <p class="lede">The real footwear warehouse created 32,634 orders in only 768 different minutes, up to 594 at once. The model assumed orders arrive one at a time. This page shows the new formula for waves (C-017), lets you test it live, reports a benchmark of companies built to break the model's assumptions on purpose (C-018), the failure that benchmark exposed, its fix (C-019), and a fresh replication.</p></section>
      <div id="st-body"></div>`;
    const body = $("#st-body", el);
    tabs(body, ["The wave formula", "Try it live", "Stress benchmark", "The failure and the fix (C-019)", "Held-out test of the formula"], (i, pane) => [math, lab, bench, fix, heldout][i](pane), "stress2");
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
      <h3>Step 4: lines (C-019)</h3>
      <p>What leaves the wave station is not the effective unevenness from Step 2: that number only exists to make the wait formula come out right, and it blows up for idle crews (the "failure and fix" tab tells that story). Instead, the model passes on the stream's <b>long-run clumpiness</b> \\(I_b\\): a stable station sends on as many orders as it receives, so over long periods the waves are still there. The station right after the wave station blends two pictures, with the weights the linking equation already uses:</p>
      <div class="eq"><div class="display">$$W_q=W_{\\text{smoothed}}^{\\;\\rho_w^2}\\;\\cdot\\;W_{\\text{intact}}^{\\;1-\\rho_w^2}$$</div></div>
      <p>If the wave station is idle (\\(\\rho_w\\) near 0) the waves reach the next station intact. If it is busy (\\(\\rho_w\\) near 1) it smooths them out. There is no fitted constant. Stations further down use the linking equation as before.</p>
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
        ${explain("One simulated station fed by waves, compared with two formulas.", "The closer a formula bar is to the simulation bar, the better. Waves add waiting that the old formula cannot see, so it usually lands far too low.", "Browser simulation (views_d.js, its own code); formulas from model/batch.py ported to JavaScript.")}`;
      bars($("#w-ch", out), { cats: ["Wait in line (minutes)"], series: [{ name: "Simulation", color: "var(--sim)", values: [bm.mean * 60] }, { name: "New formula", color: "var(--model)", values: [f.point * 60] }, { name: "Old formula", color: "var(--ink3)", values: [f.none * 60] }], height: 220, yf: (v) => v.toFixed(1), tf: (v) => v.toFixed(2) + " min" });
      UI.typeset(out);
    };
  }

  // ------------------------------------------------------------ tab 3
  async function load(el) {
    if (S) return true;
    el.innerHTML = `<p class="muted">Loading results...</p>`;
    try { S = await (await fetch("stress.json")).json(); return true; } catch (e) { el.innerHTML = `<div class="note">Could not load stress.json.</div>`; return false; }
  }
  async function bench(el) {
    if (!(await load(el))) return;
    el.innerHTML = `<p>The IS2 benchmark's companies followed the model's own assumptions. Here each company's true behavior was drawn to break them: <b>waves</b> (orders released in batches), <b>rush hours</b> (the order rate swings up and down each hour), <b>lognormal work times</b> (more very long tasks than the model's gamma shape), and <b>absences</b> (each worker misses some days). The model still saw only a 30,000-order history through the real pipeline, and never saw which rules were broken. Two versions were graded on the same companies: the frozen IS2 model (<b>old</b>, waves ignored) and the <b>refined</b> model, which measures the wave size from timestamps.</p>
      <div id="sb-sets"></div>`;
    tabs($("#sb-sets", el), ["Replication: 40 new companies (C-017 + C-019)", "First sealed run (C-017 only)"], (i, pane) => drawSet(pane, i === 0 ? S.replication : S.sealed, i === 0), "stress-set");
  }
  function drawSet(el, R, isRep) {
    const H = R.hypotheses, BV = R.by_violation, pass = Object.values(H).filter((h) => h.pass).length;
    const val = (k, h) => (k === "S2" ? "p = " + fmt.p(h.value) : k === "S4" ? (h.value >= 0 ? "+" : "") + h.value : fmt.pct(h.value, 0));
    el.innerHTML = `<div class="grid g4">
        <div class="card stat"><span class="v">${pass}/4</span><span class="l">pre-registered rules passed</span></div>
        <div class="card stat"><span class="v">${R.m1_near}/${R.n}</span><span class="l">near-best plans, refined model (old model ${R.m0_near}, rule of thumb ${R.rule_near})</span></div>
        <div class="card stat"><span class="v">${fmt.pct(R.wave_err_m1, 0)}</span><span class="l">median time error on wave companies, refined (old: ${fmt.pct(R.wave_err_m0, 0)})</span></div>
        <div class="card stat"><span class="v">${fmt.spct(R.worst_over_m1, 0)}</span><span class="l">worst overprediction of time by the refined model</span></div></div>
      ${isRep ? `<div class="note"><b>Why a replication.</b> The first sealed run exposed a defect (next tab over). After fixing it, re-scoring the same companies would not be a test, because their answers were already known. So 40 companies no test had ever touched were made and run once, with the same rules (committed first, ${esc(R.prereg_commit)}).</div>`
        : `<div class="note"><b>This run exposed a defect.</b> In 4 companies the refined model overpredicted time by +114% to +65,377%. See "The failure and the fix". The scores below are exactly as they came out.</div>`}
      <h3>Scorecard</h3>
      ${table(["ID", "Claim", "Result", "Pass if", ""], Object.entries(H).map(([k, h]) => [k, esc(h.criterion) + (h.detail ? `<br><span class="small muted">${esc(h.detail)}</span>` : ""), val(k, h), esc(h.pass_if), chip(h.pass)]))}
      <h3>By what was broken</h3>
      <p>Median error in time through the line, and near-best plans, for each kind of violation. A company can be in more than one row.</p>
      ${table(["Violation", "Companies", "Time error, old", "Time error, refined", "Near-best, old", "Near-best, refined", "Near-best, rule of thumb"], Object.entries(BV).map(([g, v]) => [esc(g), v.companies, fmt.pct(v.M0_total_err, 1), fmt.pct(v.M1_total_err, 1), `${v.M0_near_best}/${v.companies}`, `${v.M1_near_best}/${v.companies}`, `${v.rule_near_best}/${v.companies}`]), { align: ["", "r", "r", "r", "r", "r", "r"] })}
      <div class="sbch"></div>${legend([["Old model", "var(--ink3)"], ["Refined model", "var(--model)"]])}
      ${explain("Median error in predicted time through the line, by what each company broke.", "Lower is better. Waves are where the refinement should help; with random arrivals the two versions agree, because the measured wave size is 1. Absences hurt both versions equally: the order history does not record who was at work, so the model assumes full crews.", `results/stress_${isRep ? "replication" : "sealed"}.json (analysis/stress_benchmark.py).`)}`;
    const ks = Object.keys(BV);
    bars($(".sbch", el), { cats: ks, series: [{ name: "Old model", color: "var(--ink3)", values: ks.map((k) => BV[k].M0_total_err * 100) }, { name: "Refined model", color: "var(--model)", values: ks.map((k) => BV[k].M1_total_err * 100) }], height: 260, yf: (v) => v.toFixed(0) + "%", tf: (v) => v.toFixed(1) + "%", yl: "Median time error" });
  }

  // ------------------------------------------------------------ tab: C-019
  const big = (x) => (Math.abs(x) >= 9 ? `${fmt.int(x + 1)}× too high` : fmt.spct(x, 0));
  const bigAbs = (x) => (x >= 9 ? `${fmt.int(x + 1)}× off` : fmt.pct(x, 1));
  async function fix(el) {
    if (!(await load(el))) return;
    const F = S.c019, Hh = F.hypotheses, RS = S.rescore;
    const vh = (k, h) => (k === "H1" ? fmt.spct(h.value, 0) : fmt.pct(h.value, k === "H4" ? 0 : 1));
    el.innerHTML = `<h2>What broke</h2>
      <p>In the first sealed run, four companies had a wave station staffed by a big crew that was mostly idle. The C-017 line rule passed down an "effective unevenness" built to make the wait formula come out right at the wave station. That number divides by the chance an order has to wait, which is almost 0 for an idle crew, so it exploded. At company S50 the next station's true wait was 4.3 minutes. The model predicted 6,770 minutes.</p>
      <p>The C-017 held-out test never had a lightly loaded wave station, so it could not catch this. That was a gap in the test's design, and it is recorded in the journal as one.</p>
      <h2>The fix</h2>
      <p>Pass on the stream's long-run clumpiness instead of the effective unevenness, and let the next station blend "waves smoothed out" with "waves intact" by how busy the wave station is (formula in the first tab). It was picked from five candidates on 72 practice lines, then tested once.</p>
      <h2>Held-out test: ${esc(F.score)}</h2>
      <p>${F.lines} new three-station lines, wave crews of 3 to 30 at loads from 0.2 to 0.9, rules committed first (${esc(F.prereg_commit)}).</p>
      ${table(["ID", "Claim", "Result", "Pass if", ""], Object.entries(Hh).map(([k, h]) => [k, esc(h.what), vh(k, h), esc(h.pass_if), chip(h.pass)]))}
      <p class="small muted">For comparison, the C-017 rule on the same lines: next-station median error ${fmt.pct(F.reference.C017_next_median, 0)}, worst ${big(F.reference.C017_next_max)}.</p>
      <h3>Why H4 failed</h3>
      ${table(["Wave-station load", "Lines", "New rule wins", "New rule, median error", "C-017 rule, median error"], Object.entries(F.by_load).map(([k, v]) => [k, v.lines, `${v.wins}/${v.lines}`, fmt.pct(v.new_median, 1), bigAbs(v.old_median)]), { align: ["r", "r", "r", "r", "r"] })}
      <div class="note"><b>Honest reading.</b> The new rule removes the explosions entirely and wins whenever the wave station is not very busy. At 90% load it predicts the next station about 40% too high, because it still gives 19% weight to "waves intact" when a busy station has already smoothed them out. Changing that weight now would be tuning to this test, so it is left for a new derivation and a new test. C-019 stays the default because a 40% overprediction in one corner beats predictions that are off by a factor of a thousand.</div>
      <h3>The first sealed set, re-scored (descriptive, not a test)</h3>
      <p>Worst overprediction ${fmt.spct(RS.worst_total_err_new, 0)} (was ${big(RS.worst_total_err_old_M1)}); wave companies' median time error ${fmt.pct(RS.waves_median_err.old_M1, 0)} → ${fmt.pct(RS.waves_median_err.new, 0)}; near-best plans ${RS.near_best_new} of 40 (C-017 alone: ${RS.near_best_old_M1}, because in one company the explosion had pushed toward the right plan by accident).</p>
      ${explain("The defect found by the stress benchmark, the fix, and the fix's own pre-registered test.", "Read the scorecard first, then the load table: it shows exactly where the fix works and where it does not.", "results/c019_dev.json, c019_heldout.json, stress_sealed_rescored.json; docs/PREREGISTRATION_C019.md; CHANGELOG C-019.")}`;
  }

  // ------------------------------------------------------------ tab 4
  async function heldout(el) {
    if (!(await load(el))) return;
    const C = S.c017;
    el.innerHTML = `<p>Before the formula was used anywhere, it was tested once on cases it had never seen, with pass rules committed first (commit ${esc(C.prereg_commit)}). Result: <b>${esc(C.score)}</b>.</p>
      <h3>H1: one worker, where the formula should be exact</h3>
      ${table(["Arrivals", "Wave size I", "Formula (min)", "Simulated (min)", "Difference", "TOST p", ""], C.H1.map((r) => [esc(r.batches), fmt.n(r.I, 2), fmt.n(r.theory * 60, 2), fmt.n(r.sim * 60, 2), fmt.spct(r.rel, 1), fmt.p(r.p), chip(r.pass_)]), { align: ["", "r", "r", "r", "r", "r", ""] })}
      <h3>H2: crews of 4 to 8, 36 cases</h3>
      <div id="ho-ch"></div>
      ${explain("Median absolute error of each way of handling waves for crews, across 36 held-out cases.", `Ignoring waves was off by ${fmt.pct(C.H2.median_abs_none, 0)}. The method the model uses was off by ${fmt.pct(C.H2.median_abs, 1)} (90th percentile ${fmt.pct(C.H2.p90_abs, 1)}), and beat ignoring waves in ${fmt.pct(C.H2.beats_none, 0)} of cases.`, "results/c017_heldout.json.")}
      <h3>H3: eight three-station lines</h3>
      <p>Time through the whole line: median error <b>${fmt.pct(C.H3.median_abs_total, 1)}</b> (ignoring waves: ${fmt.pct(C.H3.median_abs_total_ignoring, 0)}). Waits at stations after the wave station: <b>${fmt.pct(C.H3.median_abs_downstream, 1)}</b>, just inside the 20% limit.</p>
      <div class="note"><b>Weak point, found after the results.</b> The station right after a wave station could be off by up to +103% when the wave station was lightly loaded. The stress benchmark later showed it could be far worse with big idle crews. Fixed by C-019 (previous tab).</div>`;
    const M = [C.H2.median_abs_none, C.H2.median_abs_b2, C.H2.median_abs_b3, C.H2.median_abs];
    bars($("#ho-ch", el), { cats: ["Ignoring waves", "Low bound b2", "High bound b3", "Geometric mean"], series: [{ name: "Median error", color: "var(--model)", values: M.map((x) => x * 100) }], height: 240, yf: (v) => v.toFixed(0) + "%", tf: (v) => v.toFixed(1) + "%" });
  }
})();
