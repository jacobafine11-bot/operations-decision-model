/* views_c.js: Benchmark, Uncertainty ranges, Real data, Verification, Journal, Sources. */
(function () {
  "use strict";
  const { $, $$, esc, fmt, chip, table, explain, register, tabs, line, bars, scatter, legend, hist, histChart, ranges, md, sleep } = UI;
  const M = window.ODM;
  const SETS = [["sealed", "Sealed, original"], ["hard_sealed", "Sealed, hard decisions"], ["dev", "Development, original"], ["hard_dev", "Development, hard decisions"]];
  const cardVal = (c) => (c.value == null ? "n/a" : c.id === "P2" || c.id === "D1" || c.id === "D3" ? fmt.pct(c.value, 0) : fmt.pct(c.value, 1));

  // ================================================================= BENCHMARK
  const CRIT_PLAIN = {
    P1: ["Typical error in the predicted time an order spends in the building, start to finish.", "The middle company's error. 1.3% means half the companies were predicted closer than 1.3%."],
    P2: ["Share of companies whose start-to-finish time was predicted within 20%.", "100% means no company was badly off."],
    P3: ["Typical error in the predicted wait at individual stations (only stations where orders really wait at least a minute).", "The hardest prediction: one station's wait. This is the one criterion that failed once."],
    D1: ["Share of companies where the plan the model chose was near-best: within 10% (or $2,000) of the true best plan's value.", "100% means following the model never left real money on the table."],
    D2: ["Typical money left on the table, as a share of the best plan's value.", "0% means the middle company lost nothing by trusting the model."],
    D3: ["Share of companies where the model's plan did not lose money.", "100% means the model never recommended something that cost more than it saved."],
    D4: ["Typical gap between the savings the model promised and the savings the change really delivered.", "4.8% means the model's promise was usually within about 5% of reality."],
  };
  register({ id: "benchmark", key: "08", title: "Benchmark", group: "How we know it works", render(el, D) {
    const B = D.bench, BS = D.bandstats, sealed = [...B.sealed.rows.map((r) => ({ ...r, set: "Original" })), ...B.hard_sealed.rows.map((r) => ({ ...r, set: "Hard decisions" }))];
    const exact = sealed.filter((r) => r.pick === r.best).length;
    const mix = (s) => Object.entries({ ...B[s].scores.S.diag.best_plan_mix }).reduce((o, [k, v]) => ((o[k] = (o[k] || 0) + v), o), Object.fromEntries(Object.entries(B[s].scores.L.diag.best_plan_mix)));
    const hmix = Object.entries(mix("hard_sealed")).sort((a, b) => b[1] - a[1]), omix = Object.entries(mix("sealed")).sort((a, b) => b[1] - a[1]);
    const COLS = [["sealed", "S", "Original, small"], ["sealed", "L", "Original, large"], ["hard_sealed", "S", "Hard, small"], ["hard_sealed", "L", "Hard, large"]];
    const pp = (p) => (p < 1e-5 ? "below 0.00001" : fmt.p(p));
    el.innerHTML = `<section class="hero"><span class="eyebrow">Proving it across many operations</span><h1>The benchmark: 80 sealed companies</h1>
      <p class="lede">One made-up company proves little. So the project made 80 more, from 2 to 250 workers, each with a secret answer key. The model saw only each company's order history, exactly as it would at a real business, and had to predict waits and pick the best plan. Then every prediction and every decision was graded against the truth.</p></section>
      <div class="grid g4"><div class="card stat"><span class="v">${exact}/80</span><span class="l">companies where the model picked the exact best plan</span></div>
        <div class="card stat"><span class="v">80/80</span><span class="l">companies where its plan was near-best</span></div>
        <div class="card stat"><span class="v">${BS.all.rule_near}/80</span><span class="l">where a simple rule of thumb was near-best</span></div>
        <div class="card stat"><span class="v">${fmt.money(BS.all.left_model_total)}</span><span class="l">total money left on the table by the model, across all 80 (rule of thumb: ${fmt.money(BS.all.left_rule_total)})</span></div></div>

      <h2>How the test works, step by step</h2>
      <ol class="steps">
        <li><b>Make a company with a secret answer key.</b> The computer draws its number of workers, stations, how fast each worker is, how uneven the work is, how many orders arrive, and its costs. These true numbers are hidden from the model.</li>
        <li><b>Give the model only an order history.</b> A simulator runs the true company for 30,000 orders and records when each order reached and left each station, like a real system export.</li>
        <li><b>The model estimates and predicts.</b> From that history alone it estimates each station's speed and arrival rate, predicts how long orders wait (E1, E2, C-009), and ranks all 16 possible plans in $ per year (E5 to E7).</li>
        <li><b>Find the truth by brute force.</b> The true company is simulated again with 800,000 orders to get the true waits, and simulated before and after each of the 16 plans to get each plan's true value.</li>
        <li><b>Grade it.</b> Compare predictions with true waits, and the model's chosen plan with the plan that was truly best.</li></ol>

      <div class="grid g2x">
        <div class="card"><h4>Two sizes of company</h4><p class="small"><b>Small (band S):</b> 2 to 100 workers, 2 to 6 stations. <b>Large (band L):</b> 100 to 250 workers, 3 to 7 stations. 20 companies of each size in each of the two sets below, so 40 small and 40 large.</p></div>
        <div class="card"><h4>Four possible changes, so 16 plans</h4><p class="small">Every company could make any combination of four changes (2 × 2 × 2 × 2 = 16 plans, including doing nothing):<br>1. <b>Process change at the bottleneck:</b> a cheap fix that speeds up the busiest station (like re-slotting).<br>2. <b>Automation at the bottleneck:</b> a big speed-up with a big price (like pick-to-light or a conveyor).<br>3. <b>Hire at the bottleneck:</b> about 10% more workers there, paid every year.<br>4. <b>A change at the second-busiest station:</b> a speed-up or a hire.</p></div>
        <div class="card"><h4>Original set vs. hard-decisions set</h4><p class="small">In the <b>original</b> set, the cheap process change at the bottleneck was part of the best plan in every company, so a lazy rule could do well. The <b>hard-decisions</b> set widens costs and benefits so every kind of answer wins somewhere: do nothing, hire, automate, or fix the second station. It is the tougher test.</p></div>
        <div class="card"><h4>The rule of thumb (no model involved)</h4><p class="small">What a sensible owner would do <b>without</b> the model: "Find my busiest station and make the cheap fix there. Nothing else." It does not use the model's output at all. It is the yardstick: if the math could not beat common sense, it would not be worth using.</p></div></div>
      <details><summary>Which plan was truly best, by set</summary><div class="grid g2x" style="margin-top:0.6rem"><div>${table(["Original set: true best plan", "Companies"], omix.map(([k, v]) => [esc(k), v]), { align: ["", "r"] })}</div><div>${table(["Hard set: true best plan", "Companies"], hmix.map(([k, v]) => [esc(k), v]), { align: ["", "r"] })}</div></div></details>

      <div class="note"><b>Was the model changed during the benchmark? No.</b> The equations were frozen before any sealed company existed. Before the sealed run, 60 practice companies (the development set) were run to check that the <i>test</i> worked. They showed two problems with the test, not the model: the original decisions were too easy (hence the hard set), and the "truth" for very busy stations was too noisy (hence 800,000 orders instead of 100,000). Both fixes were written down and committed before the sealed run. Then each sealed company was generated and run exactly once.</div>
      <details><summary>Show the development (practice) results</summary><p class="small muted">Practice runs that checked the test. The model was not changed because of them.</p><div id="bk-dev"></div></details>

      <h2>The scorecard</h2>
      <p>Seven criteria, each with a pass rule written down before any company was made. P criteria grade predictions; D criteria grade decisions.</p><div id="bk-cards"></div>

      <h2>Did acting on the model pay off?</h2>
      <p>For each company, the true value of the model's chosen plan is compared with the true value of the best possible plan, and with the true value of the rule of thumb.</p>
      ${legend([["Model", "var(--model)"], ["Rule of thumb", "var(--ink3)"]])}
      <div class="grid g2x"><div><h4>Companies with a near-best plan (out of 40)</h4><div id="bk-d1"></div></div><div><h4>Average share of the best plan's value captured</h4><div id="bk-d2"></div></div></div>
      ${explain("Left: in how many companies each approach landed within 10% of the best possible plan. Right: on average, what share of the best plan's yearly value each approach actually got.", "The model hit near-best in all 40 small and all 40 large companies and captured 97% to 100% of the available value. The rule of thumb was near-best in 12 small and 19 large companies and captured 23% and 63% on average, because in some companies it loses money.", "True plan values from re-simulating each company before and after each plan. results/benchmark_sealed.json, benchmark_hard_sealed.json.")}
      <h3>Two companies, worked through</h3>
      <div class="grid g2x">
        <div class="card"><h4>Company S24 (100 workers)</h4><p class="small">Each of the 16 plans was re-simulated to find what it really earns per year.</p>
          ${table(["Approach", "Plan it chose", "Real value per year"], [["Best possible", "Automate the bottleneck + process change", "$1,021,773"], ["The model", "Same plan", "<b>$1,021,773</b>"], ["Rule of thumb", "Process change only", "$156,673"]], { align: ["", "", "r"] })}
          <p class="small">The model captured 100% of the best value. The rule got 15% of it and left $865,100 a year on the table.</p></div>
        <div class="card"><h4>Company S30 (93 workers)</h4><p class="small">Here every change costs more than it saves.</p>
          ${table(["Approach", "Plan it chose", "Real value per year"], [["Best possible", "Do nothing", "$0"], ["The model", "Do nothing", "<b>$0</b>"], ["Rule of thumb", "Process change only", "-$16,514"]], { align: ["", "", "r"] })}
          <p class="small">The model correctly said "don't spend money." The rule would have lost $16,514 a year.</p></div></div>
      <p>The benchmark repeats this for all 80 companies. Two terms summarize it:</p>
      <ul><li><b>Near-best:</b> the plan's real value is within 10% (or $2,000) of the best possible plan. In S24 the rule was not near-best; the model was.</li>
        <li><b>Money left on the table:</b> best possible value minus the value of the plan you chose. In S24: $0 for the model, $865,100 for the rule.</li></ul>

      <h3>Is the model's advantage real, or luck?</h3>
      <p>A <b>p-value</b> answers: if the model were really no better than the rule of thumb, what is the chance we would still see a gap this big? Below 0.05 means the gap is real, not luck.</p>
      ${table(["Question", "Model", "Rule of thumb", "p-value", "What it means"], [
        ["Out of 40 <b>small</b> companies, how many got a near-best plan?", `<b>${BS.S.model_near}</b> of 40`, `${BS.S.rule_near} of 40`, pp(BS.S.mcnemar_p), "Real difference. In every small company where the two disagreed, the model was the one that was right."],
        ["Out of 40 <b>large</b> companies, how many got a near-best plan?", `<b>${BS.L.model_near}</b> of 40`, `${BS.L.rule_near} of 40`, pp(BS.L.mcnemar_p), "Real difference, same pattern."],
        ["Money left on the table, average per <b>small</b> company per year", `<b>${fmt.money(BS.S.left_model_mean)}</b>`, fmt.money(BS.S.left_rule_mean), pp(BS.S.wilcoxon_p), "The model leaves almost nothing; the rule leaves about $180,000 a year."],
        ["Money left on the table, average per <b>large</b> company per year", `<b>${fmt.money(BS.L.left_model_mean)}</b>`, fmt.money(BS.L.left_rule_mean), pp(BS.L.wilcoxon_p), "The model leaves nothing; the rule leaves about $206,000 a year."]], { align: ["", "r", "r", "r", ""] })}
      <p class="small muted">Tests used: McNemar exact test for the near-best counts and Wilcoxon signed-rank test for the money, both paired because the model and the rule are compared on the same company. The model also picked the <i>exact</i> best plan in ${BS.S.exact} of 40 small and ${BS.L.exact} of 40 large companies.</p>

      <h2>Small vs. large companies</h2>
      <p>Does the model work as well for a 6-person distributor as for a 200-person one? Each row tests the same thing in both size groups.</p>
      ${table(["Measure", "Small (2 to 100 workers)", "Large (100 to 250)", "Difference significant?", "What it means"], [
        ["Typical error, start-to-finish time", fmt.pct(BS.S.tt_med_abs), fmt.pct(BS.L.tt_med_abs), `Mann-Whitney p = ${fmt.p(D.bandstats.compare.tt_mw_p)}: yes`, "Both are very accurate, but large companies are predicted even more closely. In big crews almost nobody waits, so total time is mostly work time, which is easy to predict."],
        ["Start-to-finish time proven within ±5% (TOST on all companies' errors)", `p = ${pp(BS.S.tt_tost_p)}: proven`, `p = ${pp(BS.L.tt_tost_p)}: proven`, "", "For both sizes, the average prediction is statistically proven to be within 5% of the truth."],
        ["Companies predicted within 5%", `${BS.S.tt_within5} of 40`, `${BS.L.tt_within5} of 40`, "", "Small companies are harder: a few stations with real lines move the total."],
        ["Typical error, station waits (true wait at least 1 min)", `${fmt.pct(BS.S.sw_med)} (${BS.S.sw_n} stations)`, `${fmt.pct(BS.L.sw_med)} (${BS.L.sw_n} stations)`, `Mann-Whitney p = ${fmt.p(D.bandstats.compare.sw_mw_p)}: not quite`, "Big companies rarely make anyone wait a minute, so only 6 stations qualify; the ones that do are near capacity, where small measurement errors are amplified."],
        ["Exact best plan", `${BS.S.exact}/40`, `${BS.L.exact}/40`, `Fisher exact p = ${fmt.p(D.bandstats.compare.exact_fisher_p)}: no`, "Decision quality is the same for both sizes."],
        ["Promised vs. delivered savings, typical gap", fmt.pct(BS.S.promise_med), fmt.pct(BS.L.promise_med), "", "The model's dollar promise is accurate for both sizes."]])}
      <p class="small muted">These comparisons were computed after the sealed run from its stored results. They describe the results; they were not part of the pre-written pass rules.</p>

      <h2>Predicted vs. true time through the building</h2>${legend([["Small company", "var(--model)"], ["Large company", "var(--sim)"]])}<div id="bk-sc"></div>
      ${explain("Each dot is one sealed company. Across: the true average time an order spends from arriving to being finished, from 800,000 simulated orders. Up: what the model predicted from 30,000 orders of history.", "Dots on the dashed line are perfect predictions. Both axes are in minutes on a log scale, so small and large companies fit on one chart.", "results/benchmark_sealed.json, benchmark_hard_sealed.json.")}

      <h2>Every sealed company</h2>
      <div class="card small"><b>Reading the table.</b> <i>Company</i>: band and number (S23 = small company number 23). <i>Workers</i>: total staff. <i>Stations</i>: steps in its line. <i>Orders/hr</i>: true arrival rate. <i>Time in building</i>: true vs. predicted minutes from arrival to done. <i>Model's pick</i>: the plan the model chose. <i>True best</i>: the plan that was really best ("Same" if the model got it exactly). <i>Pick's true value</i>: what the model's plan really earns per year after its costs. Click a row to see all 16 plans.</div>
      <div class="controls" style="max-width:520px"><div class="ctl"><label for="bk-set">Set</label><select id="bk-set"><option value="sealed">Original</option><option value="hard_sealed">Hard decisions</option></select></div><div class="ctl"><label for="bk-band">Size</label><select id="bk-band"><option value="all">Both</option><option value="S">Small</option><option value="L">Large</option></select></div></div>
      <div id="bk-tbl"></div><div id="bk-one"></div>

      <h2>What the benchmark found</h2><ol class="steps">
        <li><b>The one failure: station waits in large companies near capacity</b> (hard set, 23.8% against a 15% limit). Four stations were 88% to 95% busy. With the true inputs the formula was off only 5.7%; with inputs estimated from 30,000 orders, 23.8%. Near capacity, a 1% error in measured speed becomes a 15% to 40% error in the wait. That finding led to the uncertainty ranges (see the Uncertainty ranges page).</li>
        <li><b>Decisions survive station-level errors.</b> Errors largely cancel when comparing before and after a change, which is why every decision criterion passed even where a station's wait was missed.</li>
        <li><b>One real limit of the formulas.</b> A steady crew far down a line (6 workers, 89% busy, very even work, fifth station) is under-predicted by about 31% even with true inputs.</li>
        <li><b>The limit of the whole test.</b> Made-up companies follow the model's own assumptions. The benchmark proves the decision logic and the pipeline; real data tests the assumptions.</li></ol>`;
    const cardTable = (sets) => `<div class="tablewrap"><table><thead><tr><th>ID</th><th>What it checks</th><th>Pass if</th>${sets.map(([s, b, n]) => `<th class="r">${n.replace(", ", "<br>")}</th>`).join("")}</tr></thead><tbody>${B.sealed.scores.S.card.map((c, i) => `<tr><td class="mono">${c.id}</td><td style="min-width:15em">${CRIT_PLAIN[c.id][0]}<br><span class="small muted">${CRIT_PLAIN[c.id][1]}</span></td><td class="mono" style="white-space:nowrap">${esc(c.pass_if)}</td>${sets.map(([s, b]) => { const x = B[s].scores[b].card[i]; return `<td class="r">${cardVal(x)}<br>${x.value == null ? `<span class="chip info">n/a</span>` : chip(x.pass)}</td>`; }).join("")}</tr>`).join("")}</tbody></table></div>`;
    $("#bk-cards", el).innerHTML = cardTable(COLS) + `<p><b>27 of 28 passed.</b> The one miss is P3 for large companies in the hard set, explained under "What the benchmark found".</p>`;
    $("#bk-dev", el).innerHTML = cardTable([["dev", "S", "Original, small"], ["dev", "L", "Original, large"], ["hard_dev", "S", "Hard, small"], ["hard_dev", "L", "Hard, large"]]) + `<p class="small muted">"n/a": no station in that group had a true wait of a minute or more, so P3 could not be measured. That discovery was itself one of the test fixes.</p>`;
    bars($("#bk-d1", el), { cats: ["Small", "Large"], series: [{ name: "Model", color: "var(--model)", values: [BS.S.model_near, BS.L.model_near] }, { name: "Rule of thumb", color: "var(--ink3)", values: [BS.S.rule_near, BS.L.rule_near] }], y: [0, 40], yticks: [0, 10, 20, 30, 40], yl: "Companies (of 40)", yf: (v) => v, tf: (v) => v + " of 40", height: 240 });
    bars($("#bk-d2", el), { cats: ["Small", "Large"], series: [{ name: "Model", color: "var(--model)", values: [BS.S.cap_model_mean, BS.L.cap_model_mean] }, { name: "Rule of thumb", color: "var(--ink3)", values: [BS.S.cap_rule_mean, BS.L.cap_rule_mean] }], y: [0, 1], yticks: [0, 0.25, 0.5, 0.75, 1], yl: "Share of best value", yf: (v) => (v * 100).toFixed(0) + "%", tf: (v) => fmt.pct(v, 1), height: 240 });
    const lo = Math.min(...sealed.map((r) => r.tt)) * 0.8, hi = Math.max(...sealed.map((r) => r.tt)) * 1.2;
    scatter($("#bk-sc", el), { points: sealed.map((r) => ({ x: r.tt, y: r.pt_, color: r.band === "S" ? "var(--model)" : "var(--sim)", r: 4.5, tip: `${r.band}${r.idx} (${r.set}), ${r.workers} workers<br>true ${fmt.n(r.tt, 2)} min, predicted ${fmt.n(r.pt_, 2)} min (${fmt.spct(r.pt_ / r.tt - 1)})` })), diag: true, xlog: true, ylog: true, x: [lo, hi], y: [lo, hi], xl: "True time in the building (minutes, log scale)", yl: "Predicted (minutes)", xf: (v) => v, yf: (v) => v, height: 330 });
    const drawTbl = () => { const set = $("#bk-set", el).value, band = $("#bk-band", el).value, rows = B[set].rows.filter((r) => band === "all" || r.band === band);
      $("#bk-tbl", el).innerHTML = table(["Company", "Workers", "Stations", "Orders/hr", "Time in building: true vs predicted", "Model's pick", "True best", "Pick's true value"], rows.map((r) => [`${r.band}${r.idx}`, r.workers, r.stations, fmt.n(r.lam, 1), `${fmt.n(r.tt, 2)} vs ${fmt.n(r.pt_, 2)} min (${fmt.spct(r.pt_ / r.tt - 1)})`, `<span style="display:inline-block;min-width:15em">${esc(r.pick)}</span>`, r.pick === r.best ? chip(true, "Same") : esc(r.best), fmt.money(r.pv) + "/yr"]), { align: ["", "r", "r", "r", "r", "", "", "r"], rowAttr: (i) => `class="click" data-k="${set}:${rows[i].band}:${rows[i].idx}"` });
      $$("#bk-tbl tr.click", el).forEach((tr) => (tr.onclick = () => { $$("#bk-tbl tr", el).forEach((x) => x.classList.remove("sel")); tr.classList.add("sel"); const [s, b, i] = tr.dataset.k.split(":"); const r = B[s].rows.find((x) => x.band === b && x.idx === +i);
        $("#bk-one", el).innerHTML = `<h3>${b}${i}: all 16 plans</h3><p class="small">True value: what the plan really earns per year after its costs, from re-simulation. Model's estimate: what the model predicted from 30,000 orders of history. Doing nothing is always worth exactly $0.</p>` + table(["Plan", "True value per year", "Model's estimate", ""], r.plans.map((p) => [esc(p[0]), fmt.money(p[1]), p[2] == null ? "n/a" : fmt.money(p[2]), p[0] === r.pick ? `<span class="chip info">Model's pick</span>` : p[0] === r.best ? `<span class="chip pass">True best</span>` : ""]), { align: ["", "r", "r", ""] }) + (r.prom != null ? `<p class="small muted">For the model's pick: promised gross savings ${fmt.money(r.prom)} per year, delivered ${fmt.money(r.deliv)}.</p>` : "");
        $("#bk-one", el).scrollIntoView({ behavior: "smooth", block: "nearest" }); })); };
    $("#bk-set", el).onchange = drawTbl; $("#bk-band", el).onchange = drawTbl; drawTbl();
  } });

  // ================================================================= UNCERTAINTY RANGES
  register({ id: "ranges", key: "09", title: "Uncertainty ranges", group: "How we know it works", render(el, D) {
    const C1 = D.coverage.r1, C2 = D.coverage.r2, A = D.approx;
    const row = (lab, k) => [lab, `${fmt.pct(C1.pooled[k])} (${C1.pooled[k + "_n"]})`, chip(C1.verdict[k.toUpperCase()]), `${fmt.pct(C2.pooled[k])} (${C2.pooled[k + "_n"]})`, chip(C2.verdict[k.toUpperCase()])];
    el.innerHTML = `<section class="hero"><span class="eyebrow">How sure is each number?</span><h1>Uncertainty ranges</h1>
      <p class="lede">The model never sees a company's true numbers. It estimates them from a limited order history, so every prediction could be a little off. Instead of one number, the model gives a range it is 90% sure contains the truth. This page tests whether those ranges can be trusted.</p></section>

      <h2 style="margin-top:0">What a 90% range is, with an example</h2>
      <p>At Harbor Supply, the model predicts an 18.8-minute wait at picking, with a 90% range of <b>15.7 to 23.9 minutes</b>. That means: given how much data the estimate came from, the model is 90% sure the true wait is somewhere in there.</p>
      <p><b>Why a range is needed.</b> Picking runs 91% busy. Near full capacity, waits react sharply to small errors: a 1% error in measured picker speed moves the predicted wait by about 11%. A single number would hide that. A wide range says "collect more data before betting on this station." A narrow one says "this is solid."</p>
      <p><b>How the range is built.</b> The model redraws its own estimates 600 times, each time shifting them by the amount they could plausibly be off given the sample size, adds the formula's own measured error, and re-runs. The middle 90% of the 600 answers is the range.</p>

      <h2>How do we know the ranges are honest?</h2>
      <p>Think of a weather forecaster. If they say "90% chance of rain" on 100 days, it should rain on about 90 of them. If it rains on only 70, their 90% means nothing. The same test applies here: make companies where the true wait is known, have the model produce ranges, and count how often the truth lands inside.</p>
      ${table(["What was checked", "Pass rule", "Round 1", "", "Round 2, after the fix", ""], [row("Ranges for one station's wait (stations with a true wait of at least 0.1 min)", "c1"), row("Ranges for an order's total time in the building", "c2"), row("Ranges at very busy stations (88% busy or more)", "c3")].map((r, i) => [r[0], ["82% to 97%", "82% to 97%", "at least 75%"][i], ...r.slice(1)]), { align: ["", "", "r", "", "r", ""] })}
      <p class="small muted">The number in brackets is how many ranges were checked. Each round used 80 new companies the model had never seen.</p>
      <p><b>Round 1 failed</b> on station waits: only 73.4% of the 90% ranges contained the truth. The ranges were too narrow at quiet stations. There, so much data exists that sampling error is tiny, but the formula itself is still an approximation that can be off by about 6%, and the ranges ignored that.</p>
      <p><b>The fix</b> (journal C-012): measure how far off the formula is when it is given the <i>true</i> inputs, and add that to every range: 5.5% at the first station, 11.5% at later stations. Those numbers were measured on practice companies only (chart at the bottom). <b>Round 2</b> used 80 different new companies and passed all three checks.</p>
      <div class="note read"><b>What to say:</b> "Every prediction comes with a 90% range. On 80 companies the model had never seen, those ranges contained the true answer 89% of the time, so when the model says it is 90% sure, it is."</div>

      <h2>Every station range from round 2</h2>${legend([["Range contained the truth", "var(--model)"], ["Range missed the truth", "var(--fail)"]])}<div id="rg-ch"></div>
      ${explain("One vertical line per station (183 of them). Each line is that station's 90% range, divided by the true wait, so the truth is always at the line marked 1×. A range from 0.8× to 1.3× means the model said \"between 80% and 130% of the real value.\"", "Blue lines cross 1×: the truth was inside. Red lines miss it. About 1 in 10 should be red, and that is what happened (89% blue). Stations are sorted from least busy on the left to most busy on the right, where ranges get taller: the model knows when it knows less.", "results/coverage2.json; truth from 4 × 200,000 simulated orders per company.")}

      <h2>How far off is the formula with perfect inputs?</h2>${legend([["First station in the line", "var(--model)"], ["Later stations", "var(--sim)"]])}<div id="rg-h"></div>
      ${explain(`Each bar counts stations whose formula error fell in that bucket, when the formula was given the true inputs, across ${A.companies} practice companies (${A.first.n} first stations, ${A.down.n} later stations). 0 means exactly right; 0.1 means about 10% too high; -0.1 about 10% too low.`, `Centered on 0: the formula is not biased high or low. Later stations spread wider (${fmt.pct(A.down.sd)}) than first stations (${fmt.pct(A.first.sd)}), because later stations use the line approximation (C-009). Those two spreads are what C-012 adds to every range.`, "results/approx_error.json.")}`;
    const pts = C2.pts.slice().sort((a, b) => a[0] - b[0]);
    ranges($("#rg-ch", el), { items: pts.map((p) => ({ lo: p[1], mid: p[2], hi: p[3], color: p[4] ? "var(--model)" : "var(--fail)", tip: `${fmt.pct(p[0], 0)} busy, station ${p[5] + 1} in its line<br>range ${fmt.n(p[1], 2)}× to ${typeof p[3] === "number" ? fmt.n(p[3], 2) + "×" : "unbounded"} of the truth` })), ylog: true, y: [0.4, 2.5], yticks: [0.5, 0.75, 1, 1.5, 2], yf: (v) => v + "×", xticks: [], hlines: [{ y: 1, color: "var(--ink)", width: 1.5 }], xl: `${pts.length} stations, least busy (left) to most busy (right)`, yl: "Range as a multiple of the true wait", height: 300, w: 2 });
    const f = A.st.filter((s) => s[0] === 0).map((s) => s[3]), d = A.st.filter((s) => s[0] > 0).map((s) => s[3]);
    const hb = (xs) => hist(xs, 20, -0.4, 0.4); const b1 = hb(f), b2 = hb(d);
    bars($("#rg-h", el), { cats: b1.map((b) => (b.lo + 0.02).toFixed(2)), series: [{ name: "First station", color: "var(--model)", values: b1.map((b) => b.n) }, { name: "Later stations", color: "var(--sim)", values: b2.map((b) => b.n) }], xl: "Formula error (log of predicted ÷ true wait)", yl: "Number of stations", yf: (v) => v, height: 240 });
  } });

  // ================================================================= REAL DATA
  register({ id: "realdata", key: "10", title: "Real-data tests", group: "How we know it works", render(el, D) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">Out of the simulator, into real records</span><h1>Real-data tests</h1>
      <p class="lede">The benchmark used made-up companies that follow the model's own assumptions. These tests use real company records, to see whether those assumptions hold in real life. Each test's pass rule was written down before any prediction was compared with reality, and each was run once.</p></section>
      <h2 style="margin-top:0">Same model, different piece tested</h2>
      <p>No public dataset has everything (order times at every station, costs and decisions), so each dataset tests the piece of the model it can.</p>
      ${table(["Dataset", "What it is", "Math tested", "What the model had to predict", "Result"], [
        ["Footwear warehouse", "Weekly demand for 140 products, 2023", "E3: best stock level", "How much of each product to stock so demand is covered in 80%, 90% or 95% of weeks", chip(true, "2 of 3")],
        ["Machining job shop", "Every step of 225 work orders on 10 machines, 2012", "E1: load on each station; the bottleneck", "How much work each machine would get, and which machine is busiest", `<span class="chip warn">1 of 2</span>`],
        ["Bank call center", "417,149 real calls, 1999", "E2: waits, Erlang A (give-ups), capacity", "Average wait and share of callers who hang up, hour by hour", chip(false, "1 of 6")]])}`;
    tabs(el, ["Warehouse", "Factory", "Call center", "Wave arrivals"], (i, p) => [rWare, rFact, rBank, rWave][i](p, D), "real");
  } });
  function rWare(p, D) {
    const R = D.real2["R-A"], ex = R.extra;
    p.innerHTML = `<h3 style="margin-top:0">Does the stock rule deliver the availability it promises?</h3>
      <p><b>The question an owner asks:</b> "How much of each product should I keep, so I almost never run out but do not drown in leftovers?" Equation E3 answers it: stock enough to cover demand in a target share of weeks, such as 90%.</p>
      <h4>How the test worked</h4><ol class="steps">
        <li>For each of 140 products, the first 21 weeks of real demand were used to measure its average weekly demand and how much it varies.</li>
        <li>E3 set a stock level for each product, once for each target: 80%, 90% and 95% of weeks covered.</li>
        <li>Then the next 19 weeks, which the rule never saw, were checked one by one: was that week's demand at or below the stock level? 140 products × 19 weeks = 2,660 checks, called product-weeks.</li>
        <li><b>Delivered</b> is the share of those 2,660 checks where stock covered demand. If the rule keeps its promise, delivered should be close to the target.</li></ol>
      <p class="small">Example: a product averages 20 pairs a week with a spread of 6. For a 90% target, E3 says stock 20 + 6 × 1.28 ≈ 28 pairs. If in 17 of the next 19 weeks demand was 28 or less, that product delivered 89%.</p>
      ${legend([["Delivered by the model's rule", "var(--real)"], ["Simple comparison: stock the 90th-highest past week, etc.", "var(--ink3)"]])}<div id="w-ch"></div>
      ${explain("Across: the availability promised (the target). Up: the availability actually delivered on the 19 unseen weeks. One green dot per target.", "A dot on the dashed line kept its promise exactly. Above the line means more stock than needed (overstocked); below means running out more than promised. The pass rule allowed 5 points either way.", "Mendeley Data, Order Picking Dataset from a Warehouse of a Footwear Manufacturing Company, CC BY 4.0. results/real2.json.")}
      ${table(["Test", "Target", "Delivered", "Pass if between", "Verdict", "Simple comparison", "Slow movers", "Regular products"], R.card.map((c) => [c.id, fmt.pct(c.target, 0), `<b>${fmt.pct(c.realized)}</b>`, `${fmt.pct(c.band[0], 0)} and ${fmt.pct(c.band[1], 0)}`, chip(c.pass), fmt.pct(ex[c.id].empirical_quantile_baseline), fmt.pct(ex[c.id].lumpy), fmt.pct(ex[c.id].regular)]), { align: ["", "r", "r", "r", "", "r", "r", "r"] })}
      <p class="small muted"><i>Simple comparison</i>: instead of the formula, stock the amount that covered that share of past weeks. <i>Slow movers</i>: the 29 products that sell only now and then; <i>regular</i>: the other 111.</p>
      <div class="note"><b>Why 80% failed.</b> E3 assumes demand is bell-shaped. Real weekly demand here is skewed: most weeks are quiet with occasional big spikes. For the 38 products with roughly bell-shaped demand, the 80% target delivered 80.3%, right on. For the 102 skewed products it delivered 88.5%, more stock than needed. The fix is a skewed demand curve, to be tested on new data.</div>
      <div class="note read"><b>What to say:</b> "On real demand from 140 products, the stock rule kept its promise at 90% (delivered 90.6%) and 95% (92.9%), the levels businesses actually use. It overstocked at 80% because real demand is skewed, which tells me what to fix next."</div>`;
    scatter($("#w-ch", p), { points: R.card.flatMap((c) => [{ x: c.target, y: c.realized, color: "var(--real)", r: 7, tip: `${c.id}: promised ${fmt.pct(c.target, 0)}, delivered ${fmt.pct(c.realized)}` }, { x: c.target, y: ex[c.id].empirical_quantile_baseline, color: "var(--ink3)", r: 5, hollow: true, tip: `simple comparison: ${fmt.pct(ex[c.id].empirical_quantile_baseline)}` }]), diag: true, x: [0.75, 1], y: [0.75, 1], xticks: [0.75, 0.8, 0.85, 0.9, 0.95, 1], yticks: [0.75, 0.8, 0.85, 0.9, 0.95, 1], xf: (v) => (v * 100).toFixed(0) + "%", yf: (v) => (v * 100).toFixed(0) + "%", xl: "Promised: share of weeks with enough stock", yl: "Delivered on unseen weeks", height: 300 });
  }
  function rFact(p, D) {
    const R = D.real2["R-C"];
    p.innerHTML = `<h3 style="margin-top:0">Does the load equation predict where the work goes in a real factory?</h3>
      <p><b>The setup.</b> A machining job shop makes parts. Each part (a <b>work order</b>) goes through a series of steps, such as turning on Machine 4, then a quality check, then laser marking, then packing. Each step on one machine is one <b>operation</b>. The shop's log records every operation.</p>
      <h4>How the test worked</h4><ol class="steps">
        <li>From the first 126 work orders, the model learned the routing: after each machine, what share of parts go to each next machine (the P in E1).</li>
        <li>For the next 99 work orders, E1 predicted how many operations each machine would perform.</li>
        <li>Those predictions were compared with how many operations each machine actually performed.</li></ol>
      ${legend([["Predicted by the model", "var(--model)"], ["Actually recorded", "var(--real)"]])}<div id="f-ch"></div>
      ${explain("One pair of bars per machine. Bar height is a <b>count</b>: the number of operations that machine performed for the 99 test work orders. It is not a time.", "The tallest bar is the busiest machine, the bottleneck. The model correctly named Quality Check 1. But most predicted bars are too tall, especially at the end of the route (Packing, Quality Check).", "Levy, D. (2014). Production Analysis with Process Mining Technology. 4TU.ResearchData. results/real2.json.")}
      ${table(["Test", "What was checked", "Result", "Verdict"], [["R-C1", "Typical error in operations per machine (machines with 20 or more)", `${fmt.pct(R.card[0].value)} (needed 20% or less)`, chip(false)], ["R-C2", "The machine the model predicted as busiest is really in the top 2", `Predicted ${esc(R.card[1].predicted_busiest)}; actual top 2: ${R.card[1].observed_top2.map(esc).join(", ")}`, chip(true)]])}
      <div class="note"><b>Why the counts were too high: the data ran out.</b> The log ends on 31 March. Test orders that started in March were cut off partway through their route: they have 7.1 recorded operations each, against 13.8 for the earlier orders, and only 22% reached Packing (40% earlier). The model predicted complete routes, so it over-predicted, most of all at the last steps. That is a mistake in how the test was set up, recorded as a failure. Lesson: compare only work that had time to finish.</div>
      <div class="note read"><b>What to say:</b> "On a real factory the model found the right bottleneck. Its workload counts were too high, but because the data stopped before many orders finished, which I did not account for in the test design. I recorded it as a failure and a lesson."</div>`;
    const t = R.table.slice().sort((a, b) => b.observed_ops - a.observed_ops);
    bars($("#f-ch", p), { cats: t.map((r) => r.resource.replace(" - ", ": ").replace("Turning & Milling", "Turn/Mill")), series: [{ name: "Predicted", color: "var(--model)", values: t.map((r) => r.predicted_ops) }, { name: "Recorded", color: "var(--real)", values: t.map((r) => r.observed_ops) }], rot: true, yl: "Number of operations (count)", yf: (v) => v, tf: (v) => fmt.n(v, 0) + " operations", height: 330 });
  }
  function rBank(p, D) {
    const B = D.bank, h = B.byhour.slice(1);
    p.innerHTML = `<h3 style="margin-top:0">The first real test: 417,149 calls at a bank call center (1999)</h3>
      <p><b>Why a call center?</b> It was the best public dataset with real waiting times. A call center is a queue just like a warehouse station: calls arrive, agents serve them, and callers wait when every agent is busy.</p>
      <h4>How the test worked</h4><ol class="steps">
        <li>Each busy weekday hour was one test case. The model got that hour's measured number of calls, how long calls took, how many agents there were, and how fast callers hang up.</li>
        <li>It predicted the hour's average wait and the share of callers who hung up (E2 with Erlang A).</li>
        <li>January to June was used to pick the version of the model. July to December, 1,783 hours, was the blind test, run once.</li></ol>
      <div class="note"><b>The biggest finding came first: headcount is not capacity.</b> Agents listed as on duty were free to take calls only about 38% of the time (paperwork after calls, outgoing calls, breaks). Using headcount, the model was off by a factor of about 18. Measuring effective capacity cut that to about 2. For a small business that plans by headcount, this is the number most likely to be wrong.</div>
      <h3>Blind test scorecard</h3>
      ${table(B.holdout[0], B.holdout.slice(1).map((r) => r.map((c, i) => (i === 4 ? chip(c === "PASS") : esc(c)))))}
      <h3>Average wait by hour of day, blind half</h3>${legend([["Actual wait", "var(--real)"], ["Predicted wait", "var(--model)"]])}<div id="b-ch"></div>
      ${explain("Across: hour of the day. Up: the average number of <b>seconds</b> callers waited, averaged over the six blind months. Green is what really happened; blue is what the model predicted.", "The blue bars are about twice as tall as the green ones: the model was too pessimistic. It also misses which hours are busiest (rank correlation 0.24, needed 0.70).", "Technion SEE Center, Anonymous Bank data. docs/REAL_DATA_VALIDATION.md.")}
      <h3>Why it failed</h3><ol class="steps">
        <li>The effective-capacity measure counted busy agents during the moments a line existed, and lines form exactly when fewer agents are free. It saw the worst moments of each hour, understated capacity, and made every prediction too pessimistic.</li>
        <li>The model-selection step scored only the size of errors, not their direction, so it could not see the bias. Lesson: pick models with a score that punishes bias.</li>
        <li>It was the wrong kind of operation: callers hang up, warehouse orders do not. So round 2 used a real warehouse and a real factory.</li></ol>
      <div class="note read"><b>What to say:</b> "The first real test failed, and I kept it. It showed that headcount is not capacity: agents were available only 38% of the time. The formulas still match simulation exactly; what failed was measuring capacity from records, which is now the first thing to measure at a real business."</div>
      <details><summary>Model selection on January to June (12 candidates)</summary>${table(B.phase1[0], B.phase1.slice(1).map((r) => r.map(esc)))}</details>
      <details><summary>Results by how loaded the hour was</summary>${table(B.byload[0], B.byload.slice(1).map((r) => r.map(esc)))}</details>`;
    bars($("#b-ch", p), { cats: h.map((r) => r[0] + ":00"), series: [{ name: "Actual", color: "var(--real)", values: h.map((r) => +r[2]) }, { name: "Predicted", color: "var(--model)", values: h.map((r) => +r[3]) }], yl: "Average wait (seconds)", yf: (v) => v, tf: (v) => fmt.n(v, 0) + " seconds", height: 270 });
  }
  function rWave(p, D) {
    const W = D.wave, R = D.real2["R-A"];
    p.innerHTML = `<h3 style="margin-top:0">A real warehouse does not get orders at random</h3>
      <p>The waiting formulas assume orders trickle in at random. The real warehouse data says otherwise: ${fmt.int(W.orders)} orders were created in only ${fmt.int(W.distinct_minutes)} distinct minutes, up to ${W.max_batch} at once. Half of all batches held ${W.batch_sizes[0]} or more orders. This warehouse releases work in batches, called picking waves.</p>
      ${legend([["Orders created per 15 minutes", "var(--real)"]])}<div id="wv-ch"></div>
      ${explain("Across: one working week (February 6 to 10, 2023, 7:00 to 19:00), in 15-minute blocks. Up: how many orders were created in each block (a count).", "Random arrivals would look like an even fuzz of short bars. Instead there are tall spikes with long empty gaps between them.", "Mendeley warehouse order data; data/public/warehouse_orders.csv.")}
      <h3>The statistical check, month by month</h3><p>If arrivals were random (Poisson), the variance of orders per block would equal the mean, a ratio of 1. Here it is 85 to 288.</p>
      ${table(["Month", "15-minute blocks", "Average orders per block", "Variance ÷ mean (1 if random)", "p-value"], R.arrival_checks.map((r) => [r.month, r.blocks, fmt.n(r.mean, 2), `<b>${fmt.n(r.var_to_mean, 0)}</b>`, r.p < 1e-10 ? "below 10⁻¹⁰" : fmt.p(r.p)]), { align: ["", "r", "r", "r", "r"] })}
      <div class="note"><b>What this changes.</b> For a wave-based distributor, waits depend on batch size, not random bunching. The next model change is batch arrivals, to be tested on new data. It is also the first thing to check at the Syosset distributor.</div>`;
    const wk = W.week;
    bars($("#wv-ch", p), { cats: wk.map((x) => x[0]), series: [{ name: "Orders", color: "var(--real)", values: wk.map((x) => x[1]) }], yl: "Orders created per 15 min", yf: (v) => v, height: 250 });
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
    el.innerHTML = `<section class="hero"><span class="eyebrow">195 of 195 checks</span><h1>Verification suite</h1>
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
      "Chen, D., Sain, S. L., & Guo, K. (2012). Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining. <i>Journal of Database Marketing & Customer Strategy Management, 19</i>(3), 197–208. https://doi.org/10.1057/dbm.2012.17",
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
        ["Online Retail II (Dec 2009 to Dec 2011)", "Every transaction of a UK giftware wholesaler with about 80 staff; 1,067,371 rows", "IS3 case company: year 1 builds the recommendation, year 2 is sealed for the backtest", `<a href="https://archive.ics.uci.edu/dataset/502/online+retail+ii" target="_blank" rel="noopener">UCI Machine Learning Repository</a>, CC BY 4.0`],
        ["Footwear warehouse orders (2023)", "Weekly demand for 140 products; 32,634 order creation times", "Stock-level test; wave-arrival finding", `<a href="https://data.mendeley.com/datasets/pf2w725pw3/1" target="_blank" rel="noopener">Mendeley Data</a>, CC BY 4.0`],
        ["Machining job shop (2012)", "2,567 operations across 225 work orders and 10 machines", "Routing and bottleneck test", `Levy, D. (2014). <a href="https://data.4tu.nl/datasets/12697997" target="_blank" rel="noopener">4TU.ResearchData</a>`],
        ["Anonymous Bank call center (1999)", "417,149 agent-seeking calls", "First blind real-data test", "Technion SEE Center (research use with acknowledgment; not redistributed)"],
        ["Tyler's Grill (2005)", "1,434 arrival times and 110 service times from one day", "Testing whether real arrivals are random", `simEd R package (Lawson & Leemis), <a href="https://CRAN.R-project.org/package=simEd" target="_blank" rel="noopener">CRAN</a>`],
        ["Made-up companies", "160 companies with known answer keys, 2 to 250 workers", "Benchmark and range tests", "Generated from fixed seeds; any company can be regenerated exactly"]])}
      <h2>How this was built</h2>
      <div class="grid g2"><div class="card"><h4>The code</h4><p class="small">The full model, simulators, statistical tests and data pipeline are written in Python in a private repository, with a verification suite of 149 checks and a record of every run. This site runs a JavaScript version of the model and simulators in your browser; it was checked against the Python version and matches it to machine precision.</p></div>
      <div class="card"><h4>Who did what</h4><p class="small">The research question, derivations, decisions about what to test and what each result means are my own. With course permission, the code was built with Claude (Anthropic), an AI model, so I could focus on the mathematics.</p></div></div>
      <h2>Glossary</h2>${table(["Term", "Meaning"], [["Utilization (ρ)", "Share of time a station's workers are busy"], ["Bottleneck", "The busiest station; it caps how many orders the operation can ship"], ["Coefficient of variation (cv)", "Standard deviation divided by mean; 1 for fully random work, smaller for steady work"], ["Steady state", "How the operation behaves on average once it has been running a while"], ["TOST", "Two one-sided tests: proves a difference is inside a margin"], ["Batch means", "Averaging long runs of correlated data in batches to get an honest standard error"], ["Pre-registration", "Writing down the pass rule before the test is run"], ["Sealed set", "Data or companies that are run once, after the model is frozen"], ["Common random numbers", "Using the same random orders before and after a change, so the difference reflects the change"], ["Newsvendor", "The rule for how much to stock when leftovers and shortages both cost money"]])}`;
  } });
})();
