/* views_is3.js: Independent Study 3 data room. Loads is3.json, and one month of raw rows at a time from is3_raw/. */
(function () {
  "use strict";
  const { $, $$, esc, fmt, chip, table, explain, register, tabs, line, bars, legend } = UI;
  let J = null;
  const RAWCACHE = {};
  const FATE_NAME = { kept: "Kept as sales", R1: "R1 exact duplicate", R2: "R2 non-product code", R3: "R3 bad-debt entry", R4: "R4 price 0 or below", R5: "R5 negative qty, not a cancellation", R6: "R6 cancellation line" };
  const COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country", "fate", "source_row"];

  function parseCSV(text) { // RFC 4180: quoted fields, doubled quotes, commas and newlines inside quotes
    const rows = []; let row = [], f = "", q = false;
    for (let i = 0; i < text.length; i++) { const c = text[i];
      if (q) { if (c === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; } else f += c; continue; }
      if (c === '"') q = true; else if (c === ",") { row.push(f); f = ""; } else if (c === "\n") { row.push(f); rows.push(row); row = []; f = ""; } else if (c !== "\r") f += c; }
    if (f.length || row.length) { row.push(f); rows.push(row); }
    return rows;
  }
  async function loadMonth(m, status) {
    if (RAWCACHE[m]) return RAWCACHE[m];
    const res = await fetch(`is3_raw/${m}.csv`); if (!res.ok) throw new Error(`Could not load ${m}`);
    const reader = res.body.getReader(), parts = []; let got = 0;
    for (;;) { const { done, value } = await reader.read(); if (done) break; parts.push(value); got += value.length; status(`Loading ${m}: ${(got / 1e6).toFixed(1)} MB`); }
    const text = new TextDecoder().decode(await new Blob(parts).arrayBuffer());
    const rows = parseCSV(text); const head = rows.shift();
    if (head.join(",") !== COLS.join(",")) throw new Error("Unexpected columns in " + m);
    RAWCACHE[m] = rows.filter((r) => r.length === COLS.length);
    return RAWCACHE[m];
  }

  register({ id: "is3", key: "", title: "Independent Study 3", group: "Independent Study 3", render(el) {
    const ok = (t) => chip(true, t || "Done"), mixed = (t) => `<span class="chip warn">${t || "Done, mixed"}</span>`, open = (t) => `<span class="chip">${t}</span>`;
    const rows = [
      ["1. Build a data room for a real company and audit year 1", "Online Retail II (a real UK giftware wholesaler, about 80 staff). Every one of 502,938 year-1 rows has a recorded fate; cleaning reconciles exactly; the audit found that invoice time is order time and that sales hide demand when an item is out of stock", "#is3data", "IS3 data room", ok()],
      ["2. Derive and test fixes for waves, skewed demand and seasons", "D11 exact stock rule for lumpy demand (Panjer recursion, checked against FFT), passed 6 of 6. Wave arrivals C-017 to C-019: stress benchmark exposed a defect, fixed, replication 4 of 4. Hour-by-hour queue method 2 of 3", "#is3tests", "IS3 Step 2 tests", ok()],
      ["3. Machine learning vs a simple forecast, scored in dollars", "LightGBM kept because it was 3.5% cheaper in stock cost on year 1, and it stayed 4.8% cheaper on the unseen year 2", "#is3tests", "IS3 Step 2 tests", ok()],
      ["4. Rehearse on a lookalike company before touching the real holdout", "First rehearsal failed 0 of 3 (fixed 90% target, short size history). Fixes D13 to D15 written down first; a fresh lookalike then passed 2 of 3 (value within 7%, cost still 2x the best possible)", "#is3tests", "IS3 Step 2 tests", mixed()],
      ["5. Run the full model on the company and rank every change", "Change inventory strategy: about GBP 400k a year realized if every short unit is a lost sale (model promised 817k). Re-slot fast movers: about 15k. Pick-to-light: about GBP 1k a year at 10 minutes per order, about 17k at 15; the value steps with whole pickers saved (C-029). Extra staff: never pays", "#is3tests", "IS3 Step 2 tests", ok()],
      ["6. Pre-registered backtest on sealed year 2, opened once", "7 of 7 criteria passed: stock cost down 50% vs the old rule, coverage 98.7% vs 99.3% promised over 110,611 product-weeks, ranking of changes held", "#is3tests", "IS3 Step 2 tests", ok("Done, 7 of 7")],
      ["7. Check the flow side on a second dataset (Olist)", "Not supported: small sellers' handling time is set by routines such as daily pickups, not by queues. Stated as a limit of the queue model", "#is3tests", "IS3 Step 2 tests", mixed("Done, not supported")],
    ];
    const after = [
      ["C-021", "Saving reported as a range over the share of short units that are lost sales: year 2 realized GBP 4,260 / 32,152 / 135,688 / 401,589 at 10 / 25 / 50 / 100% lost, 0.10 to 0.46 of the promise"],
      ["C-022", "Two bugs fixed: ranges near capacity, and a crash on unusual uploads"],
      ["C-023", "Outside-order unevenness measured instead of assumed (1.39 for this company); the general engine takes any demand shape"],
      ["C-024", "Independent simulation test of the demand-shape rule on three fresh companies built from this wholesaler's traits: 6 of 6 passed, 28% to 46% cheaper than the bell-curve rule"],
      ["C-025", "Tested whether the 2x over-promise is the model or the measurement: in six simulated companies whose own stockouts cut off sales, the true saving was 1.7 to 2.6 times the promise while the saving measured on sales was far lower or even negative. Year 2's figure is now reported as a measurement on sales, likely a floor"],
      ["C-026", "Supplier lead times added (D16): stock covers review plus lead time. Simulation with 1, 2 and 4 week lead times on three fresh companies: 27 of 27 gates passed, 17% to 24% cheaper than the textbook normal rule and 26% to 77% cheaper than ignoring lead time"],
      ["C-027", "Supplier lead times that vary from order to order (D17): stock covers demand over a random wait. Simulation on three fresh companies: 18 of 18 gates passed; 2.5% to 12% cheaper than planning on the average lead time"],
      ["C-029", "Reporting correction: pick-to-light's value steps with the number of whole pickers its 30% speed-up saves, so it does not cross one threshold at 15 minutes; earlier wording said \"pays only if picking takes 15+ minutes\""],
      ["C-028", "Forecast error added to the stock rule's spread and the target recalibrated from its own track record: the in-stock promise now comes true (within 0.06 points in three simulated companies; 99.28% vs 99.28% on an after-the-fact look at year 2). Cost was mixed (cheaper in 2 of 3 companies, 5.6% less saving on year 2), so this is an optional calibrated mode and the cost-minimizing rule stays the default"],
      ["Pilot", "Reads a distributor's QuickBooks or NetSuite export and backtests the stock rule on its own past months under locked rules (17 of 17 checks)"],
    ];
    const diff = [
      ["Data", "Simulations, 160 test companies, three public datasets", "One real company end to end, year 2 sealed then opened once, plus three research-calibrated simulated companies"],
      ["Stock rule", "Bell curve at a fixed 90% target, stock arrives at once", "Each product's real mix of small and bulk orders, target set by the cost of running short, covering supplier lead times, fixed or variable"],
      ["Arrivals", "Random arrivals assumed", "Waves (batches) handled; outside unevenness measured"],
      ["Forecast", "Average of recent weeks", "Machine learning, kept only because it saved money"],
      ["Money", "One dollar value per change", "A range over the lost-sales share, shown next to what actually happened"],
      ["Scope", "Distribution and production", "Distribution warehouses only"],
      ["Evidence", "87 checks, change log C-001 to C-013", "206 checks plus 17 pilot checks, change log C-001 to C-029"],
    ];
    el.innerHTML = `<section class="hero"><span class="eyebrow">Independent Study 3 · December 2026</span><h1>From a tested model to a real decision</h1>
      <p class="lede">The proposal: run the model on a real distributor end to end, keep the last year sealed, and see whether its recommendation holds up. Without a company to share data, the case company is a real UK wholesaler's public order history, and the model's newest pieces are tested on simulated companies built from that wholesaler's measured traits.</p></section>
      <h2 style="margin-top:0">What was promised and what was delivered</h2>
      ${table(["Plan step", "What was delivered", "See it", "Status"], rows.map((r) => [esc(r[0]), esc(r[1]), `<a href="${r[2]}">${r[3]}</a>`, r[4]]))}
      <p class="small">Still to write: the first full draft of the paper in APA 7, set aside while the model was finished.</p>
      <h2>Answer to the research question, for this company</h2>
      <div class="card"><p>Changing inventory strategy was the most valuable change at every lost-sales share above about 25%: if every short unit is a lost sale it was worth more than 25 times the best floor change (about GBP 400k vs 15k a year); at 25% lost it was worth about twice as much (32k vs 15k); below 10% to 25%, re-slotting fast movers wins. Adding staff never paid. Automation (pick-to-light) was worth about GBP 1,000 a year at 10 minutes per pick and about 17,000 at 15, because its 30% speed-up lets the warehouse drop one picker at some picking times and two at others (C-029). Measured on year 2's sales, realized savings were 10% to 46% of the promise depending on the lost-sales share. A follow-up test (C-025) showed that savings measured on sales run far below the true saving when stockouts cut sales off, so that figure is a floor, not proof the model over-promises; every dollar figure is given as a range.</p></div>
      <h2>What changed from Independent Study 2</h2>
      ${table(["", "Independent Study 2", "Independent Study 3"], diff.map((r) => r.map(esc)))}
      <h2>After the sealed test: changes and their tests</h2>
      ${table(["Entry", "What it did"], after.map((r) => [`<a href="#journal">${esc(r[0])}</a>`, esc(r[1])]))}
      <h2>Known limits</h2>
      <ul>
        <li><b>Promise vs reality is unsettled.</b> Measured on sales, year 2 realized 10% to 46% of the promise. C-025 shows sales-based measurement is biased down, so the true figure needs stock-on-hand records and the real lost-sales share from a distributor; the pilot asks for both.</li>
        <li><b>Lead times are simulated.</b> D16 (fixed waits) and D17 (waits that vary) passed on simulated companies. Lumpy items gained little over the normal rule, and minimum order quantities are not modeled.</li>
        <li><b>Queue model on tiny sellers.</b> Not supported by Olist; it needs warehouse scan times from a real distributor.</li>
        <li><b>No private distributor data.</b> The evidence is one real public wholesaler plus simulated companies built from its measured traits, so it shows the math works for demand like this wholesaler's. The pilot tool that would run the same test on any distributor's own export is built and was checked end to end on the public data.</li>
      </ul>`;
  } });

  register({ id: "is3data", key: "", title: "IS3 data room", group: "Independent Study 3", render(el) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">Independent Study 3 · the case company</span><h1>The data room: every raw row, every cleaning step</h1>
      <p class="lede">The model's case company is a UK online giftware wholesaler, founded in 1981, with about 80 staff, many of whose customers are wholesalers themselves (Chen, Sain, & Guo, 2012). This page holds its first year of transactions exactly as published, shows what happened to each row, and reports what the year-one audit found before the model is run.</p></section>
      <div id="is3-body"><p class="muted">Loading the data room...</p></div>`;
    (async () => {
      try { if (!J) J = await (await fetch("is3.json")).json(); } catch (e) { $("#is3-body", el).innerHTML = `<div class="note">Could not load is3.json. Reload to try again.</div>`; return; }
      draw($("#is3-body", el));
    })();
  } });

  // ================================================================= STEP 2 TESTS
  let PAIRS = null;
  register({ id: "is3tests", key: "", title: "IS3 Step 2 tests", group: "Independent Study 3", render(el) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">Independent Study 3 · fixing what the audit found</span><h1>Every test, and what it decided</h1>
      <p class="lede">The old stock rule assumes weekly demand follows a bell curve. This company's orders come in a few huge lines and many small ones. D11 replaces the bell curve with the exact distribution of a random number of order lines with sizes from the product's own history, then tests it on weeks the rule never saw.</p></section><div id="t-body"><p class="muted">Loading...</p></div>`;
    (async () => { try { if (!J) J = await (await fetch("is3.json")).json(); } catch (e) { $("#t-body", el).innerHTML = `<div class="note">Could not load is3.json.</div>`; return; } drawTests($("#t-body", el)); })();
  } });

  function drawTests(el) {
    const R = J.d11, s = R.gated, T = [0.8, 0.9, 0.95], pc = (x) => fmt.pct(x, 1), k = (r, t) => s[`${r}_${t}`];
    const SBd = J.scoreboard, tone = { pass: "pass", fail: "fail", info: "info", audit: "info" };
    const sbHTML = SBd ? `<h2 style="margin-top:0">Every IS3 test so far</h2>${table(["Stage", "Test", "Type", "Result"], SBd.rows.map((r) => [esc(r[0]), esc(r[1]), esc(r[2]), `<span class="chip ${tone[r[4]]}">${r[4] === "pass" ? "Pass" : r[4] === "fail" ? "Failed or partial" : "Recorded"}</span> ${esc(r[3])}`]))}
      <p class="small muted">Every gated test had its rules committed before it ran, and ran once. Failures stay in the record with their mechanism.</p>
      <h2>The decision for the case company, from year 1 only</h2>${table(["Change", "GBP per year (base case)"], SBd.ranked.map((x) => [esc(x.change.replace(/_/g, " ")), fmt.int(x.value_per_year)]), { align: ["", "r"] })}
      <ul><li><b>Inventory strategy comes first in every scenario,</b> even if only 10% of shortages are lost sales (${fmt.int(SBd.lost_sales_sweep[0].model_value_per_year)} a year).</li>
      <li><b>Pick-to-light's value is a staircase in whole pickers.</b> It nets about GBP 1,000 a year when the speed-up saves one picker and 17,000 to 33,000 when it saves two or three, and which happens jumps back and forth with picking time (9, 12 and 14+ minutes save two; 10, 11 and 13 save one). Picking time is assumed here, so measure it before buying automation.</li>
      <li><b>Adding staff never pays here:</b> at this volume, orders hardly wait.</li>
      <li><b>Year-2 backtest, sealed and run once: 7 of 7 passed.</b> Realized cost fell 50% against the old rule, coverage was 98.7% against 99.3% predicted, and machine learning was 4.8% cheaper on the new year.</li>
      <li><b>Known weakness, confirmed:</b> the realized saving was 49% of the promise (51% in year 1). Treat the money figure as about double the likely saving.</li></ul>
      <h2>Step 2a in detail: the D11 test</h2>` : "";
    el.innerHTML = sbHTML + `<div class="grid g4">
        <div class="card stat"><span class="v">${R.passed}/${R.card.length}</span><span class="l">pre-registered criteria passed</span></div>
        <div class="card stat"><span class="v">${fmt.int(s.pairs)}</span><span class="l">product-weeks scored, Mar to Aug 2010</span></div>
        <div class="card stat"><span class="v">${pc(k("compound", 0.8))}</span><span class="l">delivered at an 80% target (old rule: ${pc(k("normal", 0.8))})</span></div>
        <div class="card stat"><span class="v">${fmt.pct(k("compound_meanS", 0.8) / k("normal_meanS", 0.8) - 1, 0)}</span><span class="l">stock held at 80% vs the old rule</span></div></div>
      <h2>How the test worked</h2>
      <ol><li><b>Rules first.</b> The criteria, weeks and products were written down and committed (commit 4de1356) before any product was scored.</li>
        <li><b>Only the past.</b> For each product and each week from March to August 2010, the stock level was built from the 12 weeks before it, then compared with that week's real demand.</li>
        <li><b>Three rules on the same data.</b> The new compound rule, the old bell-curve rule, and a plain "use the 12 weeks' own percentile" baseline.</li>
        <li><b>Run once.</b> Then every number was recomputed a second way: demand rebuilt with different code (0 of 79,824 differ) and 1,500 stock levels recomputed by the Panjer recursion instead of the FFT (0 differ).</li></ol>
      <h2>Scorecard</h2>${table(["ID", "Criterion", "Result", "Pass if", ""], R.card.map((c) => [c.id, esc(c.what),
        c.id === "D11-4" ? `${(c.value * 100).toFixed(1)} pts` : c.detail ? esc(c.detail) : pc(c.value),
        c.id === "D11-4" ? "within ±3 pts" : c.id === "D11-5" ? "compound smaller" : `${pc(c.band[0])} to ${pc(c.band[1])}`, chip(c.pass)]), { align: ["", "", "r", "", ""] })}
      <h2>All three rules</h2>${table(["Target", "Compound (new)", "Compound predicted", "Old bell curve", "Empirical", "Avg stock: new / old"],
        T.map((t) => [fmt.pct(t, 0), `<b>${pc(k("compound", t))}</b>`, pc(k("compound_pred", t)), pc(k("normal", t)), pc(k("empirical", t)), `${fmt.n(k("compound_meanS", t), 1)} / ${fmt.n(k("normal_meanS", t), 1)}`]), { align: ["", "r", "r", "r", "r", "r"] })}
      ${explain("The share of product-weeks whose real demand was at or below the stock level, for each rule and target. 'Predicted' is what the new rule said it would deliver; a whole-number stock level usually overshoots the target a little.",
        "Closer to the target is better, and closer to 'predicted' means the rule understands the product. At 80% the old rule over-covers by holding much more stock, the same failure IS2 found at a different company.",
        "results/is3_d11_test.json; docs/is3/D11_RESULTS.md")}
      <h2>What it means</h2><ul>
        <li><b>The fix works, and the old failure repeated on a second company.</b> At 80% the old rule delivered ${pc(k("normal", 0.8))} (IS2: 86.3%). The new rule delivered ${pc(k("compound", 0.8))}, almost exactly its prediction of ${pc(k("compound_pred", 0.8))}, with ${fmt.pct(1 - k("compound_meanS", 0.8) / k("normal_meanS", 0.8), 0)} less stock.</li>
        <li><b>A weakness at high targets.</b> The new rule falls further short of its own prediction as the target rises (${T.map((t) => ((k("compound", t) - k("compound_pred", t)) * 100).toFixed(1)).join(", ")} points). Rare very large orders are under-represented in 12 weeks. Recorded as a finding; any fix needs new data to prove.</li>
        <li><b>The pre-Christmas ramp breaks every fixed window,</b> as written down before the run: Sep to Nov coverage at 80% is ${pc(R.reported_sep_nov["compound_0.8"])}. That is the next fix: arrival rates that change through the year.</li>
        <li><b>Hidden stockouts didn't drive the result.</b> Removing stockout-looking weeks moved coverage by at most 0.4 points.</li></ul>
      <h2>Look up any product</h2>
      <div class="grid g4" style="align-items:end"><label>Product code<br><input type="text" id="t-p" value="85123A"></label>
        <label>Target<br><select id="t-t"><option value="0.8">80%</option><option value="0.9" selected>90%</option><option value="0.95">95%</option></select></label></div>
      <p id="t-s" class="small muted"></p>${legend([["Real demand", "var(--real)"], ["Stock level: new rule", "var(--model)"], ["Stock level: old rule", "var(--ink3)", true]])}<div id="t-ch"></div><div id="t-tb"></div>`;
    const show = async () => {
      if (!PAIRS) { $("#t-s", el).textContent = "Loading 79,824 product-weeks..."; const rows = parseCSV(await (await fetch("is3_d11_pairs.csv")).text()); PAIRS = { head: rows.shift(), rows: rows.filter((r) => r.length > 5) }; }
      const H = PAIRS.head, ix = (n) => H.indexOf(n), p = $("#t-p", el).value.trim().toUpperCase(), t = $("#t-t", el).value;
      const q = PAIRS.rows.filter((r) => r[ix("product")] === p);
      if (!q.length) { $("#t-s", el).textContent = `No scored weeks for ${p}. A product is scored in a week only if it had at least 6 order lines in the 12 weeks before.`; $("#t-ch", el).innerHTML = ""; $("#t-tb", el).innerHTML = ""; return; }
      const sc = ix(`Sc_${+t}`), sn = ix(`Sn_${+t}`), dm = ix("demand"), wk = ix("week");
      const hit = (c) => q.filter((r) => +r[dm] <= +r[c]).length;
      $("#t-s", el).textContent = `${p}: ${q.length} scored weeks. Demand stayed within the new rule's stock ${hit(sc)} times, the old rule's ${hit(sn)} times.`;
      line($("#t-ch", el), { height: 260, series: [{ name: "Real demand", color: "var(--real)", pts: q.map((r, i) => [i, +r[dm]]), dots: true }, { name: "New rule", color: "var(--model)", pts: q.map((r, i) => [i, +r[sc]]) }, { name: "Old rule", color: "var(--ink3)", dash: true, pts: q.map((r, i) => [i, +r[sn]]) }],
        xf: (i) => (q[Math.round(i)] ? q[Math.round(i)][wk].slice(5) : ""), txf: (i) => "Week of " + (q[Math.round(i)] || [""])[wk], yf: (v) => fmt.int(v), tf: (v) => fmt.int(v) });
      $("#t-tb", el).innerHTML = table(["Week", "Gated", "Lines/week", "Demand", "Stock: new", "Stock: old"], q.map((r) => [r[wk], r[ix("gated")] === "1" ? "yes" : "no", fmt.n(+r[ix("lam")], 1), fmt.int(+r[dm]), fmt.int(+r[sc]), fmt.int(+r[sn])]), { align: ["", "", "r", "r", "r", "r"] });
    };
    $("#t-t", el).onchange = show; let tm; $("#t-p", el).oninput = () => { clearTimeout(tm); tm = setTimeout(show, 300); };
    show();
  }

  function draw(el) {
    const M = J.manifest, A = J.audit, N1 = A.N1_stockcode_case;
    const months = Object.keys(J.months);
    el.innerHTML = `<style>#is3-body code{overflow-wrap:anywhere}</style><div class="grid g4">
        <div class="card stat"><span class="v">${fmt.int(M.total_rows)}</span><span class="l">rows in the original file (two years)</span></div>
        <div class="card stat"><span class="v">${fmt.int(M.year1_rows)}</span><span class="l">year 1, Dec 2009 to Nov 2010: open, on this page</span></div>
        <div class="card stat"><span class="v">${fmt.int(M.sealed_rows)}</span><span class="l">year 2: sealed until the backtest rules are committed</span></div>
        <div class="card stat"><span class="v">${fmt.int(A.kept_sales_lines)}</span><span class="l">year-1 rows kept as sales after cleaning</span></div></div>
      <div class="note"><b>Rules of the room.</b> Raw data is never edited. Every change happens in code and is counted, so any cleaned number can be traced back to the rows behind it. Year 2 is not on this site or in the repository. It stays sealed so the year-1 recommendation can be tested against a year the model never saw.</div>
      <div id="is3-tabs"></div>`;
    tabs($("#is3-tabs", el), ["Raw rows", "Cleaning log", "Year-1 audit", "Model inputs", "Source and checksums"], (i, pane) => [raw, clean, audit, inputs, source][i](pane), "is3");

    function raw(pane) {
      pane.innerHTML = `<p>Every year-1 row exactly as published, one month at a time, plus its <b>fate</b>: kept, or the cleaning rule that removed it. <code>source_row</code> is the row's number in the original Excel file, so any row can be checked by hand.</p>
        <div class="grid g4" style="align-items:end">
          <label>Month<br><select id="r-m">${months.map((m) => `<option>${m}</option>`).join("")}</select></label>
          <label>Fate<br><select id="r-f"><option value="">All rows</option>${Object.entries(FATE_NAME).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select></label>
          <label>StockCode or invoice<br><input type="text" id="r-k" placeholder="e.g. 85123A or 489434"></label>
          <label>Description contains<br><input type="text" id="r-d" placeholder="e.g. heart"></label></div>
        <p id="r-status" class="small muted"></p><div id="r-check"></div><div id="r-stats" class="grid g4"></div><div id="r-table"></div>
        <p><button type="button" id="r-copy">Copy matching rows as CSV</button> <span id="r-copied" class="small muted"></span></p>
        <p class="small muted">StockCode search ignores letter case, so 15056BL also finds 15056bl (see rule N1 on the Cleaning log tab).</p>`;
      const st = (s) => ($("#r-status", pane).textContent = s);
      let cur = [];
      const run = async () => {
        const m = $("#r-m", pane).value; let rows;
        try { rows = await loadMonth(m, st); } catch (e) { st(e.message); return; }
        st(`${m}: ${fmt.int(rows.length)} raw rows loaded`);
        const fc = {}; rows.forEach((r) => (fc[r[8]] = (fc[r[8]] || 0) + 1));
        const exp = J.months[m].fate, ok = Object.keys({ ...fc, ...exp }).every((k) => (fc[k] || 0) === (exp[k] || 0)) && rows.length === J.months[m].rows;
        $("#r-check", pane).innerHTML = `<p class="small">${chip(ok, "Matches audit", "Does not match")} This month's file has ${fmt.int(rows.length)} rows, and its count of each fate ${ok ? "equals" : "differs from"} what the audit recorded for ${m}.</p>`;
        const f = $("#r-f", pane).value, k = $("#r-k", pane).value.trim().toUpperCase(), d = $("#r-d", pane).value.trim().toLowerCase();
        cur = rows.filter((r) => (!f || r[8] === f) && (!k || r[1].toUpperCase() === k || r[0].toUpperCase() === k) && (!d || r[2].toLowerCase().includes(d)));
        const kept = cur.filter((r) => r[8] === "kept"), units = kept.reduce((s, r) => s + (+r[3] || 0), 0), invs = new Set(cur.map((r) => r[0])).size;
        $("#r-stats", pane).innerHTML = [[fmt.int(cur.length), "matching rows"], [fmt.int(kept.length), "of them kept as sales"], [fmt.int(units), "units on kept rows"], [fmt.int(invs), "invoices"]]
          .map(([v, l]) => `<div class="card stat"><span class="v">${v}</span><span class="l">${l}</span></div>`).join("");
        const show = cur.slice(0, 300);
        $("#r-table", pane).innerHTML = table(COLS.map(esc), show.map((r) => r.map((c, i) => (i === 8 ? `<span class="chip ${c === "kept" ? "pass" : "info"}">${esc(c)}</span>` : esc(c)))), { align: ["", "", "", "r", "", "r", "r", "", "", "r"] })
          + `<p class="small muted">Showing ${fmt.int(show.length)} of ${fmt.int(cur.length)} matching rows. Narrow the filters to find a specific row, or copy all matching rows.</p>`;
      };
      ["#r-m", "#r-f"].forEach((s) => ($(s, pane).onchange = run));
      ["#r-k", "#r-d"].forEach((s) => { let t; $(s, pane).oninput = () => { clearTimeout(t); t = setTimeout(run, 250); }; });
      $("#r-copy", pane).onclick = async () => {
        const q = (c) => (/[",\n]/.test(c) ? `"${c.replace(/"/g, '""')}"` : c);
        const txt = [COLS.join(","), ...cur.map((r) => r.map(q).join(","))].join("\n");
        try { await navigator.clipboard.writeText(txt); $("#r-copied", pane).textContent = `Copied ${fmt.int(cur.length)} rows.`; }
        catch (e) { $("#r-copied", pane).textContent = "Copy was blocked by the browser. The full file is in the GitHub repository."; }
      };
      run();
    }

    function clean(pane) {
      const L = A.cleaning_log, removed = L.reduce((s, r) => s + r.removed, 0);
      const mrows = months.map((m) => { const f = J.months[m].fate; return [m, fmt.int(J.months[m].rows), ...["kept", "R1", "R2", "R4", "R6"].map((k) => fmt.int(f[k] || 0))]; });
      const colSum = (k) => months.reduce((s, m) => s + (J.months[m].fate[k] || 0), 0);
      const ok = removed + A.kept_sales_lines === A.raw_rows && colSum("kept") === A.kept_sales_lines;
      pane.innerHTML = `<p>The rules run in this order. A row removed by an earlier rule is not counted again by a later one.</p>
        ${table(["Rule", "Rows removed", "Why"], [["<b>Raw rows, year 1</b>", `<b>${fmt.int(A.raw_rows)}</b>`, "Rows in the original file dated before 1 Dec 2010"], ...L.map((r) => [esc(r.rule), fmt.int(r.removed), esc(r.why)]), ["<b>Kept as sales</b>", `<b>${fmt.int(A.kept_sales_lines)}</b>`, "What the model uses as sales"]], { align: ["", "r", ""] })}
        <p>${chip(ok, "Reconciles", "Does not reconcile")} kept ${fmt.int(A.kept_sales_lines)} + removed ${fmt.int(removed)} = ${fmt.int(A.kept_sales_lines + removed)}; raw = ${fmt.int(A.raw_rows)}.</p>
        <h3>The same count, month by month</h3><p class="small">Each month's file on the Raw rows tab is checked against its row of this table when it loads.</p>
        ${table(["Month", "Raw rows", "Kept", "R1", "R2", "R4", "R6"], [...mrows, ["<b>Total</b>", `<b>${fmt.int(months.reduce((s, m) => s + J.months[m].rows, 0))}</b>`, ...["kept", "R1", "R2", "R4", "R6"].map((k) => `<b>${fmt.int(colSum(k))}</b>`)]], { align: ["", "r", "r", "r", "r", "r", "r"] })}
        <h3>Recoded, not removed: N1, product codes</h3>
        <p>${fmt.int(N1.rows_recoded)} rows had a lowercase product code, such as <code>15056bl</code>, for a product that also appears as <code>15056BL</code> with the same description. Left alone, one product's demand would be split into two histories. Codes are uppercased for product-level analysis: ${fmt.int(N1.codes_before)} codes become ${fmt.int(N1.codes_after)}. The raw rows keep their original values. This was found while testing the portal's product filter, when a search that ignored case returned 32 more rows than an exact search.</p>
        <h3>Flagged, not removed</h3><ul>
        <li>${fmt.pct(A.missing_customer_id_share_sales_lines)} of kept sales lines have no customer ID. They are still real demand, so they stay; they are left out only of customer-level analysis.</li>
        <li>${fmt.int(A.cancel_lines)} cancellation lines cancel ${fmt.int(A.cancel_units)} units (${fmt.pct(A.cancel_share_of_units)} of units sold). Only ${fmt.int(A.cancel_matched_exact)} match an earlier sale line exactly. The rest are partial cancellations or cancel sales from before December 2009. Matching partial quantities is an open Step 2 item.</li></ul>`;
    }

    function audit(pane) {
      const d = A.dispersion_10min_within_hour, ia = A.interarrival_minutes, cz = A.censoring, sbc = A.demand_classes_SBC;
      pane.innerHTML = `<h2 style="margin-top:0">Critical check 1: is the invoice time the moment the order arrived?</h2>
        <p>${chip(true, "Passes, with a caveat")} The queueing side of the model needs to know when work arrives. If invoices had been printed in batches, for example when orders were packed, the timestamps would show the packing schedule and every arrival result would be wrong.</p>
        ${table(["Test", "If invoices were batched", "If orders arrive one by one", "Measured"], [
          ["Spread of order counts in 10-minute windows, within each hour (index of dispersion)", "Far above 1", "About 1", `<b>${fmt.n(d.index_of_dispersion, 2)}</b> over ${fmt.int(d.hours_used)} busy hours`],
          ["Gaps between orders shorter than a minute", "Many: orders land together", `About 11% at one order every ${fmt.n(ia.mean, 1)} minutes`, `<b>${fmt.pct(ia["zero_gap_share(same minute)"])}</b>`],
          ["Invoices stamped exactly on the hour (:00)", "Many: fixed print times", "1.7% (1 in 60)", `<b>${fmt.pct(A.minute_of_hour_uniformity.share_at_00)}</b>`]], { align: ["", "", "", "r"] })}
        <div class="note"><b>Caveat.</b> Phone and email orders may be keyed in by staff, so the time is when the order entered the system. That is still the moment the work reaches the warehouse, which is what the model needs.</div>
        <div class="grid g2x"><div><h4>Orders by hour of day</h4><div id="a-hour"></div></div><div><h4>Orders by weekday</h4><div id="a-wd"></div></div></div>
        <h2>Critical check 2: do stockouts hide demand?</h2>
        <p>${chip(false, "", "Yes: must be handled")} The data records sales, not demand. When a product was out of stock, customers who wanted it never show up, so demand looks lower and smoother than it really was.</p>
        <ul><li><b>${fmt.int(cz["steady_skus_with_2plus_week_zero_run"])}</b> of <b>${fmt.int(cz["steady_skus(>=26w life, sold >=80% of weeks)"])}</b> steady products (sold in at least 80% of the weeks they were on sale) have a gap of 2 or more weeks with no sales, <b>${fmt.int(cz.zero_runs_found)}</b> gaps in total. Steady sellers going silent for weeks look like stockouts.</li>
        <li><b>${fmt.int(cz["stock_writeoff_lines(price0,neg qty)"])}</b> stock write-off lines (zero price, negative quantity) are the warehouse's own corrections, with notes like "damages", "missing" and "smashed".</li></ul>
        <p><b>What this means for the model:</b> the inventory backtest has to use a censored-demand method, or exclude stockout weeks by a rule written before year 2 is opened. This is Step 2 work.</p>
        <details><summary>See the stock write-offs (first 300)</summary>${table(J.writeoff_cols.map(esc), J.writeoffs.map((r) => r.map(esc)), { align: ["", "", "", "r", ""] })}</details>
        <h2>Other patterns that would break a simple model</h2>
        <div class="grid g2x"><div><h4>Orders per month</h4><div id="a-mon"></div></div><div><h4>Orders per week</h4><div id="a-wk"></div></div></div>
        ${table(["Pattern", "Measured in year 1", "What the model has to do"], [
          ["Seasonality", `${fmt.n(A.peak_to_trough_month_orders, 2)}x from the slowest month (January) to the busiest (November)`, "Use arrival rates that change through the year, not one average"],
          ["Order sizes", `Median ${A.line_qty.median} units per line, 99th percentile ${A.line_qty.p99}, largest ${fmt.int(A.line_qty.max)}. The top 1% of lines carry ${fmt.pct(A.share_units_from_top1pct_lines, 0)} of all units`, "Model demand as orders that arrive randomly times an order size with a long tail (a compound process)"],
          ["Product mix", `The top 20% of products are ${fmt.pct(A.pareto.top20pct_skus_share_units, 0)} of units`, "Slotting fast movers is a realistic candidate change"],
          ["Demand shape", `Smooth ${sbc.smooth}, erratic ${sbc.erratic}, intermittent ${sbc.intermittent}, lumpy ${sbc.lumpy} (Syntetos-Boylan classes)`, "A bell-curve stock rule fails for most products; needs a skewed distribution and Croston-type forecasts"],
          ["Product turnover", `${fmt.int(A.skus_life_lt_26w)} of ${fmt.int(A.skus_total)} products have under 26 weeks of history`, "A separate rule for products with short histories"],
          ["Open days", `Saturday: ${A.invoices_by_weekday.Sat} invoices all year`, "Model the hours the business is open, not a 24/7 operation"]])}
        <h3>Largest single order lines</h3>${table(["Invoice", "StockCode", "Description", "Quantity", "Date"], A.largest_lines.map((r) => [esc(r.Invoice), esc(r.StockCode), esc(r.Description), fmt.int(+r.Quantity), esc(r.InvoiceDate)]), { align: ["", "", "", "r", ""] })}`;
      const H = J.hours, hk = Object.keys(H);
      bars($("#a-hour", pane), { cats: hk.map((h) => h + ":00"), series: [{ name: "Orders", color: "var(--real)", values: hk.map((h) => H[h]) }], height: 240, yf: (v) => fmt.int(v), tf: (v) => fmt.int(v) });
      const W = J.weekday, wk = Object.keys(W);
      bars($("#a-wd", pane), { cats: wk.map((w) => w.slice(0, 3)), series: [{ name: "Orders", color: "var(--real)", values: wk.map((w) => W[w]) }], height: 240, yf: (v) => fmt.int(v), tf: (v) => fmt.int(v) });
      const MO = A.orders_by_month, mk = Object.keys(MO);
      bars($("#a-mon", pane), { cats: mk.map((m) => m.slice(2)), series: [{ name: "Orders", color: "var(--real)", values: mk.map((m) => MO[m]) }], height: 240, yf: (v) => fmt.int(v), tf: (v) => fmt.int(v) });
      const WO = Object.entries(J.weekly_orders);
      line($("#a-wk", pane), { series: [{ name: "Orders", color: "var(--real)", pts: WO.map(([, v], i) => [i, v]) }], height: 240, xf: (i) => (WO[Math.round(i)] ? WO[Math.round(i)][0].slice(2, 7) : ""), txf: (i) => "Week of " + (WO[Math.round(i)] || [""])[0], yf: (v) => fmt.int(v), tf: (v) => fmt.int(v) });
    }

    function inputs(pane) {
      const R = [["Order arrival rate by month and hour", "E1, E2", "M", "Invoice timestamps (passed critical check 1)"],
        ["Arrival variability Ca²", "E2", "E", "Within-hour dispersion, with arrival rates that change by month"],
        ["Service time per order (pick and pack)", "E2", "A", "Not recorded. Swept between measured Olist handling times and the IS2 footwear-warehouse times"],
        ["Effective capacity (workers actually picking)", "E2", "A", "About 80 staff in total; warehouse share unknown. Swept"],
        ["Weekly demand per product: mean, spread, skew", "E3", "E", "Sales, with stockout weeks handled (critical check 2), and a compound order-size model"],
        ["Replenishment lead time", "E3", "A", "Not recorded. Published ranges for UK giftware importers. Swept"],
        ["Price", "E5, E6", "M", "Price column, in GBP"], ["Margin", "E5, E6", "A", "Published wholesale giftware margin ranges. Swept"],
        ["Holding cost and stockout cost", "E3, E6", "A", "Published ranges. Flip points reported"], ["Labor cost per worker", "E6, E7", "A", "UK warehouse wage data for 2010 (ONS). Swept"],
        ["Pick-to-light cost", "E6, E7", "A", "Vendor and published ranges. Swept"]];
      const tag = (t) => `<span class="chip ${t === "M" ? "pass" : t === "E" ? "info" : "warn"}">${t}</span>`;
      pane.innerHTML = `<p>Every input the model needs for this company, and where it comes from. <b>M</b> means measured from the data. <b>E</b> means estimated from the data by a method that has to be defended. <b>A</b> means assumed: the result is run across a range and the point where the decision flips is reported.</p>
        ${table(["Input", "Used in", "Type", "Source or plan"], R.map((r) => [esc(r[0]), r[1], tag(r[2]), esc(r[3])]))}
        <p class="small">2 measured, 2 estimated, 7 assumed. Part of the case study's job is to show which of the 7 assumptions actually change the decision. Companies don't publish costs or labor times, so every published operations study handles this the same way.</p>`;
    }

    function source(pane) {
      const S = M.sheets;
      pane.innerHTML = `${table(["", ""], [["Dataset", `Online Retail II, UCI Machine Learning Repository, dataset 502 (<a href="https://archive.ics.uci.edu/dataset/502/online+retail+ii" target="_blank" rel="noopener">page</a>)`],
          ["Paper", `Chen, D., Sain, S. L., & Guo, K. (2012). Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining. <i>Journal of Database Marketing & Customer Strategy Management, 19</i>(3), 197–208. <a href="https://doi.org/10.1057/dbm.2012.17" target="_blank" rel="noopener">https://doi.org/10.1057/dbm.2012.17</a>`],
          ["License", "CC BY 4.0, as listed by UCI"], ["Downloaded", "3 December 2026, 01:51 UTC"],
          ["SHA-256 of the original file", `<code style="overflow-wrap:anywhere">${esc(M.source_sha256)}</code>`], ["SHA-256 of the year-1 file", `<code style="overflow-wrap:anywhere">${esc(M.year1_sha256)}</code>`], ["Seal", `Rows dated on or after ${esc(M.seal)} are year 2`]])}
        <p class="small">A SHA-256 hash is a fingerprint of a file: change one character and the hash changes completely. The adapter refuses to run on a file whose hash differs from the one recorded on download, so nobody can swap or edit the data without it showing.</p>
        <h3>The original file's two sheets</h3>${table(["Sheet", "Rows", "First", "Last", "Rows on or after the seal"], Object.entries(S).map(([k, v]) => [esc(k), fmt.int(v.rows), esc(v.first), esc(v.last), fmt.int(v.rows_on_or_after_seal)]), { align: ["", "r", "", "", "r"] })}
        <div class="note"><b>A problem in the original file.</b> The sheet labelled 2009-2010 actually runs to 9 December 2010. Its ${fmt.int(S["Year 2009-2010"].rows_on_or_after_seal)} rows from 1 to 9 December 2010 also appear in the 2010-2011 sheet. They belong to sealed year 2 and will be removed as duplicates when year 2 is opened.</div>
        <h3>Where the same data lives</h3><ol>
        <li><b>GitHub</b>, the record of truth: <code>data/case/online_retail_ii/year1_raw.csv.gz</code>, its hash in <code>manifest.json</code>, and the scripts that made everything else (<code>adapters/online_retail_ii.py</code>, <code>analysis/is3_year1_audit.py</code>, <code>analysis/is3_build_workbook.py</code>), with standing checks in <code>tests/test_is3_data.py</code>.</li>
        <li><b>Excel</b>, the readable copy: <code>OnlineRetailII_DataRoom_Year1.xlsx</code>, with every raw row and its fate, a data dictionary, and a cleaning log that Excel recounts itself with COUNTIF.</li>
        <li><b>This page</b>, the interactive copy, built from the same files.</li></ol>`;
    }
  }
})();
