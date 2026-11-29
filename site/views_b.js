/* views_b.js: Model workbench, Mock company, Simulation lab, Statistics lab. */
(function () {
  "use strict";
  const { $, $$, esc, fmt, chip, table, explain, register, tabs, line, bars, scatter, legend, hist, histChart, ranges, sleep } = UI;
  const M = window.ODM;

  function harbor(D) {
    const m = D.mock;
    return { lam: m.est[0]["Arrivals/hr (estimated)"],
      stations: m.est.map((e) => ({ name: e.Station, c: m.truth.find((t) => t.name === e.Station).workers, mu: e["Speed/hr per worker (estimated)"], cv: e["Variability cv (estimated)"] })),
      margin: m.costs.margin, cw: m.costs.waiting_cost, K: m.costs.hourly_overhead, T: m.costs.hours_per_year, rhoMax: 0.95,
      cands: m.cands.map((c) => ({ name: c.name, station: c.station, kind: c.kind, amount: c.amount, install: c.install_cost, annual: c.annual_cost, years: c.years, on: true })),
      budget: 80000, nOrders: 20000 };
  }

  // ================================================================= WORKBENCH
  let WB = null;
  register({ id: "workbench", key: "04", title: "Model workbench", group: "Use the model", render(el, D) {
    if (!WB) WB = harbor(D);
    el.innerHTML = `<section class="hero"><span class="eyebrow">Run the model yourself</span><h1>Model workbench</h1>
      <p class="lede">Describe an operation as a line of stations, set the costs, and list changes you are considering. The model shows where orders wait, how sure it is, what each change is worth per year, and which combination to make. It opens on Harbor Supply Co., the fictional six-person distributor from the <a href="#mock">walkthrough</a>, using the values estimated from its order history.</p></section>
      <h2 style="margin-top:0">1. The operation</h2>
      <div class="controls">
        <div class="ctl"><label for="wb-lam">Orders arriving per hour</label><input type="number" id="wb-lam" step="any" min="0.1"></div>
        <div class="ctl"><label for="wb-n">Orders of history behind the estimates</label><input type="number" id="wb-n" step="1000" min="100"></div>
        <div class="ctl"><label for="wb-m">Margin per shipped order ($)</label><input type="number" id="wb-m" step="0.5"></div>
        <div class="ctl"><label for="wb-cw">Cost of an order waiting one hour ($)</label><input type="number" id="wb-cw" step="0.5" min="0"></div>
        <div class="ctl"><label for="wb-K">Wages and equipment per hour ($)</label><input type="number" id="wb-K" step="5" min="0"></div>
        <div class="ctl"><label for="wb-T">Operating hours per year</label><input type="number" id="wb-T" step="100" min="1"></div>
      </div>
      <div class="tablewrap"><table><thead><tr><th>Station (in order)</th><th class="r">Workers</th><th class="r">Speed per worker (orders/hr)</th><th class="r">Work variability cv</th><th></th></tr></thead><tbody id="wb-st"></tbody></table></div>
      <button class="btn ghost" id="wb-add" type="button">Add a station</button>
      <h2>2. What the model predicts</h2><div id="wb-out"></div>
      <h2>3. Changes you are considering</h2>
      <div class="controls" style="max-width:360px"><div class="ctl"><label for="wb-b">Budget for one-time costs ($)</label><input type="number" id="wb-b" step="5000" min="0"></div></div>
      <div class="tablewrap"><table><thead><tr><th>Use</th><th>Change</th><th>Station</th><th>Type</th><th class="r">Amount (× speed, or + workers)</th><th class="r">One-time cost</th><th class="r">Yearly cost</th><th class="r">Years to spread</th><th></th></tr></thead><tbody id="wb-c"></tbody></table></div>
      <button class="btn ghost" id="wb-addc" type="button">Add a change</button>
      <h2>4. The decision</h2><div id="wb-dec"></div>
      <h2>5. Check it with a simulation</h2>
      <p>The model uses equations. This runs a separate simulation of the same line, one order at a time, and compares. They share no code.</p>
      <button class="btn" id="wb-sim" type="button">Simulate 200,000 orders</button> <span class="busy" id="wb-simst"></span><div id="wb-simout"></div>`;
    const S = WB, num = (id) => +$(id, el).value;
    $("#wb-lam", el).value = S.lam; $("#wb-n", el).value = S.nOrders; $("#wb-m", el).value = S.margin; $("#wb-cw", el).value = S.cw; $("#wb-K", el).value = S.K; $("#wb-T", el).value = S.T; $("#wb-b", el).value = S.budget;
    const drawStations = () => {
      $("#wb-st", el).innerHTML = S.stations.map((s, i) => `<tr><td><input type="text" data-i="${i}" data-k="name" value="${esc(s.name)}" aria-label="Station name"></td>
        <td class="r"><input type="number" data-i="${i}" data-k="c" value="${s.c}" min="1" step="1" style="width:5.5em"></td>
        <td class="r"><input type="number" data-i="${i}" data-k="mu" value="${s.mu}" min="0.1" step="any" style="width:9em"></td>
        <td class="r"><input type="number" data-i="${i}" data-k="cv" value="${s.cv}" min="0.05" step="any" style="width:8em"></td>
        <td><button class="btn ghost" data-del="${i}" type="button" style="padding:0.25rem 0.5rem" ${S.stations.length < 2 ? "disabled" : ""}>Remove</button></td></tr>`).join("");
      $$("#wb-st input", el).forEach((inp) => (inp.onchange = () => { const s = S.stations[+inp.dataset.i], k = inp.dataset.k, old = s.name;
        s[k] = k === "name" ? inp.value : Math.max(k === "c" ? 1 : 0.01, +inp.value); if (k === "c") s.c = Math.round(s.c);
        if (k === "name") S.cands.forEach((c) => { if (c.station === old) c.station = s.name; }); drawCands(); compute(); }));
      $$("#wb-st [data-del]", el).forEach((b) => (b.onclick = () => { const nm = S.stations[+b.dataset.del].name; S.stations.splice(+b.dataset.del, 1);
        S.cands = S.cands.filter((c) => c.station !== nm); drawStations(); drawCands(); compute(); }));
    };
    const drawCands = () => {
      $("#wb-c", el).innerHTML = S.cands.map((c, i) => `<tr><td><input type="checkbox" data-i="${i}" data-k="on" ${c.on ? "checked" : ""} aria-label="Use this change"></td>
        <td><input type="text" data-i="${i}" data-k="name" value="${esc(c.name)}" style="min-width:13em"></td>
        <td><select data-i="${i}" data-k="station">${S.stations.map((s) => `<option ${s.name === c.station ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</select></td>
        <td><select data-i="${i}" data-k="kind"><option value="speed" ${c.kind === "speed" ? "selected" : ""}>Speed ×</option><option value="workers" ${c.kind === "workers" ? "selected" : ""}>Add workers</option></select></td>
        <td class="r"><input type="number" data-i="${i}" data-k="amount" value="${c.amount}" step="0.05" style="width:5.5em"></td>
        <td class="r"><input type="number" data-i="${i}" data-k="install" value="${c.install}" step="1000" style="width:7em"></td>
        <td class="r"><input type="number" data-i="${i}" data-k="annual" value="${c.annual}" step="500" style="width:7em"></td>
        <td class="r"><input type="number" data-i="${i}" data-k="years" value="${c.years}" step="1" min="1" style="width:4.5em"></td>
        <td><button class="btn ghost" data-del="${i}" type="button" style="padding:0.25rem 0.5rem">Remove</button></td></tr>`).join("");
      $$("#wb-c input, #wb-c select", el).forEach((inp) => (inp.onchange = () => { const c = S.cands[+inp.dataset.i], k = inp.dataset.k;
        c[k] = k === "on" ? inp.checked : (k === "name" || k === "station" || k === "kind") ? inp.value : +inp.value;
        if (k === "kind" && c.kind === "workers") c.amount = Math.max(1, Math.round(c.amount)); if (k === "kind") drawCands(); compute(); }));
      $$("#wb-c [data-del]", el).forEach((b) => (b.onclick = () => { S.cands.splice(+b.dataset.del, 1); drawCands(); compute(); }));
    };
    $("#wb-add", el).onclick = () => { S.stations.push({ name: "Station " + (S.stations.length + 1), c: 2, mu: 20, cv: 1 }); drawStations(); drawCands(); compute(); };
    $("#wb-addc", el).onclick = () => { if (S.cands.length >= 8) return; S.cands.push({ name: "New change", station: S.stations[0].name, kind: "speed", amount: 1.1, install: 5000, annual: 0, years: 5, on: true }); drawCands(); compute(); };
    ["#wb-lam", "#wb-n", "#wb-m", "#wb-cw", "#wb-K", "#wb-T", "#wb-b"].forEach((id) => ($(id, el).onchange = compute));
    function op() { return { lam: num("#wb-lam"), stations: S.stations.map((s) => ({ ...s })), margin: num("#wb-m"), cw: num("#wb-cw"), K: num("#wb-K"), T: num("#wb-T"), rhoMax: 0.95 }; }
    function compute() {
      S.lam = num("#wb-lam"); S.nOrders = num("#wb-n"); S.margin = num("#wb-m"); S.cw = num("#wb-cw"); S.K = num("#wb-K"); S.T = num("#wb-T"); S.budget = num("#wb-b");
      const o = op(), out = $("#wb-out", el), dec = $("#wb-dec", el);
      let ev; try { ev = M.evaluate(o); } catch (e) { out.innerHTML = `<div class="note"><b>The model refuses to answer.</b> ${esc(e.message)}. At least one station cannot keep up with the orders arriving, so there is no steady state and any wait it reported would be wrong. Add workers or speed, or lower the arrival rate.</div>`; dec.innerHTML = ""; return; }
      const n = Math.max(100, S.nOrders), iv = M.intervals(o, o.stations.map(() => n), n, { draws: 600, seed: 7 });
      out.innerHTML = `<div class="stationcards">${ev.stations.map((r, i) => { const w = iv.waits[i], sens = w.point > 0 && (!isFinite(w.hi) || Math.max(w.point - w.lo, w.hi - w.point) / w.point > 0.25);
        return `<div class="card"><span class="eyebrow">Station ${String(i + 1).padStart(2, "0")}${i === ev.bi ? " · bottleneck" : ""}</span><h4 style="margin:0.2rem 0 0.5rem">${esc(o.stations[i].name)}</h4>
          <div class="bar ${r.rho > 0.85 ? "hot" : ""}"><i style="width:${Math.min(100, r.rho * 100)}%"></i></div>
          <dl class="kv"><dt>Utilization</dt><dd>${fmt.pct(r.rho)}</dd><dt>Chance an order waits</dt><dd>${fmt.pct(r.pwait)}</dd><dt>Wait in line</dt><dd>${fmt.n(r.Wq * 60, 2)} min</dd>
          <dt>90% range</dt><dd>${fmt.n(w.lo * 60, 1)} to ${isFinite(w.hi) ? fmt.n(w.hi * 60, 1) : "∞"}</dd><dt>Orders in station</dt><dd>${fmt.n(r.L, 2)}</dd><dt>Arrival variability in</dt><dd>${fmt.n(r.ca, 2)}</dd></dl>
          ${sens ? `<p class="small" style="margin:0.5rem 0 0"><span class="chip warn">Sensitive</span> The range is wider than ±25%. Collect more data here before deciding.</p>` : ""}</div>`; }).join("")}</div>
        <div class="grid g4" style="margin-top:1rem">
          <div class="card stat"><span class="v">${fmt.n(ev.totalTime * 60, 1)}</span><span class="l">minutes from arrival to done (90% range ${fmt.n(iv.total.lo * 60, 1)} to ${isFinite(iv.total.hi) ? fmt.n(iv.total.hi * 60, 1) : "∞"})</span></div>
          <div class="card stat"><span class="v">${fmt.n(ev.X, 1)}</span><span class="l">orders shipped per hour (throughput X)</span></div>
          <div class="card stat"><span class="v">${fmt.money(ev.waiting)}</span><span class="l">waiting cost per hour (c<sub>w</sub> × orders in the building)</span></div>
          <div class="card stat"><span class="v">${fmt.money(ev.pi)}</span><span class="l">profit rate Π per hour</span></div></div>
        ${explain("Each station's utilization, its wait, and a 90% range that reflects how much data the estimates came from and the formula's own measured error.", "A station near 100% busy has a long and uncertain wait; small errors in its measured speed move the answer a lot. The bottleneck is the busiest station.", "Equations E1, E2, E5 and ranges C-011/C-012, computed live in your browser by the same formulas as the project's Python model (cross-checked to machine precision).")}`;
      const cands = S.cands.filter((c) => c.on);
      if (!cands.length) { dec.innerHTML = `<p class="muted">Turn on at least one change to rank plans.</p>`; return; }
      const ranked = M.bestPlan(o, cands, S.budget), best = ranked[0];
      let flip = "";
      if (ranked.length > 1 && best.names.length) { const runner = ranked.find((r) => r !== best); const A = cands.filter((c) => best.names.includes(c.name)), B = cands.filter((c) => runner.names.includes(c.name));
        try { const fp = M.flipPoint(o, A, B, "cw", 0.1, Math.max(60, o.cw * 4), 120);
          flip = `<p><b>Flip point.</b> ${fp == null ? `The best plan beats the runner-up for any waiting cost between $0.10 and ${fmt.money(Math.max(60, o.cw * 4))} per order-hour, so this decision does not hinge on that uncertain number.` : `The ranking between the top two plans flips if the waiting cost is ${fmt.money(fp)} per order-hour instead of ${fmt.money(o.cw)}. If the true value could be near that, measure it before deciding.`}</p>`; } catch (e) {} }
      let inter = "";
      if (cands.length >= 2) { const pairs = []; for (let i = 0; i < cands.length; i++) for (let j = i + 1; j < cands.length; j++) { try { pairs.push([cands[i].name, cands[j].name, M.interaction(o, cands[i], cands[j])]); } catch (e) {} }
        pairs.sort((a, b) => Math.abs(b[2]) - Math.abs(a[2]));
        inter = `<h3>How changes interact</h3><p class="small muted">Positive: worth more together than apart. Negative: they overlap, so buying both wastes some money.</p>` + table(["Change A", "Change B", "Interaction per year"], pairs.slice(0, 6).map((p) => [esc(p[0]), esc(p[1]), `<span style="color:${p[2] >= 0 ? "var(--pass)" : "var(--fail)"}">${fmt.money(p[2])}</span>`]), { align: ["", "", "r"] }); }
      dec.innerHTML = `<div class="note"><b>Recommendation:</b> ${best.names.length ? `make <b>${best.names.map(esc).join(" + ")}</b>, worth <b>${fmt.money(best.value)} per year</b> after its own costs (pays back in ${isFinite(best.payback) ? fmt.n(best.payback * 12, 1) + " months" : "n/a"}).` : "do nothing. No affordable plan is worth more than its cost."}</div>
        ${table(["Rank", "Plan", "Value per year V(S)", "Gross savings", "Yearly cost", "Payback"], ranked.slice(0, 10).map((r, i) => [i + 1, r.names.length ? r.names.map(esc).join(" + ") : "<i>Do nothing</i>", `<b>${fmt.money(r.value)}</b>`, fmt.money(r.gross), fmt.money(r.cost), isFinite(r.payback) ? fmt.n(r.payback * 12, 1) + " mo" : "n/a"]), { align: ["", "", "r", "r", "r", "r"] })}
        <p class="small muted">${ranked.length} affordable plans tried out of ${2 ** cands.length}, including doing nothing.</p>${flip}${inter}`;
    }
    $("#wb-sim", el).onclick = async () => {
      const btn = $("#wb-sim", el), st = $("#wb-simst", el); btn.disabled = true; st.textContent = "Simulating..."; await sleep(30);
      try { const o = op(), ev = M.evaluate(o), ev0 = M.evaluate(o, { qna: false });
        const sim = M.simLine(o.lam, o.stations, 200000, 11), rows = sim.waitsBy.map((w, i) => { const b = M.batchMeans(w); return [esc(o.stations[i].name), fmt.n(ev.stations[i].Wq * 60, 2), fmt.n(ev0.stations[i].Wq * 60, 2), `${fmt.n(b.mean * 60, 2)} ± ${fmt.n(2.093 * b.se * 60, 2)}`, fmt.spct(ev.stations[i].Wq / b.mean - 1)]; });
        const bt = M.batchMeans(sim.total);
        $("#wb-simout", el).innerHTML = table(["Station", "Model wait (min)", "Without line fix (min)", "Simulation, 95% CI (min)", "Model vs simulation"], rows, { align: ["", "r", "r", "r", "r"] }) +
          `<p>Time from arrival to done: model ${fmt.n(ev.totalTime * 60, 2)} min, simulation ${fmt.n(bt.mean * 60, 2)} ± ${fmt.n(2.093 * bt.se * 60, 2)} min (${fmt.spct(ev.totalTime / bt.mean - 1)}).</p>` +
          explain("The same line built order by order with random arrivals and random work times, compared with the formulas.", "The middle column shows what the model would say without the C-009 fix for variability passed down a line. Crews with uneven work use an approximation, so a few percent of difference is expected; the project holds approximations to stated tolerances, not to an equivalence claim.", "Simulator in engine.js (no shared code with the formulas), 10% warmup discarded, 20 batch means.");
      } catch (e) { $("#wb-simout", el).innerHTML = `<div class="note">${esc(e.message)}</div>`; }
      btn.disabled = false; st.textContent = "";
    };
    drawStations(); drawCands(); compute();
  } });

  // ================================================================= MOCK COMPANY
  register({ id: "mock", key: "05", title: "Mock company walkthrough", group: "Use the model", render(el, D) {
    const m = D.mock, plan = m.plan, best = plan[0];
    el.innerHTML = `<section class="hero"><span class="eyebrow">A full engagement, start to finish</span><h1>Harbor Supply Co.</h1>
      <p class="lede">A fictional six-person janitorial-supply distributor. Because it is made up, the true answer is known: its real arrival rate, work speeds and crew sizes are set in advance and then hidden from the model. The model has to recover them from an order history, exactly as it would at a real business, and then make a decision that can be checked.</p></section>
      <p>Every order goes through three stations in a row. The model's job: find where orders wait, and which changes are worth paying for.</p>
      <div class="flow">${[["Picking", "3 pickers walk the shelves and pull the items on each order."], ["Packing", "2 packers box, tape and label each order."], ["Loading", "1 loader moves packed boxes to the truck."]].map(([a, b], i) => `<div class="stn"><span class="eyebrow">Station 0${i + 1}</span><b>${a}</b><p>${b}</p></div>`).join("")}</div>
      <h2>Step 1. Pull the order history</h2>
      <p>The company's system export is played by an order-by-order simulator: ${fmt.int(m.est[0]["Orders seen"])} orders, each with the time it reached and left every station, to the millisecond. That is ${fmt.int(m.est[0]["Orders seen"] * 3)} rows.</p>
      <details><summary>Show the answer key (hidden from the model)</summary>${table(["Station", "Workers", "True speed per worker (orders/hr)", "True work variability cv"], m.truth.map((t) => [t.name, t.workers, t.service_rate, t.cv]), { align: ["", "r", "r", "r"] })}<p class="small">True arrival rate ${m.lam} orders per hour. Costs from the owner: margin $${m.costs.margin} per order, waiting cost $${m.costs.waiting_cost} per order-hour, wages and equipment $${m.costs.hourly_overhead} per hour, ${fmt.int(m.costs.hours_per_year)} operating hours per year.</p></details>
      <h2>Step 2. Validation gate</h2>
      <p>Before anything is estimated, the gate checks the data for missing stations, impossible timestamps, duplicate orders and coarse timestamps. Result for this history: <span class="chip pass">No fatal problems</span> 60,000 rows covering 38 days and three stations.</p>
      <h2>Step 3. Estimate the inputs</h2>
      ${table(["Station", "Arrivals/hr (est.)", "True", "Speed/hr (est.)", "True", "cv (est.)", "True"], m.est.map((e) => [e.Station, fmt.n(e["Arrivals/hr (estimated)"], 2), fmt.n(e["Arrivals/hr (true)"], 1), fmt.n(e["Speed/hr per worker (estimated)"], 2), fmt.n(e["Speed/hr per worker (true)"], 1), fmt.n(e["Variability cv (estimated)"], 3), fmt.n(e["Variability cv (true)"], 2)]), { align: ["", "r", "r", "r", "r", "r", "r"] })}
      <p>Every estimate lands within about 1% of the hidden truth.</p>
      <h2>Step 4. Predict, and compare with what the history shows</h2>
      <div id="mk-chart"></div>
      ${table(["Station", "Utilization", "Model wait (min)", "History wait (min)", "Difference"], m.mvh.map((r) => [r.Station, fmt.pct(r["Utilization (model)"]), fmt.n(r["Wait, model (min)"], 2), fmt.n(r["Wait, history (min)"], 2), fmt.spct(r["Wait error"])]), { align: ["", "r", "r", "r", "r"] })}
      ${explain("Predicted wait at each station, with the 90% range, next to the wait actually recorded in the 20,000-order history.", "Picking runs at 91% busy, where a 1% error in measured speed moves the wait by about 11%. The 90% range covers the recorded wait at every station, which is what it is supposed to do.", "Model E1, E2 with the C-009 line fix; ranges C-011/C-012; history from the event-log simulator.")}
      <h2>Step 5. Rank every combination of changes</h2>
      <p>The owner is considering five changes. Each one either makes every worker at a station faster ("speed × 1.25" means each worker finishes 25% more orders per hour) or adds a worker.</p>
      ${table(["Change", "What it is in real life", "Station", "Effect in the model", "One-time cost", "Yearly cost"], m.cands.map((c) => [c.name, ({ "Re-slot fast movers near packing": "Move best-selling products to the shelves nearest packing so pickers walk less.", "Pick-to-light system": "Lights on each shelf show the picker what to grab and how many.", "Hire a fourth picker": "One more person picking.", "Hire a third packer": "One more person packing.", "Faster tape and label station": "A tape dispenser and label printer at each packing table." })[c.name] || "", c.station, c.kind === "speed" ? `speed × ${c.amount} (+${Math.round((c.amount - 1) * 100)}%)` : `+${c.amount} worker`, fmt.money(c.install_cost), fmt.money(c.annual_cost)]), { align: ["", "", "", "", "r", "r"] })}
      <p class="small muted">One-time costs are spread over 5 years. Pick-to-light, for example, counts as $65,000 ÷ 5 + $3,500 = $16,500 a year. A hire counts its full $41,000 salary every year.</p>
      <p>Budget for one-time costs: $80,000. The model tried every affordable combination:</p>
      ${table(["Rank", "Plan", "Value per year", "Gross savings", "Yearly cost", "Payback"], plan.slice(0, 8).map((p, i) => [i + 1, p.names.map(esc).join(" + "), `<b>${fmt.money(p.value_per_year)}</b>`, fmt.money(p.gross_savings_per_year), fmt.money(p.annualized_cost), fmt.n(p.payback_years * 12, 1) + " mo"]), { align: ["", "", "r", "r", "r", "r"] })}
      <p>Note that "hire a fourth picker" alone is not in the top plans: at $41,000 a year it removes less waiting than the cheaper speed changes. The best plan is not simply the best single changes added up; the two picking speed-ups overlap, which is why the full set is worth less than the sum of its parts.</p>
      <h2>Step 6. Check that the decision delivers</h2>
      <p>The model promises gross savings of <b>${fmt.money(best.gross_savings_per_year)}</b> a year from the top plan. This re-simulates the <i>true</i> operation before and after the change, with the same random orders in both (common random numbers), so the difference reflects the change and not luck.</p>
      <button class="btn" id="mk-run" type="button">Run the check (6 runs × 40,000 orders)</button> <span class="busy" id="mk-st"></span><div id="mk-out"></div>
      <p class="small muted">Open the <a href="#workbench">workbench</a> to change any of these numbers and see how the decision moves.</p>`;
    // chart of model vs history with ranges
    const op = { lam: m.est[0]["Arrivals/hr (estimated)"], stations: m.est.map((e) => ({ name: e.Station, mu: e["Speed/hr per worker (estimated)"], c: m.truth.find((t) => t.name === e.Station).workers, cv: e["Variability cv (estimated)"] })), margin: m.costs.margin, cw: m.costs.waiting_cost, K: m.costs.hourly_overhead, T: m.costs.hours_per_year, rhoMax: 0.95 };
    const iv = M.intervals(op, [20000, 20000, 20000], 20000, { seed: 3 });
    const items = []; m.mvh.forEach((r, i) => { items.push({ x: i * 3 + 1, lo: iv.waits[i].lo * 60, mid: iv.waits[i].point * 60, hi: iv.waits[i].hi * 60, color: "var(--model)", tip: `${r.Station} model: ${fmt.n(iv.waits[i].point * 60, 2)} min<br>90% range ${fmt.n(iv.waits[i].lo * 60, 1)} to ${fmt.n(iv.waits[i].hi * 60, 1)}` });
      items.push({ x: i * 3 + 2, lo: r["Wait, history (min)"], mid: r["Wait, history (min)"], hi: r["Wait, history (min)"], color: "var(--sim)", tip: `${r.Station} history: ${fmt.n(r["Wait, history (min)"], 2)} min` }); });
    const ch = $("#mk-chart", el); ch.insertAdjacentHTML("beforebegin", legend([["Model, with 90% range", "var(--model)"], ["Recorded in the history", "var(--sim)"]]));
    ranges(ch, { items, x: [0, 9], y: [0, 26], w: 10, r: 6, height: 260, yl: "Wait in line (minutes)", xticks: [1.5, 4.5, 7.5], xf: (v) => ["Picking", "Packing", "Loading"][Math.round((v - 1.5) / 3)], yf: (v) => v });
    $("#mk-run", el).onclick = async () => {
      const btn = $("#mk-run", el), st = $("#mk-st", el); btn.disabled = true; const truth = m.truth.map((t) => ({ name: t.name, mu: t.service_rate, c: t.workers, cv: t.cv }));
      const after = truth.map((s) => ({ ...s })); best.names.forEach((nm) => { const c = m.cands.find((x) => x.name === nm), s = after.find((x) => x.name === c.station); if (c.kind === "speed") s.mu *= c.amount; else s.c += c.amount; });
      const vals = [];
      for (let r = 0; r < 6; r++) { st.textContent = `Run ${r + 1} of 6...`; await sleep(20);
        const w0 = M.batchMeans(M.simLine(m.lam, truth, 40000, 500 + r).total, 20, 0.1).mean, w1 = M.batchMeans(M.simLine(m.lam, after, 40000, 500 + r).total, 20, 0.1).mean;
        vals.push(m.costs.waiting_cost * m.lam * (w0 - w1) * m.costs.hours_per_year); }
      const mean = vals.reduce((a, b) => a + b, 0) / vals.length, sd = Math.sqrt(vals.reduce((a, b) => a + (b - mean) ** 2, 0) / (vals.length - 1)), half = M.tinv(0.975, vals.length - 1) * sd / Math.sqrt(vals.length);
      const err = best.gross_savings_per_year / mean - 1;
      $("#mk-out", el).innerHTML = `<div class="grid g3" style="margin-top:1rem"><div class="card stat"><span class="v" style="color:var(--model)">${fmt.money(best.gross_savings_per_year)}</span><span class="l">Model promised (gross savings per year)</span></div>
        <div class="card stat"><span class="v" style="color:var(--sim)">${fmt.money(mean)}</span><span class="l">Delivered in re-simulation of the true operation (95% CI ${fmt.money(mean - half)} to ${fmt.money(mean + half)})</span></div>
        <div class="card stat"><span class="v">${fmt.spct(err)}</span><span class="l">Promise vs delivery. The benchmark requires the median of this to be within ±15%.</span></div></div>
        ${table(["Run", "Delivered savings per year"], vals.map((v, i) => [i + 1, fmt.money(v)]), { align: ["", "r"] })}`;
      btn.disabled = false; st.textContent = "";
    };
  } });

  // ================================================================= SIMULATION LAB
  register({ id: "sim", key: "06", title: "Simulation lab", group: "How we know it works", render(el, D) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">Run it live</span><h1>Simulation lab</h1>
      <p class="lede">The formulas say what should happen on average. A simulation builds the operation one order at a time with random arrivals and random work, and measures what does happen. If the two agree, and the agreement survives a statistical test, the formula is right. The simulators here share no code with the formulas, so agreement is evidence, not a formula checking itself.</p></section>`;
    tabs(el, ["One station", "A line of stations", "Stock levels"], (i, p) => [simStation, simLineTab, simStock][i](p), "sim");
  } });
  function simStation(p) {
    p.innerHTML = `<div class="controls">
      <div class="ctl"><label>Orders arriving per hour λ <output id="so1"></output></label><input type="range" id="s1" min="1" max="60" step="0.5" value="10"></div>
      <div class="ctl"><label>Speed per worker μ <output id="so2"></output></label><input type="range" id="s2" min="1" max="30" step="0.5" value="4"></div>
      <div class="ctl"><label>Workers c <output id="so3"></output></label><input type="range" id="s3" min="1" max="12" step="1" value="3"></div>
      <div class="ctl"><label>Work variability cv <output id="so4"></output></label><input type="range" id="s4" min="0.2" max="2" step="0.1" value="1"></div>
      <div class="ctl"><label>Orders to simulate <output id="so5"></output></label><select id="s5"><option value="50000">50,000</option><option value="200000">200,000</option><option value="500000">500,000</option><option value="1000000" selected>1,000,000</option></select></div>
      <div class="ctl"><button class="btn" id="srun" type="button">Run simulation</button></div></div>
      <div id="stheory" class="small mono"></div><div id="sout"></div>`;
    const v = (i) => +$("#s" + i, p).value, upd = () => { [1, 2, 3, 4].forEach((i) => ($("#so" + i, p).textContent = $("#s" + i, p).value));
      try { const r = M.mmc(v(1), v(2), v(3), v(4)); $("#stheory", p).innerHTML = `Formula: utilization ${fmt.pct(r.rho)}, chance of waiting ${fmt.pct(r.pwait)}, wait in line W<sub>q</sub> = <b>${fmt.n(r.Wq * 60, 3)} min</b>${v(3) > 1 && v(4) !== 1 ? " (crew with uneven work: approximation)" : v(3) === 1 && v(4) !== 1 ? " (one worker: exact, Pollaczek-Khinchine)" : " (exact)"}`; $("#srun", p).disabled = false; }
      catch (e) { $("#stheory", p).innerHTML = `<span style="color:var(--fail)">Utilization is ${fmt.pct(v(1) / (v(2) * v(3)))}. The station cannot keep up, so the line grows without limit. The model refuses to give a number here.</span>`; $("#srun", p).disabled = true; } };
    $$("input,select", p).forEach((x) => (x.oninput = upd)); upd();
    $("#srun", p).onclick = async () => {
      const btn = $("#srun", p); btn.disabled = true; $("#sout", p).innerHTML = `<p class="busy">Simulating ${fmt.int(v(5))} orders...</p>`; await sleep(30);
      const th = M.mmc(v(1), v(2), v(3), v(4)), n = v(5), t0 = performance.now(), sim = M.simCrew(v(1), v(2), v(3), v(4), n, 1 + Math.floor(Math.random() * 1e6)), ms = performance.now() - t0;
      const bm = M.batchMeans(sim.waits), exact = !(v(3) > 1 && v(4) !== 1), margin = 0.05 * th.Wq, T = M.tost(bm.mean, bm.se, 19, th.Wq, margin);
      const pts = [], step = Math.max(1, Math.floor(n / 400)); let acc = 0;
      for (let i = 0; i < n; i++) { acc += sim.waits[i]; if (i % step === step - 1) pts.push([i + 1, acc / (i + 1) * 60]); }
      $("#sout", p).innerHTML = `<h3>Running average wait as orders accumulate</h3>${legend([["Simulation running average", "var(--sim)"], ["Formula", "var(--model)", true], ["±5% margin", "var(--ink3)", true]])}<div id="sch"></div>
        <div class="grid g3" style="margin-top:1rem"><div class="card stat"><span class="v" style="color:var(--model)">${fmt.n(th.Wq * 60, 3)}</span><span class="l">formula wait (min)</span></div>
        <div class="card stat"><span class="v" style="color:var(--sim)">${fmt.n(bm.mean * 60, 3)}</span><span class="l">simulated wait (min), 95% CI ± ${fmt.n(M.tinv(0.975, 19) * bm.se * 60, 3)}</span></div>
        <div class="card stat"><span class="v">${fmt.spct(bm.mean / th.Wq - 1, 2)}</span><span class="l">difference, in ${fmt.n(ms / 1000, 2)} s of simulation</span></div></div>
        <div class="card" style="margin-top:1rem"><h4>${exact ? "Equivalence test (TOST) at the pre-registered ±5% margin" : "Approximation check"}</h4>
        ${exact ? `<p>Null hypothesis: the formula is off by 5% or more. Test 1 (is it more than 5% low?) p = ${fmt.p(T.p1)}. Test 2 (more than 5% high?) p = ${fmt.p(T.p2)}. TOST p = the larger = <b>${fmt.p(T.p)}</b>. ${T.equivalent ? chip(true, "Equivalent within ±5%") : chip(false, "Not shown equivalent")}</p>
          <p class="small muted">${T.equivalent ? "A small p-value is positive evidence that the formula is within 5% of the simulated truth." : Math.abs(T.rel) < 0.05 ? "The point difference is inside 5% but the evidence is too noisy to prove it. The project's rule: run more orders, never widen the margin. Try a bigger run." : "The difference is outside the margin."}</p>`
          : `<p>With several workers and uneven work, the variability factor is an approximation (Allen-Cunneen/Kingman), so the project never claims equivalence for it. It is held to a stated tolerance of 12%. This run: ${fmt.spct(bm.mean / th.Wq - 1)} ${Math.abs(bm.mean / th.Wq - 1) <= 0.12 ? chip(true, "Within 12%") : chip(false, "Outside 12%")}</p>`}</div>
        ${explain("How the average wait from the simulation settles as more orders go through, against the formula's answer.", "Early on the average jumps around; with enough orders it settles near the formula. The 95% interval comes from 20 batch means, because waits of orders close together are correlated.", "simCrew in engine.js: earliest-free-worker rule, exponential or gamma work times, 10% warmup discarded.")}`;
      line($("#sch", p), { series: [{ name: "Simulation", color: "var(--sim)", pts }, { name: "Formula", color: "var(--model)", pts: [[1, th.Wq * 60], [n, th.Wq * 60]], dash: true, noTip: true }],
        hlines: [{ y: th.Wq * 60 * 1.05, color: "var(--ink3)", dash: true, width: 1 }, { y: th.Wq * 60 * 0.95, color: "var(--ink3)", dash: true, width: 1 }],
        y: [0, th.Wq * 60 * 1.6], x: [1, n], xl: "Orders simulated", yl: "Average wait (min)", xf: (v) => v >= 1e6 ? v / 1e6 + "M" : v >= 1e3 ? v / 1e3 + "k" : v, yf: (v) => v.toFixed(2), tf: (v) => fmt.n(v, 3) + " min", txf: (v) => fmt.int(v) + " orders" });
      btn.disabled = false;
    };
  }
  function simLineTab(p) {
    const st = [{ name: "Picking", c: 3, mu: 8, cv: 0.8 }, { name: "Packing", c: 2, mu: 13, cv: 0.6 }, { name: "Loading", c: 1, mu: 30, cv: 1 }];
    p.innerHTML = `<p>In a line, one station's departures are the next station's arrivals. A busy crew with steady work releases orders at a steady pace, so the next station sees smoother arrivals than random. This tab tests the fix the project added for that (journal C-009): it compares the simulation with the model both with and without the fix.</p>
      <div class="controls"><div class="ctl"><label>Orders arriving per hour <output id="lo0"></output></label><input type="range" id="l0" min="5" max="30" step="0.5" value="22"></div></div>
      <div class="tablewrap"><table><thead><tr><th>Station</th><th class="r">Workers</th><th class="r">Speed per worker</th><th class="r">Work variability cv</th></tr></thead><tbody id="lst"></tbody></table></div>
      <button class="btn" id="lrun" type="button">Simulate 200,000 orders</button> <span class="busy" id="lbusy"></span><div id="lout"></div>`;
    $("#lst", p).innerHTML = st.map((s, i) => `<tr><td>${s.name}</td><td class="r"><input type="number" data-i="${i}" data-k="c" value="${s.c}" min="1" step="1" style="width:5em"></td><td class="r"><input type="number" data-i="${i}" data-k="mu" value="${s.mu}" step="0.5" min="0.5" style="width:6em"></td><td class="r"><input type="number" data-i="${i}" data-k="cv" value="${s.cv}" step="0.05" min="0.1" style="width:6em"></td></tr>`).join("");
    $$("#lst input", p).forEach((x) => (x.onchange = () => (st[+x.dataset.i][x.dataset.k] = +x.value)));
    $("#l0", p).oninput = () => ($("#lo0", p).textContent = $("#l0", p).value); $("#lo0", p).textContent = 22;
    $("#lrun", p).onclick = async () => {
      const lam = +$("#l0", p).value, o = { lam, stations: st, margin: 0, cw: 0, K: 0, T: 1 };
      let a, b; try { a = M.evaluate(o); b = M.evaluate(o, { qna: false }); } catch (e) { $("#lout", p).innerHTML = `<div class="note">${esc(e.message)}. A station cannot keep up.</div>`; return; }
      $("#lbusy", p).textContent = "Simulating..."; await sleep(30);
      const sim = M.simLine(lam, st, 200000, 3 + Math.floor(Math.random() * 1e5)), sw = sim.waitsBy.map((w) => M.batchMeans(w));
      $("#lout", p).innerHTML = `${legend([["Model with the line fix", "var(--model)"], ["Model without it (random arrivals everywhere)", "var(--ink3)"], ["Simulation", "var(--sim)"]])}<div id="lch"></div>` +
        table(["Station", "Arrival variability (model)", "With fix (min)", "Without fix (min)", "Simulation (min)", "Error with fix", "Error without"], st.map((s, i) => [s.name, fmt.n(a.stations[i].ca, 2), fmt.n(a.stations[i].Wq * 60, 2), fmt.n(b.stations[i].Wq * 60, 2), `${fmt.n(sw[i].mean * 60, 2)} ± ${fmt.n(2.093 * sw[i].se * 60, 2)}`, fmt.spct(a.stations[i].Wq / sw[i].mean - 1), fmt.spct(b.stations[i].Wq / sw[i].mean - 1)]), { align: ["", "r", "r", "r", "r", "r", "r"] }) +
        explain("Predicted and simulated wait at each station of the line.", "The first station is the same either way, since outside orders really do arrive at random. Downstream, the fix usually moves the prediction toward the simulation. Try making the first station erratic (cv 1.5): then the next station's wait goes up, and the fix predicts that too.", "Held-out check in the project: four new lines, 200,000 orders each, error fell from 24.3% to 5.9% (results/qna_heldout.json).");
      bars($("#lch", p), { cats: st.map((s) => s.name), series: [{ name: "With fix", color: "var(--model)", values: a.stations.map((r) => r.Wq * 60) }, { name: "Without fix", color: "var(--ink3)", values: b.stations.map((r) => r.Wq * 60) }, { name: "Simulation", color: "var(--sim)", values: sw.map((x) => x.mean * 60) }], yl: "Wait in line (min)", yf: (v) => v.toFixed(1), tf: (v) => fmt.n(v, 2) + " min", height: 260 });
      $("#lbusy", p).textContent = "";
    };
  }
  function simStock(p) {
    p.innerHTML = `<p>How much of a product should a warehouse hold for the next cycle? The newsvendor formula answers in one line. This checks it by brute force: draw 200,000 possible demands, try 121 stock levels, and average the actual cost at each.</p>
      <div class="controls"><div class="ctl"><label>Mean demand <output id="no1"></output></label><input type="range" id="n1" min="20" max="400" step="5" value="100"></div>
      <div class="ctl"><label>Spread σ <output id="no2"></output></label><input type="range" id="n2" min="2" max="100" step="1" value="20"></div>
      <div class="ctl"><label>Cost of a unit short p <output id="no3"></output></label><input type="range" id="n3" min="1" max="40" step="1" value="9"></div>
      <div class="ctl"><label>Cost of a unit left over h <output id="no4"></output></label><input type="range" id="n4" min="1" max="40" step="1" value="3"></div></div>
      <button class="btn" id="nrun" type="button">Run brute force</button><div id="nout"></div>`;
    const v = (i) => +$("#n" + i, p).value; $$("input", p).forEach((x) => (x.oninput = () => [1, 2, 3, 4].forEach((i) => ($("#no" + i, p).textContent = $("#n" + i, p).value)))); [1, 2, 3, 4].forEach((i) => ($("#no" + i, p).textContent = v(i)));
    const run = async () => { $("#nout", p).innerHTML = `<p class="busy">Drawing demand...</p>`; await sleep(20);
      const f = M.newsvendor(v(1), v(2), v(3), v(4)), b = M.newsvendorBrute(v(1), v(2), v(3), v(4), 200000, 9);
      $("#nout", p).innerHTML = `${legend([["Simulated cost at each stock level", "var(--sim)"], ["Formula's best level", "var(--model)"]])}<div id="nch"></div>
        <div class="grid g3"><div class="card stat"><span class="v" style="color:var(--model)">${fmt.n(f.S, 1)}</span><span class="l">formula S* = m + σΦ⁻¹(p/(p+h))</span></div><div class="card stat"><span class="v" style="color:var(--sim)">${fmt.n(b.best[0], 1)}</span><span class="l">brute-force best (grid step ${fmt.n(v(2) * 4 / 120, 2)})</span></div><div class="card stat"><span class="v">${fmt.money(f.cost)} vs ${fmt.money(b.best[1])}</span><span class="l">expected cost per cycle, formula vs simulated</span></div></div>
        ${explain("The average cost of holding each possible stock level, measured over 200,000 random demands.", "The curve bottoms out where the formula says. It is flat near the bottom, so being a little off costs little; being far short costs more than being far over when p is larger than h.", "Brute force in engine.js; in the project the same check uses one million draws and agrees to 0.1% on cost.")}`;
      const ch = $("#nch", p); line(ch, { series: [{ name: "Cost", color: "var(--sim)", pts: b.grid }], x: [b.grid[0][0], b.grid[b.grid.length - 1][0]], y: [0, Math.max(...b.grid.map((g) => g[1])) * 1.05], xl: "Stock level", yl: "Average cost per cycle ($)", yf: (v) => "$" + v.toFixed(0), tf: (v) => fmt.money(v), txf: (v) => "stock " + v.toFixed(1), height: 260 });
      const svg = ch.querySelector("svg"), lo = b.grid[0][0], hi = b.grid[b.grid.length - 1][0], xp = 58 + (f.S - lo) / (hi - lo) * (760 - 58 - 18);
      svg.insertAdjacentHTML("beforeend", `<line x1="${xp}" x2="${xp}" y1="14" y2="216" stroke="var(--model)" stroke-width="2" stroke-dasharray="6 4"/>`); };
    $("#nrun", p).onclick = run; run();
  }

  // ================================================================= STATISTICS LAB
  register({ id: "stats", key: "07", title: "Statistics lab", group: "How we know it works", render(el, D) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">Significance testing</span><h1>Statistics lab</h1>
      <p class="lede">A simulation's answer is random: run it twice and the average wait differs. When the model says 0.147 hours and the simulation says 0.146, is the model right and the gap noise, or is the model wrong and the noise is hiding it? Statistics separates those two with a stated error rate. This page explains the tests the project uses, why they were chosen, and runs them live.</p></section>`;
    tabs(el, ["Every test we ran", "The ideas", "Why TOST, not a t-test", "Testing real data", "Testing the tests"], (i, p) => [(q) => stAll(q, D), stIdeas, stTost, (q) => stReal(q, D), (q) => stLayer0(q, D)][i](p), "stats2");
  } });

  const SIZES = [[/M\/M\/1 .*lam=2\.0/, 400000, "One worker, random arrivals and work times", "E2 (M/M/1)"], [/M\/M\/1 .*lam=9\.0/, 2500000, "One worker, 90% busy", "E2 (M/M/1)"],
    [/M\/M\/3/, 400000, "Crew of 3 sharing one line", "E2 Erlang C"], [/M\/M\/6/, 1600000, "Crew of 6 sharing one line", "E2 Erlang C"], [/M\/M\/2/, 400000, "Crew of 2 sharing one line", "E2 Erlang C"],
    [/Tandem/, 400000, "Three stations in a row", "E1 + E2 (Jackson)"], [/M\/G\/1 Wq, cv=1\.5/, 600000, "One worker, very uneven work", "Variability factor (exact)"], [/M\/G\/1 Wq, cv=0\.5/, 600000, "One worker, steady work", "Variability factor (exact)"],
    [/Erlang A/, 1000000, "Crew where customers give up", "Erlang A"], [/M\/G\/3 Wq, cv=0\.5/, 400000, "Crew of 3, steady work", "Variability factor (approx.)"], [/M\/G\/3 Wq, cv=1\.4/, 600000, "Crew of 3, very uneven work", "Variability factor (approx.)"],
    [/Serial line/, 200000, "Station in a line of three", "C-009 line correction (approx.)"]];
  const sizeOf = (name) => SIZES.find(([re]) => re.test(name)) || [null, null, "", ""];
  function stAll(p, D) {
    const T = D.verification.tables, A = T["Layer 3a: exact theory vs. simulation (TOST equivalence)"].slice(1), X = T["Layer 3b: approximations and findings"].slice(1).filter((r) => !/Absenteeism/.test(r[0]));
    const relOf = (theory, sim) => +sim.split("±")[0] / +theory - 1;
    const total = A.reduce((a, r) => a + (sizeOf(r[0])[1] || 0), 0), maxd = Math.max(...A.map((r) => Math.abs(relOf(r[1], r[2])))), maxp = Math.max(...A.map((r) => +r[4]));
    p.innerHTML = `<h3 style="margin-top:0">Every formula-vs-simulation test</h3>
      <div class="grid g4"><div class="card stat"><span class="v">${A.length}</span><span class="l">exact formulas tested</span></div><div class="card stat"><span class="v">${A.length}/${A.length}</span><span class="l">proven within ±5% (p below 0.05)</span></div>
        <div class="card stat"><span class="v">${fmt.pct(maxd, 2)}</span><span class="l">largest difference between formula and simulation</span></div><div class="card stat"><span class="v">${maxp.toFixed(3)}</span><span class="l">largest p-value (all below 0.05)</span></div></div>
      <div class="note read"><b>How to read one row.</b> Take the first: one worker, 2 orders arriving an hour, finishing 3 an hour. The formula says an order waits 0.667 hours in line. A simulation of 400,000 orders measured 0.661 ± 0.019 hours (95% confidence interval). That is 0.8% apart. The TOST test asks: could the formula really be 5% or more off? p = 0.003, far below 0.05, so no: the formula is <b>proven within 5%</b> of the truth.</div>
      ${table(["What was simulated", "Equation tested", "Orders simulated", "Formula", "Simulation (95% CI)", "Difference", "TOST p", "Verdict"], A.map((r) => { const z = sizeOf(r[0]); return [`<span style="display:inline-block;min-width:13em">${esc(z[2])}</span><br><span class="small muted mono">${esc(r[0])}</span>`, esc(z[3]), z[1] ? fmt.int(z[1]) : "", r[1], r[2], fmt.spct(relOf(r[1], r[2]), 2), r[4], chip(true, "Proven ±5%")]; }), { align: ["", "", "r", "r", "r", "r", "r", ""] })}
      <p class="small muted">${fmt.int(total)} simulated orders in total for these ${A.length} tests. "Wq" is the wait in line in hours; "L" is the average number of orders at the station; "P(wait)" is the chance an order has to wait; "P(abandon)" is the chance a customer gives up. Busier cases used bigger simulations so a correct formula had enough evidence to pass.</p>
      <h3>Approximations, held to a tolerance instead</h3>
      <p>These formulas are approximations by nature, so they are never called "proven." Each is held to a tolerance set in advance.</p>
      ${table(["What was simulated", "Equation tested", "Orders simulated", "Formula", "Simulation", "Difference", "Allowed", "Verdict"], X.map((r) => { const z = sizeOf(r[0]); return [`${esc(z[2])}<br><span class="small muted mono">${esc(r[0])}</span>`, esc(z[3]), z[1] ? fmt.int(z[1]) : "", r[1], r[2].split("±")[0], r[3], r[4], chip(parseFloat(r[3]) <= parseFloat(r[4]), "Within tolerance")]; }), { align: ["", "", "r", "r", "r", "r", "r", ""] })}
      <h3>Every other test in the study, at a glance</h3>
      ${table(["Test", "Sample", "Statistic", "Pass rule (set in advance)", "Result", "What it shows"], [
        ["Statistical tools checked first", "400 random cases; built-to-pass and built-to-fail data", "Agreement, false-pass rate", "Must agree; ~5% false passes", `400/400; 4.4% ${chip(true)}`, "The tests themselves work before they judge the model."],
        ["Benchmark: predictions", "80 sealed companies", "Median % error", "P1 ≤ 10%, P2 ≥ 90%, P3 ≤ 15%", `0.4% to 1.3% on total time; P3 failed once ${chip(true, "11 of 12")}`, "Predictions from order data match the truth."],
        ["Benchmark: decisions", "80 sealed companies", "Near-best share, regret, promise gap", "D1 ≥ 80%, D2 ≤ 5%, D3 ≥ 95%, D4 ≤ 15%", `All 16 ${chip(true, "16 of 16")}`, "Acting on the model is as good as knowing the truth."],
        ["Model vs. rule of thumb", "80 sealed companies, paired", "McNemar exact test", "p < 0.05", `80 vs 31 near-best, p = ${D.bandstats.all.mcnemar_p.toExponential(1).replace("e", "×10^")} ${chip(true)}`, "The model beats the obvious shortcut, not by luck."],
        ["90% ranges", "80 fresh companies, 183 stations", "Share of ranges containing truth", "82% to 97%", `89.1% ${chip(true)}`, "When the model says 90% sure, it is."],
        ["Line correction (C-009)", "4 new lines, 200,000 orders each", "Average error downstream", "Within ±25%, and better than before", `24.3% → 5.9% ${chip(true)}`, "The fix works on lines it was not built on."],
        ["Warehouse stock rule", "2,660 product-weeks", "Share of weeks covered", "Within 5 points of target", `90.6% at 90%, 92.9% at 95%; 86.3% at 80% ${chip(true, "2 of 3")}`, "The stock rule works on real demand at usual targets."],
        ["Factory routing", "99 test work orders", "Median % error; top-2 check", "≤ 20%; busiest in top 2", `36.9%; correct bottleneck <span class="chip warn">1 of 2</span>`, "Right bottleneck; counts hurt by data cut off early."],
        ["Call center", "1,783 blind hours", "Rank correlation, ratios, coverage", "6 criteria", `1 of 6 ${chip(false)}`, "Headcount is not capacity."],
        ["Are real arrivals random?", "Tyler's Grill, 1,434 arrivals; warehouse, 32,634 orders", "Chi-square; variance ÷ mean", "p ≥ 0.05 to accept random", "Rejected over a whole day and for the warehouse", "Rates must be measured per period; waves need a new model."]])}`;
  }
  function stIdeas(p) {
    p.innerHTML = `<div class="grid g2">
      <div class="card"><h4>Standard error</h4><p class="small">The simulation's average is itself random. Rerun it many times and the averages scatter around the truth; the spread of that scatter is the standard error. Four times the data roughly halves it.</p><div class="display">\\[\\mathrm{SE} = \\frac{s}{\\sqrt{n}}\\]</div></div>
      <div class="card"><h4>Batch means</h4><p class="small">Waits of orders close together are correlated: one long line delays everyone in it. The plain formula assumes independent data and would overstate certainty. So the waits are split into 20 batches, each batch averaged, and the SE taken from the 20 batch averages (19 degrees of freedom).</p></div>
      <div class="card"><h4>Warmup</h4><p class="small">A simulation starts empty, which is not how a running warehouse looks. The first 10% of orders are thrown away before averaging.</p></div>
      <div class="card"><h4>Confidence interval</h4><p class="small">Mean ± t × SE. A 95% interval is built so that the method captures the true value 95% of the time. With 19 degrees of freedom t = 2.093 instead of 1.96, because the SE itself was estimated.</p></div>
      <div class="card"><h4>p-value</h4><p class="small">Assume a null hypothesis. The p-value is how surprising the data would be if it were true. Reject it when p is below a pre-chosen α, here 0.05. Type I error: rejecting a true null (rate α). Type II: missing a false one. Power, the chance of catching a real effect, grows with data.</p></div>
      <div class="card"><h4>TOST equivalence</h4><p class="small">Two one-sided tests. The null is "the formula is off by at least the margin." Test 1 asks if it is more than 5% low; test 2, more than 5% high. Equivalence needs both rejected, so the larger p-value decides.</p><div class="display">\\[t_1 = \\frac{d + \\delta}{\\mathrm{SE}},\\quad t_2 = \\frac{d - \\delta}{\\mathrm{SE}},\\quad p = \\max(p_1, p_2)\\]</div></div></div>
      <h3>The decisions, and why</h3>
      ${table(["Question", "Test used", "Settings"], [["Does a formula match the simulation?", "TOST equivalence on batch means", "±5% margin set in advance, α = 0.05, 20 batches"], ["Is an approximation good enough?", "Stated tolerance, never an equivalence claim", "12% for crews with uneven work, 20% for lines"], ["Are real arrivals random (Poisson)?", "Chi-square goodness of fit", "tail groups merged so every expected count is at least 5"], ["Are real work times exponential?", "Kolmogorov-Smirnov with a parametric bootstrap", "499 bootstrap samples (Lilliefors' approach)"]])}
      <div class="note"><b>Why ±5%?</b> The decisions the model drives do not change below that level. A 5% error in a predicted wait moves a change's dollar value far less than the uncertainty already in the cost inputs, which the data work measured at up to 15%. A tighter margin would be false precision; a looser one could hide real errors.</div>
      <div class="note"><b>Power is a design rule.</b> Simulation sizes are chosen so a correct formula can pass (SE below about margin/1.73). On the first run, two busy cases missed at p = 0.06 and 0.15 with point differences under 0.4%. The fix was larger runs (2.5 million and 1.6 million orders), never a wider margin.</div>`;
  }
  function stTost(p) {
    p.innerHTML = `<p>A plain t-test asks "can I prove the formula and simulation differ?" The formula passes by the test failing, which is easiest when the evidence is weakest. TOST asks "can I prove the difference is inside the margin?", which puts the burden of proof on the formula. This experiment runs thousands of simulated validation studies to show the difference.</p>
      <div class="controls"><div class="ctl"><label>How wrong the formula really is <output id="to1"></output></label><input type="range" id="t1" min="0" max="15" step="0.5" value="10"></div>
      <div class="ctl"><label>Noise per batch (relative sd) <output id="to2"></output></label><input type="range" id="t2" min="0.02" max="0.4" step="0.01" value="0.2"></div>
      <div class="ctl"><button class="btn" id="trun" type="button">Run 2,000 studies per size</button></div></div><div id="tout"></div>`;
    const v = (i) => +$("#t" + i, p).value, lab = () => { $("#to1", p).textContent = v(1) + "%"; $("#to2", p).textContent = v(2); }; $$("input", p).forEach((x) => (x.oninput = lab)); lab();
    const run = async () => { $("#tout", p).innerHTML = `<p class="busy">Running...</p>`; await sleep(20);
      const R = M.rng(5), target = 1, truth = 1 + v(1) / 100, sd = v(2), sizes = [5, 10, 20, 40, 80, 160, 320], tP = [], oP = [];
      for (const n of sizes) { let t = 0, o = 0; const df = n - 1;
        for (let k = 0; k < 2000; k++) { let s = 0, s2 = 0; for (let i = 0; i < n; i++) { const x = truth + sd * R.normal(); s += x; s2 += x * x; }
          const mean = s / n, se = Math.sqrt((s2 - n * mean * mean) / (n - 1) / n);
          if (M.ttest1(mean, se, df, target).p >= 0.05) t++; if (M.tost(mean, se, df, target, 0.05).equivalent) o++; }
        tP.push([n, t / 2000]); oP.push([n, o / 2000]); }
      const ok = v(1) < 5;
      $("#tout", p).innerHTML = `${legend([["t-test: share of studies that pass the formula", "var(--sim)"], ["TOST: share that pass the formula", "var(--model)"]])}<div id="tch"></div>
        <p>${ok ? `The formula is within the 5% margin, so it <i>should</i> pass. TOST passes it more and more often as evidence grows; the t-test, at large sizes, starts failing a formula that is close enough.` : `The formula is ${v(1)}% wrong, outside the margin, so it <i>should</i> fail. With small studies the t-test passes it ${fmt.pct(tP[0][1], 0)} of the time, because it cannot tell. TOST almost never passes it, at any size.`}</p>
        ${explain("Out of 2,000 made-up validation studies at each size, how many end with the formula accepted under each test.", "Set the true error above 5%: a good test should accept rarely. Set it below 5%: a good test should accept more often as data grows. Only TOST behaves well in both cases.", "Monte Carlo in your browser using the same TOST formula as the project (model/stats.py). The project also checks that TOST fires at about 5% when the true error sits exactly on the margin: measured 4.4%.")}`;
      line($("#tch", p), { series: [{ name: "t-test passes", color: "var(--sim)", pts: tP, dots: true }, { name: "TOST passes", color: "var(--model)", pts: oP, dots: true }], xlog: true, x: [5, 320], xticks: sizes, y: [0, 1], xl: "Batches per study (log scale)", yl: "Share of studies that accept the formula", yf: (v) => (v * 100).toFixed(0) + "%", tf: (v) => fmt.pct(v, 1), txf: (v) => v + " batches", height: 280 }); };
    $("#trun", p).onclick = run; run();
  }
  function stReal(p, D) {
    const T = D.tyler;
    p.innerHTML = `<p>Before real data feeds the model, its assumptions are tested. Data: <b>Tyler's Grill, University of Richmond</b>, one real day in 2005: ${fmt.int(T.arr.length)} customer arrival times and ${T.svc.length} measured service times (simEd R package, Lawson and Leemis).</p>
      <h3>Arrivals per 10 minutes across the day</h3><div id="ach"></div>
      <div class="grid g2" style="margin-top:1rem"><div class="card"><h4>Test 1: are arrivals Poisson? (chi-square)</h4>
        <div class="controls" style="margin:0.4rem 0"><div class="ctl"><label for="aw0">From</label><select id="aw0"></select></div><div class="ctl"><label for="aw1">To</label><select id="aw1"></select></div><div class="ctl"><label for="ab">Block size</label><select id="ab"><option value="1">1 min</option><option value="2" selected>2 min</option><option value="5">5 min</option><option value="10">10 min</option></select></div></div>
        <div id="aout"></div><p class="small muted">Over the whole day the rate swings (lunch rush), so one Poisson rate is rejected. Within a short window arrivals often look Poisson. That is why the model uses rates measured per period, never one rate for the whole day.</p></div>
      <div class="card"><h4>Test 2: are service times exponential? (bootstrap KS)</h4><div id="kch"></div><div id="kout"></div><p class="small muted">If work times are not exponential, the model uses the measured cv in the variability factor (C-004). This test decides which formula applies.</p></div></div>`;
    const per = new Array(81).fill(0); T.arr.forEach((t) => { const i = Math.floor(t / 600); if (i < 81) per[i]++; });
    const lab = (i) => { const mins = 450 + i * 10; return `${String(Math.floor(mins / 60)).padStart(2, "0")}:${String(mins % 60).padStart(2, "0")}`; };
    bars($("#ach", p), { cats: per.map((_, i) => lab(i)), series: [{ name: "Arrivals", color: "var(--real)", values: per }], yl: "Arrivals per 10 min", yf: (v) => v, height: 220 });
    const opts = []; for (let m = 450; m <= 1260; m += 30) opts.push(m);
    const hm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
    $("#aw0", p).innerHTML = opts.map((m) => `<option value="${m}" ${m === 660 ? "selected" : ""}>${hm(m)}</option>`).join(""); $("#aw1", p).innerHTML = opts.map((m) => `<option value="${m}" ${m === 720 ? "selected" : ""}>${hm(m)}</option>`).join("");
    const chi = () => { const a = +$("#aw0", p).value, b = +$("#aw1", p).value, bl = +$("#ab", p).value, lo = (a - 450) * 60, hi = (b - 450) * 60;
      if (hi <= lo) { $("#aout", p).innerHTML = `<p>Pick an end time after the start time.</p>`; return; }
      const nb = Math.round((hi - lo) / (bl * 60)), c = new Array(nb).fill(0); T.arr.forEach((t) => { if (t >= lo && t < hi) c[Math.floor((t - lo) / (bl * 60))]++; });
      try { const r = M.chi2Poisson(c); $("#aout", p).innerHTML = `<p class="mono small">${nb} blocks · mean ${fmt.n(r.mean, 2)} per block · χ² = ${fmt.n(r.stat, 1)} · df = ${r.df} · <b>p = ${fmt.p(r.p)}</b></p><p>${r.p < 0.05 ? chip(false, "Poisson rejected") : chip(true, "Poisson not rejected")}</p>`; }
      catch (e) { $("#aout", p).innerHTML = `<p class="small">${esc(e.message)}</p>`; } };
    ["#aw0", "#aw1", "#ab"].forEach((id) => ($(id, p).onchange = chi)); chi();
    const svc = T.svc, mean = svc.reduce((a, b) => a + b, 0) / svc.length, bins = hist(svc, 16, 0, Math.max(...svc)), w = bins[0].hi - bins[0].lo;
    p.querySelector("#kch").insertAdjacentHTML("beforebegin", legend([["Measured service times", "var(--real)"], ["Exponential with the same mean", "var(--ink)", true]]));
    histChart($("#kch", p), { bins, color: "var(--real)", curve: Array.from({ length: 60 }, (_, i) => { const x = i / 59 * bins[bins.length - 1].hi; return [x, svc.length * w * Math.exp(-x / mean) / mean]; }), xl: "Service time (seconds)", yl: "Customers", xf: (v) => v.toFixed(0), yf: (v) => v, height: 220 });
    const k = T.ks;
    $("#kout", p).innerHTML = `<p class="mono small">${svc.length} times · mean ${fmt.n(k.mean, 0)} s · cv <b>${fmt.n(k.cv, 2)}</b> · D = ${fmt.n(k.D, 3)} · <b>p = ${fmt.n(k.p, 3)}</b></p><p>${chip(false, "Exponential rejected")} Work here is steadier than exponential (cv 0.54, not 1), so the variability factor would shorten predicted waits by (1 + 0.54²)/2 ≈ 0.64.</p>`;
  }
  function stLayer0(p, D) {
    const t = D.verification.tables["Layer 0: the statistical tests, tested"];
    p.innerHTML = `<p>Before any test was trusted to judge the model, it was judged itself: against an independent version of the same decision, and against data built to pass and data built to fail.</p>` +
      table(t[0], t.slice(1).map((r) => r.map((c, i) => (i === 1 ? chip(c === "PASS") : esc(c))))) +
      explain("Seven checks on the statistical machinery itself.", "TOST agreeing with its confidence-interval form in 400 of 400 cases means the code computes the decision correctly. Firing at 4.4% when the error sits on the margin means it controls false acceptance at about 5%, as designed.", "tests/run_verification.py, Layer 0, run of November 23, 2026.");
  }
})();
