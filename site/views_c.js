/* views_c.js: Benchmark, Uncertainty ranges, Real data, Verification, Journal, Sources. */
(function () {
  "use strict";
  const { $, $$, esc, fmt, chip, table, explain, register, tabs, line, bars, scatter, legend, hist, histChart, ranges, md, sleep } = UI;
  const M = window.ODM;
  const SETS = [["sealed", "Sealed, original"], ["hard_sealed", "Sealed, hard decisions"], ["dev", "Development, original"], ["hard_dev", "Development, hard decisions"]];
  const cardVal = (c) => (c.value == null ? "n/a" : c.id === "P2" || c.id === "D1" || c.id === "D3" ? fmt.pct(c.value, 0) : fmt.pct(c.value, 1));

  // ================================================================= BENCHMARK
  register({ id: "benchmark", key: "08", title: "Benchmark: 160 companies", group: "How we know it works", render(el, D) {
    const B = D.bench, sealed = [...B.sealed.rows, ...B.hard_sealed.rows];
    const exact = sealed.filter((r) => r.pick === r.best).length;
    const diag = (k) => ["sealed", "hard_sealed"].reduce((a, s) => a + Object.values(B[s].scores).reduce((x, b) => x + (b.diag[k] || 0), 0), 0);
    el.innerHTML = `<section class="hero"><span class="eyebrow">Proving it across many operations</span><h1>The 160-company benchmark</h1>
      <p class="lede">One mock company proves little. So the project generated 160 made-up companies with known answer keys, from 2 to 250 workers, and ran each one through the full pipeline: order history, validation gate, estimates, predictions and decision. Then it graded every decision against the true value of every possible plan, found by re-simulating the true operation.</p></section>
      <div class="grid g4"><div class="card stat"><span class="v">${exact}/80</span><span class="l">sealed companies: model picked the exact best plan</span></div>
        <div class="card stat"><span class="v">80/80</span><span class="l">sealed companies: model's plan was near-best</span></div>
        <div class="card stat"><span class="v">${diag("heuristic_near_best")}/80</span><span class="l">a fixed rule of thumb was near-best</span></div>
        <div class="card stat"><span class="v">${diag("close_calls")}/80</span><span class="l">close calls: runner-up within 10% of the best</span></div></div>
      <h2>How the test was built</h2>
      <div class="grid g2x"><div class="card"><h4>Two size bands</h4><p class="small">Band S: 2 to 100 workers, 2 to 6 stations. Band L: 100 to 250 workers, 3 to 7 stations. One bottleneck at 80% to 93% busy, work variability cv 0.3 to 1.5, costs and hours drawn at random.</p></div>
        <div class="card"><h4>Four candidate changes, 16 plans</h4><p class="small">A process change at the bottleneck, automation at the bottleneck, a hire at the bottleneck, and a change at the second-busiest station. A budget sometimes makes automation unaffordable.</p></div>
        <div class="card"><h4>What the model saw</h4><p class="small">Only what a real engagement would have: a 30,000-order history from the true operation, run through the gate and estimator, plus crew sizes and costs from the owner. Never the true speeds, variability or arrival rate.</p></div>
        <div class="card"><h4>What counted as the truth</h4><p class="small">Waits: the true operation simulated 4 × 200,000 orders. Plan values: the true operation re-simulated before and after each of the 16 plans with the same random orders. Doing nothing is worth exactly zero.</p></div></div>
      <div class="note"><b>Development vs. sealed.</b> Companies 0 to 19 in each band were for development: results could be inspected and the model fixed. Companies 20 to 39 were sealed: generated and run exactly once, after the model was frozen. Two amendments, both committed before the sealed runs, fixed the <i>test</i>: a "hard decisions" set was added because a rule of thumb could pass the original, and the truth was made more precise near capacity. The model itself was not changed during the benchmark.</div>
      <h2>Scorecards</h2><p class="muted">Pass rules written before any company was generated.</p><div id="bk-cards"></div>
      <h2>Prediction: total time through the line</h2>${legend([["Band S (2 to 100 workers)", "var(--model)"], ["Band L (100 to 250 workers)", "var(--sim)"]])}<div id="bk-sc"></div>
      ${explain("Each dot is one company. Predicted time from arrival to done, against the true time from 800,000 simulated orders.", "Dots on the dashed line are perfect predictions. The model's median error is 0.4% to 1.3% across the sets.", "results/benchmark_*.json; analysis/benchmark.py.")}
      <h2>Decisions: did acting on the model pay off?</h2>${legend([["Model's chosen plan", "var(--model)"], ["Rule of thumb: process change at the bottleneck alone", "var(--ink3)"]])}<div id="bk-dec"></div>
      ${explain("For each sealed company, the true value of the model's plan and of the rule-of-thumb plan, as a share of the true best plan's value.", "100% means the plan was the best possible. The model sits at or near 100% for every company. The rule of thumb often falls far short, and sometimes loses money.", "True plan values from re-simulation with common random numbers.")}
      <h2>Every company</h2><div class="controls" style="max-width:520px"><div class="ctl"><label for="bk-set">Set</label><select id="bk-set">${SETS.map(([k, n]) => `<option value="${k}">${n}</option>`).join("")}</select></div><div class="ctl"><label for="bk-band">Band</label><select id="bk-band"><option value="all">Both</option><option value="S">S</option><option value="L">L</option></select></div></div>
      <p class="small muted">Click a company to see all 16 plans.</p><div id="bk-tbl"></div><div id="bk-one"></div>
      <h2>What the benchmark found</h2><ol class="steps">
        <li><b>Estimation error is amplified near capacity.</b> The one failed criterion (band L, hard set, station waits 23.8% vs. a 15% limit) involved four stations at 88% to 95% busy. With the true inputs their median error was 5.7%; with estimated inputs, 23.8%. This led to the uncertainty ranges (C-011).</li>
        <li><b>Decisions are robust to station-level errors.</b> Errors largely cancel when comparing before and after a change, which is why every decision criterion passed even where station waits missed.</li>
        <li><b>One real model limit.</b> A steady crew far down a line (6 workers, 89% busy, cv 0.33, fifth station) is under-predicted by about 31% even with true inputs.</li>
        <li><b>The honest limit of the whole test.</b> The made-up companies follow the model's own assumptions. The benchmark proves the decision logic and the pipeline; real data tests the assumptions.</li></ol>`;
    $("#bk-cards", el).innerHTML = `<div class="tablewrap"><table><thead><tr><th>ID</th><th>Criterion</th><th>Pass if</th>${SETS.flatMap(([k, n]) => ["S", "L"].map((b) => `<th class="r">${n.replace(", ", "<br>")}<br>band ${b}</th>`)).join("")}</tr></thead><tbody>${B.sealed.scores.S.card.map((c, i) => `<tr><td class="mono">${c.id}</td><td style="min-width:15em">${esc(c.criterion)}</td><td class="mono">${esc(c.pass_if)}</td>${SETS.flatMap(([k]) => ["S", "L"].map((b) => { const x = B[k].scores[b].card[i]; return `<td class="r">${cardVal(x)}<br>${x.value == null ? `<span class="chip info">Not applicable</span>` : chip(x.pass)}</td>`; })).join("")}</tr>`).join("")}</tbody></table></div>
      <p class="small muted">P3 is not applicable in band L of the original development set: no station there had a true wait of a minute or more, because large crews rarely make anyone wait. Amendment 1 recorded this before the sealed runs.</p>`;
    const all = SETS.flatMap(([k]) => B[k].rows.map((r) => ({ ...r, set: k })));
    scatter($("#bk-sc", el), { points: all.map((r) => ({ x: r.tt, y: r.pt_, color: r.band === "S" ? "var(--model)" : "var(--sim)", r: 4, tip: `${r.band}${r.idx} (${r.set.replace("_", " ")}), ${r.workers} workers<br>true ${fmt.n(r.tt, 2)} min, predicted ${fmt.n(r.pt_, 2)} min (${fmt.spct(r.pt_ / r.tt - 1)})` })), diag: true, xlog: true, ylog: true, x: [Math.min(...all.map((r) => r.tt)) * 0.8, Math.max(...all.map((r) => r.tt)) * 1.2], y: [Math.min(...all.map((r) => r.tt)) * 0.8, Math.max(...all.map((r) => r.tt)) * 1.2], xl: "True time through the line (min, log scale)", yl: "Predicted (min, log)", xf: (v) => v, yf: (v) => v, height: 330 });
    const rule = "Process change at bottleneck";
    const dec = sealed.map((r, i) => { const ruleV = (r.plans.find((p) => p[0] === rule) || [0, 0])[1]; return { i, r, m: r.bv > 0 ? r.pv / r.bv : 1, h: r.bv > 0 ? ruleV / r.bv : 1, ruleV }; });
    dec.sort((a, b) => a.h - b.h);
    line($("#bk-dec", el), { series: [{ name: "Model", color: "var(--model)", pts: dec.map((d, k) => [k + 1, d.m]), dotsOnly: true, r: 3.5 }, { name: "Rule of thumb", color: "var(--ink3)", pts: dec.map((d, k) => [k + 1, Math.max(-1, d.h)]), dotsOnly: true, r: 3.5 }],
      hlines: [{ y: 1, color: "var(--pass)", dash: true, width: 1, label: "best possible" }, { y: 0, color: "var(--ink3)", width: 1 }], x: [0, 81], y: [-1, 1.15], xl: "Sealed companies, sorted by how well the rule of thumb did", yl: "Share of best plan's true value",
      yf: (v) => (v * 100).toFixed(0) + "%", tf: (v) => fmt.pct(v, 0), txf: (k) => { const d = dec[k - 1]; return d ? `${d.r.band}${d.r.idx}: best ${fmt.money(d.r.bv)}/yr` : ""; }, height: 300 });
    const drawTbl = () => { const set = $("#bk-set", el).value, band = $("#bk-band", el).value, rows = B[set].rows.filter((r) => band === "all" || r.band === band);
      $("#bk-tbl", el).innerHTML = table(["Company", "Workers", "Stations", "Orders/hr", "Total time, true vs predicted", "Model's pick", "True best", "Pick's true value"], rows.map((r) => [`${r.band}${r.idx}`, r.workers, r.stations, fmt.n(r.lam, 1), `${fmt.n(r.tt, 2)} vs ${fmt.n(r.pt_, 2)} min (${fmt.spct(r.pt_ / r.tt - 1)})`, esc(r.pick), r.pick === r.best ? chip(true, "Same") : esc(r.best), fmt.money(r.pv)]), { align: ["", "r", "r", "r", "r", "", "", "r"], rowAttr: (i) => `class="click" data-k="${set}:${rows[i].band}:${rows[i].idx}"` });
      $$("#bk-tbl tr.click", el).forEach((tr) => (tr.onclick = () => { $$("#bk-tbl tr", el).forEach((x) => x.classList.remove("sel")); tr.classList.add("sel"); const [s, b, i] = tr.dataset.k.split(":"); const r = B[s].rows.find((x) => x.band === b && x.idx === +i);
        $("#bk-one", el).innerHTML = `<h3>${b}${i}: all 16 plans, true value vs. model's estimate</h3>` + table(["Plan", "True value per year", "Model's estimate", ""], r.plans.map((p) => [esc(p[0]), fmt.money(p[1]), p[2] == null ? "n/a" : fmt.money(p[2]), p[0] === r.pick ? `<span class="chip info">Model's pick</span>` : ""]), { align: ["", "r", "r", ""] }) + `<p class="small muted">Promised gross savings ${fmt.money(r.prom)}, delivered ${fmt.money(r.deliv)}.</p>`;
        $("#bk-one", el).scrollIntoView({ behavior: "smooth", block: "nearest" }); })); };
    $("#bk-set", el).onchange = drawTbl; $("#bk-band", el).onchange = drawTbl; drawTbl();
  } });

  // ================================================================= UNCERTAINTY RANGES
  register({ id: "ranges", key: "09", title: "Uncertainty ranges", group: "How we know it works", render(el, D) {
    const C1 = D.coverage.r1, C2 = D.coverage.r2, A = D.approx;
    const row = (lab, k, n) => [lab, `${fmt.pct(C1.pooled[k])} (${C1.pooled[k + "_n"]})`, chip(C1.verdict[k.toUpperCase()]), `${fmt.pct(C2.pooled[k])} (${C2.pooled[k + "_n"]})`, chip(C2.verdict[k.toUpperCase()])];
    el.innerHTML = `<section class="hero"><span class="eyebrow">How sure is each number?</span><h1>Uncertainty ranges</h1>
      <p class="lede">A prediction built from a sample of data is uncertain, and near capacity the uncertainty is large: at 93% busy, a 1% error in a measured work speed moves the predicted wait by about 15%. So every prediction carries a 90% range. A 90% range is only honest if it contains the truth about 90% of the time. This page shows the test of that.</p></section>
      <h2>Two rounds of testing</h2>
      ${table(["Criterion", "Pass rule", "Round 1", "", "Round 2, after the fix", ""], [["Station waits contain the truth (true wait at least 0.1 min)", "82% to 97%", ...row("", "c1").slice(1)], ["Time through the whole line contains the truth", "82% to 97%", ...row("", "c2").slice(1)], ["Near-capacity stations (88%+ busy) contain the truth", "at least 75%", ...row("", "c3").slice(1)]], { align: ["", "", "r", "", "r", ""] })}
      <p><b>Round 1</b> (80 fresh companies) failed on station waits: only 73.4% of ranges held the truth. The diagnosis: ranges were too narrow at quiet stations, where sampling error is tiny but the formula's own approximation error (about 6%) remains. Downstream stations, which use the line approximation, covered only 69%.</p>
      <p><b>The fix</b> (journal C-012): add the formula's measured error to every range, 5.5% at the first station and 11.5% downstream. Those two numbers were measured only on development companies. <b>Round 2</b> ran on 80 different fresh companies and passed all three criteria.</p>
      <h2>Every station range, round 2</h2>${legend([["Range contained the truth", "var(--model)"], ["Range missed the truth", "var(--fail)"]])}<div id="rg-ch"></div>
      ${explain("Each vertical line is one station's 90% range, divided by the true wait, so the truth sits at 1. These are the 183 stations the pass rule counts (true wait at least 0.1 minute), sorted by how busy they are.", "A range that crosses the line at 1 contained the truth. Ranges grow wider to the right, near capacity, which is the point: the model knows when it knows less.", "results/coverage2.json; analysis/coverage.py; truth from 4 × 200,000 simulated orders per company.")}
      <h2>The formula's own error, measured on development companies</h2>${legend([["First station", "var(--model)"], ["Downstream stations", "var(--sim)"]])}<div id="rg-h"></div>
      ${explain(`Log error of the predicted wait with the <i>true</i> inputs, at ${A.first.n} first stations and ${A.down.n} downstream stations across ${A.companies} development companies.`, `Centered on zero means the formula is unbiased (mean ${fmt.n(A.first.mean, 3)} and ${fmt.n(A.down.mean, 3)}). The spreads, ${fmt.pct(A.first.sd)} and ${fmt.pct(A.down.sd)}, became the approximation term in every range.`, "results/approx_error.json; analysis/approx_error.py.")}`;
    const pts = C2.pts.slice().sort((a, b) => a[0] - b[0]);
    ranges($("#rg-ch", el), { items: pts.map((p, i) => ({ lo: p[1], mid: p[2], hi: p[3], color: p[4] ? "var(--model)" : "var(--fail)", tip: `utilization ${fmt.pct(p[0], 0)}, station ${p[5] + 1}<br>range ${fmt.n(p[1], 2)} to ${fmt.n(p[3], 2)} × truth` })), ylog: true, y: [0.4, 2.5], yticks: [0.5, 0.75, 1, 1.5, 2], yf: (v) => v + "×", xticks: [], hlines: [{ y: 1, color: "var(--ink)", width: 1.5 }], xl: `${pts.length} stations, least busy (left) to most busy (right)`, yl: "Range ÷ true wait", height: 300, w: 2 });
    const f = A.st.filter((s) => s[0] === 0).map((s) => s[3]), d = A.st.filter((s) => s[0] > 0).map((s) => s[3]);
    const hb = (xs) => hist(xs, 20, -0.4, 0.4); const b1 = hb(f), b2 = hb(d);
    bars($("#rg-h", el), { cats: b1.map((b) => (b.lo + 0.02).toFixed(2)), series: [{ name: "First station", color: "var(--model)", values: b1.map((b) => b.n) }, { name: "Downstream", color: "var(--sim)", values: b2.map((b) => b.n) }], xl: "log(predicted / true wait)", yl: "Stations", yf: (v) => v, height: 240 });
  } });

  // ================================================================= REAL DATA
  register({ id: "realdata", key: "10", title: "Real-data tests", group: "How we know it works", render(el, D) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">Out of the simulator, into real records</span><h1>Real-data tests</h1>
      <p class="lede">Simulations can only test whether the equations are computed right. Whether the model's assumptions hold in a real business needs real data. Each test below had its rules committed before any prediction was compared with reality, and each was run once.</p></section>
      <div class="grid g3"><div class="card"><span class="eyebrow">Round 1 · November 17</span><h4>Bank call center</h4><p class="small">417,149 real calls. ${chip(false, "1 of 6")}</p></div>
      <div class="card"><span class="eyebrow">Round 2 · November 19</span><h4>Footwear warehouse</h4><p class="small">140 products, 32,634 orders. ${chip(true, "2 of 3")}</p></div>
      <div class="card"><span class="eyebrow">Round 2 · November 19</span><h4>Machining job shop</h4><p class="small">225 work orders, 2,567 operations. <span class="chip warn">1 of 2</span></p></div></div>`;
    tabs(el, ["Warehouse", "Factory", "Call center", "Wave arrivals"], (i, p) => [rWare, rFact, rBank, rWave][i](p, D), "real");
  } });
  function rWare(p, D) {
    const R = D.real2["R-A"], ex = R.extra;
    p.innerHTML = `<h3 style="margin-top:0">Does the best-stock-level rule deliver the availability it promises?</h3>
      <p>Weekly demand for 140 products at a footwear manufacturer's warehouse. The rule (E3) set each product's stock level from 21 calibration weeks; then it was scored on 19 weeks it had never seen. "Delivered" is the share of product-weeks where stock covered demand (2,660 product-weeks).</p>
      ${legend([["Delivered by the model's rule", "var(--real)"], ["Simple baseline: past demand percentile", "var(--ink3)"]])}<div id="w-ch"></div>
      ${table(["ID", "Target", "Delivered", "Pass band", "Verdict", "Baseline", "Slow movers", "Regular"], R.card.map((c) => [c.id, fmt.pct(c.target, 0), `<b>${fmt.pct(c.realized)}</b>`, `${fmt.pct(c.band[0], 0)} to ${fmt.pct(c.band[1], 0)}`, chip(c.pass), fmt.pct(ex[c.id].empirical_quantile_baseline), fmt.pct(ex[c.id].lumpy), fmt.pct(ex[c.id].regular)]), { align: ["", "r", "r", "r", "", "r", "r", "r"] })}
      <div class="note"><b>Why the 80% target failed.</b> Weekly demand here is strongly skewed (median skewness 1.43). The 38 products with roughly symmetric demand delivered 80.3% at the 80% target, right on. The 102 skewed products delivered 88.5%: the bell-curve rule overstocks them. The fix is a skewed demand model (such as gamma), which must be tested on data not used here.</div>
      ${explain("Promised availability vs. what the rule actually delivered on unseen weeks.", "Points on the dashed line keep their promise. At 90% and 95%, the levels businesses usually target, the rule delivers. At 80% it overshoots because of skew.", "Mendeley Data, Order Picking Dataset from a Warehouse of a Footwear Manufacturing Company, CC BY 4.0. results/real2.json.")}`;
    const ch = $("#w-ch", p);
    scatter(ch, { points: R.card.flatMap((c) => [{ x: c.target, y: c.realized, color: "var(--real)", r: 7, tip: `${c.id}: target ${fmt.pct(c.target, 0)}, delivered ${fmt.pct(c.realized)}` }, { x: c.target, y: ex[c.id].empirical_quantile_baseline, color: "var(--ink3)", r: 5, hollow: true, tip: `baseline: ${fmt.pct(ex[c.id].empirical_quantile_baseline)}` }]), diag: true, x: [0.75, 1], y: [0.75, 1], xticks: [0.75, 0.8, 0.85, 0.9, 0.95, 1], yticks: [0.75, 0.8, 0.85, 0.9, 0.95, 1], xf: (v) => (v * 100).toFixed(0) + "%", yf: (v) => (v * 100).toFixed(0) + "%", xl: "Promised availability", yl: "Delivered on unseen weeks", height: 300 });
    const svg = ch.querySelector("svg"); // pass bands
  }
  function rFact(p, D) {
    const R = D.real2["R-C"];
    p.innerHTML = `<h3 style="margin-top:0">Does the routing math predict workload in a real job shop?</h3>
      <p>A machining job shop's production log (Levy, 2014). The traffic equation (E1) learned routing shares from 126 calibration work orders and predicted how many operations each machine would do for 99 test work orders.</p>
      ${table(["ID", "Criterion", "Result", "Verdict"], [["R-C1", "Median error of operations per machine (machines with 20+ operations)", `${fmt.pct(R.card[0].value)} (need 20% or less)`, chip(false)], ["R-C2", "Predicted busiest machine is in the observed top 2", `Predicted ${esc(R.card[1].predicted_busiest)}; observed top 2: ${R.card[1].observed_top2.map(esc).join(", ")}`, chip(true)]])}
      ${legend([["Predicted operations", "var(--model)"], ["Observed operations", "var(--real)"]])}<div id="f-ch"></div>
      <div class="note"><b>Why R-C1 failed, and what it teaches.</b> The data ends on 31 March, so test orders that started in March were cut off mid-route: 7.1 recorded operations each, against 13.8 for calibration orders, and only 22% reached Packing (40% in calibration). The model predicted full routes, so it over-predicted most at end-of-route steps (Packing +104%, Quality Check +59%). That is a flaw in how the test was designed, recorded as a failure: next time, compare only work that had time to finish.</div>
      ${explain("Operations per machine: predicted from routing shares vs. what the test orders actually did.", "The bottleneck call was right. The counts are too high mostly at the end of the route, the signature of data cut off before orders finished.", "Levy, D. (2014). Production Analysis with Process Mining Technology. 4TU.ResearchData. results/real2.json.")}`;
    const t = R.table.slice().sort((a, b) => b.observed_ops - a.observed_ops);
    bars($("#f-ch", p), { cats: t.map((r) => r.resource.replace(" - ", ": ").replace("Turning & Milling", "Turn/Mill")), series: [{ name: "Predicted", color: "var(--model)", values: t.map((r) => r.predicted_ops) }, { name: "Observed", color: "var(--real)", values: t.map((r) => r.observed_ops) }], rot: true, yl: "Operations", yf: (v) => v, tf: (v) => fmt.n(v, 1), height: 330 });
  }
  function rBank(p, D) {
    const B = D.bank, h = B.byhour.slice(1);
    p.innerHTML = `<h3 style="margin-top:0">The first real test: 417,149 calls at a bank call center (1999)</h3>
      <p>Each busy weekday hour was one test case: the model got that hour's measured arrival rate, service times, agent count and give-up rate, and predicted average wait and the share who hung up. January to June was used to choose the model version; July to December was the blind test, run once.</p>
      <div class="note"><b>The biggest finding came before the blind test: headcount is not capacity.</b> Agents counted as on duty were available for calls only about 38% of the time (after-call work, outbound calls, breaks). Using headcount, every model version was off by a factor of about 18. An effective-capacity measure, written down as an amendment before the blind test, cut that to about 2. For a small business planning by headcount, this is the input most likely to be wrong.</div>
      <h3>Blind test scorecard (frozen model: Erlang A with effective agents)</h3>
      ${table(B.holdout[0], B.holdout.slice(1).map((r) => r.map((c, i) => (i === 4 ? chip(c === "PASS") : esc(c)))))}
      <h3>Wait by hour of day, blind half</h3>${legend([["Observed wait", "var(--real)"], ["Predicted wait", "var(--model)"]])}<div id="b-ch"></div>
      ${explain("Average time callers waited each hour, actual vs. predicted, over the six blind months.", "The model is about twice too pessimistic and misses the shape across the day (rank correlation 0.24, needed 0.70).", "Technion SEE Center, Anonymous Bank data. docs/REAL_DATA_VALIDATION.md.")}
      <h3>Why it failed (diagnosis, written after the result)</h3><ol class="steps">
        <li>The bias was visible during model selection (calibration median ratio 1.74), but the selection score measured only the size of errors, not their direction. Lesson: the selection score must penalize bias, like the scorecard does.</li>
        <li>Leading hypothesis: the effective-capacity measure counts busy agents during the moments a line exists, and lines form precisely when fewer agents are free. It samples the worst moments of each hour, understates capacity, and makes every prediction pessimistic. That is testable and is first for the next round.</li>
        <li>It was also the wrong kind of operation: callers hang up, warehouse orders do not. So round 2 used a real warehouse and a real factory.</li></ol>
      <p class="small muted">What this does and does not mean: the equations remain verified against simulation. What failed is measuring a call center's effective capacity from its records, which the equations take as an input. The July to December half is retired and will never again be used as a blind test.</p>
      <details><summary>Model selection on January to June (12 candidates)</summary>${table(B.phase1[0], B.phase1.slice(1).map((r) => r.map(esc)))}</details>
      <details><summary>Results by load</summary>${table(B.byload[0], B.byload.slice(1).map((r) => r.map(esc)))}</details>`;
    bars($("#b-ch", p), { cats: h.map((r) => r[0] + ":00"), series: [{ name: "Observed", color: "var(--real)", values: h.map((r) => +r[2]) }, { name: "Predicted", color: "var(--model)", values: h.map((r) => +r[3]) }], yl: "Average wait (seconds)", yf: (v) => v, tf: (v) => fmt.n(v, 0) + " s", height: 270 });
  }
  function rWave(p, D) {
    const W = D.wave, R = D.real2["R-A"];
    p.innerHTML = `<h3 style="margin-top:0">A real warehouse does not get orders at random</h3>
      <p>The model assumes orders arrive at random. The warehouse data says otherwise: ${fmt.int(W.orders)} orders were created in only ${fmt.int(W.distinct_minutes)} distinct minutes, up to ${W.max_batch} at once. Half of all batches held ${W.batch_sizes[0]} or more orders. This warehouse releases work in picking waves.</p>
      ${legend([["Orders created per 15 minutes", "var(--real)"]])}<div id="wv-ch"></div>
      ${explain("Orders created in each 15-minute block over one working week (February 6 to 10, 2023, 7:00 to 19:00).", "Random arrivals would look like a fairly even fuzz. Instead there are tall spikes and long empty gaps.", "Mendeley warehouse order data; data/public/warehouse_orders.csv.")}
      <h3>The statistical check, every month</h3><p>For random (Poisson) arrivals, the variance of orders per block equals the mean, a ratio of 1. Here it is 85 to 288.</p>
      ${table(["Month", "Blocks", "Mean per block", "Variance ÷ mean", "p-value"], R.arrival_checks.map((r) => [r.month, r.blocks, fmt.n(r.mean, 2), `<b>${fmt.n(r.var_to_mean, 0)}</b>`, r.p < 1e-10 ? "below 10⁻¹⁰" : fmt.p(r.p)]), { align: ["", "r", "r", "r", "r"] })}
      <div class="note"><b>What this changes.</b> For a wave-based distributor, waits are driven by batch size, not by random bunching. The next model change is batch arrivals, to be tested on fresh data. This is also what to look for first at the Syosset distributor.</div>`;
    const wk = W.week;
    bars($("#wv-ch", p), { cats: wk.map((x) => x[0]), series: [{ name: "Orders", color: "var(--real)", values: wk.map((x) => x[1]) }], yl: "Orders per 15 min", yf: (v) => v, height: 250 });
  }

  // ================================================================= VERIFICATION
  const LAYER_NOTES = {
    "Layer 0: the statistical tests, tested": "Before any test judged the model, the tests were judged: against independent versions of the same decision and against data built to pass and to fail.",
    "Layer 1: closed form vs. textbook values": "Each formula reproduces known textbook values exactly, and reduces to simpler formulas in the limits where it should.",
    "Layer 2: independent second computations": "Each result recomputed a second, independent way: a matrix solve vs. iteration, a recursion vs. a direct sum, a formula vs. a million-draw brute force, a formula vs. a simulation.",
    "Layer 3a: exact theory vs. simulation (TOST equivalence)": "Exact formulas against a simulator that shares no code with them. Equivalent means TOST rejected 'off by 5% or more' at α = 0.05.",
    "Layer 3b: approximations and findings": "Approximations are held to stated tolerances and never claimed as proven. Findings are kept even when the model loses.",
    "Unit invariance: hours vs. minutes": "Every answer must be identical whether time is measured in hours or minutes. This catches unit mistakes like the one found in a published rule (D2b).",
    "Decision layer: E5–E7 behavior": "The decision equations behave sensibly: the bottleneck is found, fixing it beats fixing elsewhere, and doing nothing is never outranked by a losing plan.",
    "Guardrails: invalid inputs must raise": "Bad inputs must stop the model with a clear message instead of returning a confident wrong number.",
  };
  register({ id: "verify", key: "11", title: "Verification suite", group: "How we know it works", render(el, D) {
    const V = D.verification.tables;
    el.innerHTML = `<section class="hero"><span class="eyebrow">87 of 87 checks</span><h1>Verification suite</h1>
      <p class="lede">Every equation is checked three independent ways: against textbook values, against a second computation, and against a simulation that shares no code with it. The statistical tests are checked before they are used. The latest run is shown here in full, and a sample of checks can be re-run in your browser right now.</p></section>
      <p class="small muted">${md(D.verification.header.replace(/\`/g, ""))}</p>
      <div class="card"><h4>Re-run checks in your browser</h4><p class="small">Runs closed-form checks and three simulation checks with TOST, using the browser version of the model and simulator.</p><button class="btn" id="vr-run" type="button">Run checks now</button> <span class="busy" id="vr-st"></span><div id="vr-out"></div></div>`;
    tabs(el, Object.keys(V).map((k) => k.split(":")[0]), (i, p) => { const k = Object.keys(V)[i], t = V[k];
      p.innerHTML = `<h3 style="margin-top:0">${esc(k)}</h3><p>${LAYER_NOTES[k] || ""}</p>` + table(t[0], t.slice(1).map((r) => r.map((c) => (c === "PASS" ? chip(true) : c === "FAIL" ? chip(false) : c === "equivalent" ? chip(true, "Equivalent") : esc(c))))); }, "verify");
    $("#vr-run", el).onclick = async () => { const btn = $("#vr-run", el); btn.disabled = true; const out = [];
      const chk = (n, ok, d) => out.push([esc(n), chip(ok), esc(d)]);
      let r = M.mmc(2, 3, 1); chk("M/M/1 L = 2 (λ = 2, μ = 3)", Math.abs(r.L - 2) < 1e-12, `L = ${r.L.toFixed(6)}`);
      chk("Erlang C (c = 3, a = 2) = 4/9", Math.abs(M.erlangC(3, 2) - 4 / 9) < 1e-12, `C = ${M.erlangC(3, 2).toFixed(9)}`);
      chk("M/M/c with c = 1 equals M/M/1", Math.abs(M.mmc(2, 3, 1).Wq - 2 / (3 * 1)) < 1e-12, `Wq = ${M.mmc(2, 3, 1).Wq.toFixed(6)}`);
      chk("Variability factor at cv = 1 changes nothing", M.mmc(10, 4, 3, 1).Wq === M.mmc(10, 4, 3).Wq, "identical");
      chk("Burke: random in, exponential work, random out", Math.abs(M.departureScv(1, 1, 0.8, 1) - 1) < 1e-12, `Cd² = ${M.departureScv(1, 1, 0.8, 1).toFixed(12)}`);
      chk("Idle station passes arrivals through", Math.abs(M.departureScv(0.37, 0.6, 0, 1) - 0.37) < 1e-12, `Cd² = ${M.departureScv(0.37, 0.6, 0, 1).toFixed(12)}`);
      chk("Erlang A with θ → 0 equals Erlang C", Math.abs(M.erlangA(10, 4, 3, 1e-9).Wq - M.mmc(10, 4, 3).Wq) < 1e-6, `${M.erlangA(10, 4, 3, 1e-9).Wq.toFixed(9)} vs ${M.mmc(10, 4, 3).Wq.toFixed(9)}`);
      chk("Newsvendor symmetric costs: S* = mean", Math.abs(M.newsvendor(100, 20, 5, 5).S - 100) < 1e-6, `S* = ${M.newsvendor(100, 20, 5, 5).S.toFixed(4)}`);
      let thrown = false; try { M.mmc(5, 4, 1); } catch (e) { thrown = true; } chk("Unstable station is refused", thrown, thrown ? "raised an error" : "returned a number");
      for (const [l, m, c, n] of [[2, 3, 1, 600000], [10, 4, 3, 1500000], [20, 4, 6, 2500000]]) { $("#vr-st", el).textContent = `Simulating M/M/${c}...`; await sleep(20);
        const th = M.mmc(l, m, c), b = M.batchMeans(M.simCrew(l, m, c, 1, n, 42 + c).waits), T = M.tost(b.mean, b.se, 19, th.Wq, 0.05 * th.Wq);
        chk(`[sim] M/M/${c} wait (λ = ${l}, μ = ${m}), TOST ±5%`, T.equivalent, `theory ${th.Wq.toFixed(5)}, sim ${b.mean.toFixed(5)} ± ${(2.093 * b.se).toFixed(5)}, p = ${fmt.p(T.p)}`); }
      const pass = out.filter((r) => r[1].includes("pass")).length;
      $("#vr-out", el).innerHTML = `<p><b>${pass} of ${out.length} checks passed</b> in your browser.</p>` + table(["Check", "Result", "Detail"], out); btn.disabled = false; $("#vr-st", el).textContent = ""; };
  } });

  // ================================================================= JOURNAL
  register({ id: "journal", key: "12", title: "Fine-tuning journal", group: "The record", render(el, D) {
    const E = D.changelog.slice().sort((a, b) => +a.id.slice(2) - +b.id.slice(2));
    el.innerHTML = `<section class="hero"><span class="eyebrow">Every change, with its reason</span><h1>Fine-tuning journal</h1>
      <p class="lede">Every change to an equation, estimator or test is recorded here: what changed, the mechanism that explains why, and the test that triggered it. "Adjusted until the output matched" is not an allowed reason and does not appear.</p></section>
      ${table(["Entry", "What it was about", "Kind"], E.map((e) => [`<a href="#${e.id.toLowerCase()}" class="mono">${e.id}</a>`, esc(e.title), /FAIL|finding|Headcount/i.test(e.title) ? `<span class="chip warn">Finding</span>` : /Real-data|benchmark/i.test(e.title) ? `<span class="chip info">Test result</span>` : `<span class="chip pass">Model change</span>`]))}
      <div class="timeline" style="margin-top:2rem">${E.map((e) => `<div class="item" id="${e.id.toLowerCase()}"><span class="eyebrow">${e.id}</span><h3 style="margin:0.2rem 0 0.4rem">${esc(e.title)}</h3><div class="small">${md(e.body)}</div></div>`).join("")}</div>`;
    $$("a[href^='#c-']", el).forEach((a) => (a.onclick = (ev) => { ev.preventDefault(); document.getElementById(a.getAttribute("href").slice(1)).scrollIntoView({ behavior: "smooth" }); }));
  } });

  // ================================================================= SOURCES
  register({ id: "sources", key: "13", title: "Sources and data", group: "The record", render(el, D) {
    const refs = [
      "Brown, L., Gans, N., Mandelbaum, A., Sakov, A., Shen, H., Zeltyn, S., & Zhao, L. (2005). Statistical analysis of a telephone call center: A queueing-science perspective. <i>Journal of the American Statistical Association, 100</i>(469), 36–50. https://doi.org/10.1198/016214504000001808",
      "Burke, P. J. (1956). The output of a queuing system. <i>Operations Research, 4</i>(6), 699–704.",
      "Chromy, E., Misuth, T., & Kavacky, M. (2011). Erlang C formula and its use in the call centers. <i>Advances in Electrical and Electronic Engineering, 9</i>(1), 7–13.",
      "de Koster, R. (1994). Performance approximation of pick-to-belt orderpicking systems. <i>European Journal of Operational Research</i>, 558–573. https://doi.org/10.1016/0377-2217(94)90423-5",
      "Dixit, A. K., & Pindyck, R. S. (1994). <i>Investment under uncertainty</i>. Princeton University Press.",
      "González-Horta, F. A., Enríquez-Caldera, R. A., Ramírez-Cortés, J. M., Martínez-Carballido, J., & Buenfil-Alpuche, E. (2011). Mathematical model for the optimal utilization percentile in M/M/1 systems: A contribution about knees in performance curves. In <i>ADAPTIVE 2011</i>.",
      "Harchol-Balter, M. (2013). <i>Performance modeling and design of computer systems: Queueing theory in action</i>. Cambridge University Press. https://doi.org/10.1017/CBO9781139226424",
      "Jackson, J. R. (1957). Networks of waiting lines. <i>Operations Research, 5</i>(4), 518–521. https://doi.org/10.1287/opre.5.4.518",
      "Kingman, J. F. C. (1961). The single server queue in heavy traffic. <i>Mathematical Proceedings of the Cambridge Philosophical Society, 57</i>(4), 902–904. https://doi.org/10.1017/S0305004100036094",
      "Little, J. D. C. (1961). A proof for the queuing formula: L = λW. <i>Operations Research, 9</i>(3), 383–387. https://doi.org/10.1287/opre.9.3.383",
      "Little, J. D. C. (2011). Little's Law as viewed on its 50th anniversary. <i>Operations Research, 59</i>(3), 536–549. https://doi.org/10.1287/opre.1110.0940",
      "Makridakis, S., Spiliotis, E., & Assimakopoulos, V. (2022). M5 accuracy competition: Results, findings, and conclusions. <i>International Journal of Forecasting</i>.",
      "Qin, Y., Wang, R., Vakharia, A. J., Chen, Y., & Seref, M. M. (2011). The newsvendor problem: Review and directions for future research. <i>European Journal of Operational Research, 213</i>(2), 361–374. https://doi.org/10.1016/j.ejor.2010.11.024",
      "Şimşit, Z. T., Günay, N. S., & Vayvay, Ö. (2014). Theory of constraints: A literature review. <i>Procedia: Social and Behavioral Sciences, 150</i>, 930–936. https://doi.org/10.1016/j.sbspro.2014.09.104",
      "Snyder, L. V., & Shen, Z.-J. M. (2019). <i>Fundamentals of supply chain theory</i> (2nd ed.). Wiley.",
      "Tadayonrad, Y., & Ndiaye, A. B. (2023). A new key performance indicator model for demand forecasting in inventory management considering supply chain reliability and seasonality. <i>Supply Chain Analytics, 3</i>, Article 100026.",
      "Tappia, E., Roy, D., Melacini, M., & De Koster, R. (2018). Integrated storage-order picking systems: Technology, performance models, and design insights. <i>European Journal of Operational Research</i>.",
      "Whitt, W. (1983). The queueing network analyzer. <i>Bell System Technical Journal, 62</i>(9), 2779–2815. https://doi.org/10.1002/j.1538-7305.1983.tb03204.x",
    ];
    const link = (s) => s.replace(/(https:\/\/\S+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
    el.innerHTML = `<section class="hero"><span class="eyebrow">References · APA 7</span><h1>Sources and data</h1>
      <p class="lede">The literature the model is built on, the public datasets it was tested on, and how the work was done.</p></section>
      <h2 style="margin-top:0">References</h2>${refs.map((r) => `<p class="ref">${link(r)}</p>`).join("")}
      <p class="small muted">A few entries still need volume and page numbers confirmed against the publisher before the final paper. Goldratt's <i>The Goal</i>, recommended by Prof. Gad Allon, will be cited once the edition is confirmed.</p>
      <h2>Datasets</h2>${table(["Dataset", "What it is", "Used for", "Source"], [
        ["Footwear warehouse orders (2023)", "Weekly demand for 140 products; 32,634 order creation times", "Stock-level test; wave-arrival finding", `<a href="https://data.mendeley.com/datasets/pf2w725pw3/1" target="_blank" rel="noopener">Mendeley Data</a>, CC BY 4.0`],
        ["Machining job shop (2012)", "2,567 operations across 225 work orders and 10 machines", "Routing and bottleneck test", `Levy, D. (2014). <a href="https://data.4tu.nl/datasets/12697997" target="_blank" rel="noopener">4TU.ResearchData</a>`],
        ["Anonymous Bank call center (1999)", "417,149 agent-seeking calls", "First blind real-data test", "Technion SEE Center (research use with acknowledgment; not redistributed)"],
        ["Tyler's Grill (2005)", "1,434 arrival times and 110 service times from one day", "Testing whether real arrivals are random", `simEd R package (Lawson & Leemis), <a href="https://CRAN.R-project.org/package=simEd" target="_blank" rel="noopener">CRAN</a>`],
        ["Made-up companies", "160 companies with known answer keys, 2 to 250 workers", "Benchmark and range tests", "Generated from fixed seeds; any company can be regenerated exactly"]])}
      <h2>How this was built</h2>
      <div class="grid g2"><div class="card"><h4>The code</h4><p class="small">The full model, simulators, statistical tests and data pipeline are written in Python in a private repository, with a verification suite of 87 checks and a record of every run. This site runs a JavaScript version of the model and simulators in your browser; it was checked against the Python version and matches it to machine precision.</p></div>
      <div class="card"><h4>Who did what</h4><p class="small">The research question, derivations, decisions about what to test and what each result means are my own. With course permission, the code was built with Claude (Anthropic), an AI model, so I could focus on the mathematics.</p></div></div>
      <h2>Glossary</h2>${table(["Term", "Meaning"], [["Utilization (ρ)", "Share of time a station's workers are busy"], ["Bottleneck", "The busiest station; it caps how many orders the operation can ship"], ["Coefficient of variation (cv)", "Standard deviation divided by mean; 1 for fully random work, smaller for steady work"], ["Steady state", "How the operation behaves on average once it has been running a while"], ["TOST", "Two one-sided tests: proves a difference is inside a margin"], ["Batch means", "Averaging long runs of correlated data in batches to get an honest standard error"], ["Pre-registration", "Writing down the pass rule before the test is run"], ["Sealed set", "Data or companies that are run once, after the model is frozen"], ["Common random numbers", "Using the same random orders before and after a change, so the difference reflects the change"], ["Newsvendor", "The rule for how much to stock when leftovers and shortages both cost money"]])}`;
  } });
})();
