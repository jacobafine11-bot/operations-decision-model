/* views_guide.js: the reading guide, and the "On this page" box shown at the top of every section. */
(function () {
  "use strict";
  const { esc, fmt, table, register } = UI;

  // For every page: what it is for, which equations it uses, what it outputs, and the one sentence to say about it.
  const PAGEMAP = {
    math: { job: "Lists every equation in the model.", math: "All of them: E1 to E7, plus the corrections C-001/C-004 (uneven work), C-009 (lines), C-006 (give-ups), C-011/C-012 (ranges).", out: "No results. This is the reference sheet the other pages point back to.", say: "This is the math. Every other page either runs it or tests it." },
    is1: { job: "Shows where the math came from.", math: "D1 to D10, the hand derivations that became E1 to E7.", out: "No results. The derivations and what each one contributes.", say: "Independent Study 1 built and derived the pieces." },
    stress: { job: "Tests the model on companies built to break its assumptions (waves, rush hours, long-tailed work, absences), and shows the wave formula, the failure the test exposed, and its fix.", math: "C-017: wave size I = E[X\u00b2]/E[X], exact one-worker wait, crew bounds; C-019: blend by the wave station's load; McNemar exact test; TOST in the live lab.", out: "Scorecards for the first sealed run (3/4), the C-019 held-out grid (4/5) and a 40-company replication (4/4), plus a live simulation.", say: "I broke my own model on purpose, found where it failed, fixed it, and tested the fix on companies it had never seen." },
    is3tests: { job: "Shows each fix from the year-1 audit going through derive, verify, pre-register, test once.", math: "D11: compound Poisson demand and the Panjer recursion; coverage with a cluster bootstrap.", out: "A pass/fail scorecard and every scored product-week, against the old rule.", say: "I fixed the stock rule that failed in IS2, wrote the test first, and it passed on a different company." },
    is3: { job: "Shows what Independent Study 3 promised and what was delivered, and what changed from Independent Study 2.", math: "None directly. It links to the pages that test each piece.", out: "A checklist of the 7 plan steps, the case-company answer, and the later changes C-021 to C-026.", say: "Independent Study 3 took the tested model to a real company and made a real decision." },
    is3data: { job: "Holds the IS3 case company's raw data and shows what happened to every row before the model touches it.", math: "None yet. Counting and the year-1 audit statistics (index of dispersion, Syntetos-Boylan demand classes).", out: "Every year-1 row with its fate, a cleaning log that reconciles to the row, and the audit findings that set Step 2.", say: "Before running the model on a real company, I checked the data for the problems that broke it in IS2." },
    is2: { job: "Shows what Independent Study 2 promised and what was delivered.", math: "None directly. It links to the pages that test each equation.", out: "A checklist of the 7 proposal steps and a timeline.", say: "Independent Study 2 tested the pieces until they held up." },
    workbench: { job: "Lets you run the model on any operation.", math: "E1 (load), E2 with the variability factor and C-009 (waits), E5 (profit per hour), E6 (value per year), E7 (best plan, interactions, flip point), C-011/C-012 (90% ranges).", out: "Each station's busyness and wait, the profit per hour, and a ranked list of plans in $ per year.", say: "Give it a line of stations and some changes, and it tells you which changes to make." },
    mock: { job: "Walks through one full engagement on a made-up company whose true answer is known.", math: "Estimates from data, then E1, E2, C-009, C-011 to predict; E5 to E7 to rank; a simulation to check.", out: "Estimates vs. truth, predicted vs. recorded waits, a ranked plan list, and promised vs. delivered savings.", say: "It found the hidden truth from order data alone, and its chosen plan delivered close to what it promised." },
    sim: { job: "Checks single formulas against simulations you run live.", math: "E2 (one station or crew), C-009 (a line), E3 (stock level).", out: "Formula answer vs. simulated answer, and a TOST verdict.", say: "When you build the warehouse one order at a time, the average lands where the formula says." },
    stats: { job: "Explains and lists every statistical test.", math: "No model equations. TOST, t-test, chi-square, KS.", out: "Every simulation test with its size, % difference and p-value; why TOST; tests on real arrival data.", say: "Every exact formula was proven within 5% of the simulation, with p below 0.05." },
    benchmark: { job: "Tests the whole model, from data to decision, on 80 sealed made-up companies.", math: "Everything: estimates, E1, E2, C-009 to predict; E5 to E7 to decide.", out: "Prediction errors, how often it picked the best plan, how it compares with a rule of thumb, small vs. large companies.", say: "It picked the exact best plan in 78 of 80 companies it had never seen, and a near-best plan in all 80." },
    ranges: { job: "Tests whether the model's 90% ranges are honest.", math: "C-011 and C-012 (the uncertainty ranges) on top of E1, E2, C-009.", out: "The share of ranges that contained the true answer.", say: "When the model says it is 90% sure, it is right about 89% of the time." },
    realdata: { job: "Tests individual pieces of the model on real company records.", math: "Warehouse: E3 (stock level). Factory: E1 (load) and the bottleneck. Call center: E2 with Erlang A and effective capacity.", out: "Whether each piece kept its promise on data it had not seen.", say: "The stock rule and bottleneck call worked on real data; the call center failed and taught us headcount is not capacity." },
    verify: { job: "Lists all 186 checks from the last full run.", math: "Every equation, checked three ways.", out: "195 of 195 passed, grouped by type of check.", say: "Every formula was checked against textbook values, a second method, and a simulation." },
    journal: { job: "Records every change to the model and why.", math: "Whichever equation each change touched.", out: "13 entries: what changed, why, and the test it had to pass.", say: "Nothing was tuned to fit; every change has a reason and a test." },
    sources: { job: "References, datasets and glossary.", math: "None.", out: "APA 7 references and dataset sources.", say: "" },
  };
  window.PAGEMAP = PAGEMAP;

  register({ id: "guide", key: "00", title: "How to read this site", group: "Start", render(el, D) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">Start here</span><h1>How to read this site</h1>
      <p class="lede">The site has three kinds of pages. Some show the math. Some run the math. Some test the math. This page explains which is which, what every number means, and what to say about each page.</p></section>

      <h2 style="margin-top:0">The model in one chain</h2>
      <p>Everything on the site is one chain of equations. Data goes in at the top, a decision comes out at the bottom. Each step uses the output of the step before.</p>
      <div class="tablewrap"><table><thead><tr><th>Step</th><th>Equation</th><th>Question it answers</th><th>Output</th><th>Example (Harbor Supply)</th></tr></thead><tbody>
        <tr><td>0</td><td>Estimates from data</td><td>How fast do orders arrive, how fast does each worker work, how uneven is the work?</td><td>λ, μ, cv for each station</td><td>21.8 orders/hr arrive; a picker does 8.0/hr</td></tr>
        <tr><td>1</td><td>E1 Traffic</td><td>How much work reaches each station?</td><td>Load λ<sub>j</sub></td><td>All 21.8 orders/hr pass through all three stations</td></tr>
        <tr><td>2</td><td>E2 Utilization</td><td>How busy is each station?</td><td>ρ</td><td>Picking is busy 91% of the time</td></tr>
        <tr><td>3</td><td>E2 Erlang C + variability factor + C-009</td><td>How long does an order wait at each station?</td><td>W<sub>q</sub>, W, L</td><td>18.8 min wait at picking</td></tr>
        <tr><td>4</td><td>E5 Profit rate</td><td>What is the whole operation earning per hour, after the cost of orders sitting around?</td><td>Π in $/hr</td><td>Waiting costs $63/hr</td></tr>
        <tr><td>5</td><td>E6 Value</td><td>What is a change worth per year after its own cost?</td><td>V in $/yr</td><td>Re-slotting alone: $60,040/yr</td></tr>
        <tr><td>6</td><td>E7 Best plan</td><td>Which combination of changes is worth the most?</td><td>Ranked plans, interactions, flip point</td><td>Best: three changes together, $78,224/yr</td></tr>
        <tr><td>7</td><td>C-011/C-012 Ranges</td><td>How sure is each number?</td><td>90% range</td><td>Picking wait 15.7 to 23.9 min</td></tr>
      </tbody></table></div>

      <h2>What each page is for</h2>
      ${table(["Page", "What it is for", "Math it uses", "What to say about it"], Object.entries(PAGEMAP).filter(([k]) => k !== "sources").map(([k, v]) => [`<a href="#${k}">${esc(document.querySelector(`a.nav[data-id="${k}"]`)?.textContent.replace(/^\d+/, "") || k)}</a>`, esc(v.job), esc(v.math), esc(v.say)]))}

      <h2>The made-up company: Harbor Supply Co.</h2>
      <p>The model describes a warehouse as a line of <b>stations</b>. An order goes through every station in order. For a small janitorial-supply distributor, the three stations are:</p>
      ${table(["Station", "What happens there", "Crew"], [["Picking", "A worker walks the shelves and pulls the items on the order.", "3 pickers"], ["Packing", "A worker boxes the items, tapes the box and prints the label.", "2 packers"], ["Loading", "A worker moves packed boxes onto the truck or the shipping area.", "1 loader"]])}
      <p>The model needs three numbers per station: how many orders arrive per hour, how many orders one worker finishes per hour (their <b>speed</b>), and how uneven the work times are (<b>cv</b>). It estimates all three from the order history.</p>
      <h3>The changes the owner is considering</h3>
      <p>Every change does one of two things to a station: makes each worker faster (written "speed × 1.25", meaning 25% more orders per hour), or adds workers.</p>
      ${table(["Change", "What it is in real life", "Effect in the model", "Cost"], [
        ["Re-slot fast movers near packing", "Move the best-selling products to the shelves closest to packing, so pickers walk less (derivation D7).", "Picking speed × 1.25 (+25%)", "$4,000 once"],
        ["Pick-to-light system", "Lights on each shelf turn on to show the picker what to grab and how many. Fewer searches and mistakes.", "Picking speed × 1.6 (+60%)", "$65,000 once + $3,500/yr"],
        ["Hire a fourth picker", "One more person at picking.", "Picking crew 3 → 4", "$41,000/yr"],
        ["Hire a third packer", "One more person at packing.", "Packing crew 2 → 3", "$41,000/yr"],
        ["Faster tape and label station", "A tape dispenser and label printer at each packing table.", "Packing speed × 1.2 (+20%)", "$6,000 once + $500/yr"]])}
      <p>One-time costs are spread over 5 years in the value equation, so pick-to-light costs $65,000 ÷ 5 + $3,500 = $16,500 per year. The model compares that with how much waiting it removes.</p>

      <h2>Every percentage on the site, and what it means</h2>
      <p>Many different percentages appear. They are not the same kind of number. This table is the key.</p>
      ${table(["Number", "Where you see it", "What it is", "In one sentence"], [
        ["<b>±5%</b>", "Simulation lab, Statistics lab, Verification", "Equivalence margin for exact formulas", "To call a formula proven, the test must show it is within 5% of the simulated truth. Set before testing."],
        ["<b>p &lt; 0.05</b>", "Every statistical test", "Significance level (α)", "We accept a result only if there is less than a 5% chance it happened by luck."],
        ["<b>95% CI</b>", "Simulation results, e.g. 0.351 ± 0.017", "Confidence interval of a simulation average", "The range the simulation's true average almost certainly falls in, given its random noise."],
        ["<b>12% and 20%</b>", "Approximation checks", "Tolerance for approximate formulas", "Crews with uneven work (12%) and lines of stations (20%) use approximations, so they get a stated tolerance, never an equivalence claim."],
        ["<b>10%, 20%, 15%, 80%, 95%, 5%</b>", "Benchmark scorecard", "Pass rules for the benchmark", "Each criterion has its own rule, written before the test (see the Benchmark page)."],
        ["<b>15%</b> (in the stats study)", "Why ±5%?", "How uncertain the cost inputs are", "Owners' cost numbers are uncertain by up to 15%, so demanding formulas better than 5% would be false precision."],
        ["<b>90% range</b>", "Workbench, Mock company, Ranges page", "Uncertainty range on a prediction", "The model is 90% sure the true value is inside it."],
        ["<b>82% to 97%</b>", "Ranges page", "Pass rule for the 90% ranges", "If the ranges are honest, about 90% of them should contain the truth; anywhere from 82% to 97% passes."],
        ["<b>90%, 95%, 80% targets</b>", "Real-data warehouse test", "Service level (stock availability)", "The owner's goal: have enough stock in 90% of weeks, for example."],
        ["<b>Utilization %</b>", "Workbench, Mock company", "How busy a station is", "91% means the pickers are working 91% of the time and idle 9%."]])}

      <h2>Benchmark vs. real data: are they the same model?</h2>
      <p>Yes. Both use the same model code. They test different things.</p>
      <div class="grid g2x"><div class="card"><h4>Benchmark (made-up companies)</h4><p class="small">Tests the <b>whole chain</b> from order data to decision. Because the companies are made up, the true best plan is known, so the decision can be graded. Its limit: the made-up companies follow the model's own assumptions (random arrivals, bell-shaped demand).</p></div>
      <div class="card"><h4>Real-data tests (real companies)</h4><p class="small">Test <b>whether the assumptions hold in real life</b>. No public dataset has order times, costs and decisions all together, so each dataset tests the piece it can: the warehouse tests the stock rule (E3), the factory tests the load equation (E1) and the bottleneck, the call center tests the waiting formulas (E2, Erlang A).</p></div></div>`;
  } });
})();
