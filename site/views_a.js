/* views_a.js: Overview, Original math, Independent Study 1, Independent Study 2. */
(function () {
  "use strict";
  const { $, $$, esc, fmt, chip, table, explain, register, md, tabs, line, bars, legend } = UI;
  const M = window.ODM;

  // ================================================================= OVERVIEW
  register({ id: "home", key: "00", title: "Overview", group: "Start", render(el, D) {
    const hs = D.bench.hard_sealed, ss = D.bench.sealed;
    const sealedRows = [...hs.rows, ...ss.rows];
    const exact = sealedRows.filter((r) => r.pick === r.best).length;
    const crit = [ss, hs].flatMap((s) => Object.values(s.scores).flatMap((b) => b.card)).filter((c) => c.value != null);
    const passC = crit.filter((c) => c.pass).length;
    const rule = Object.values(ss.scores).concat(Object.values(hs.scores)).reduce((a, b) => a + (b.diag.heuristic_near_best || 0), 0);
    const c2 = D.coverage.r2.pooled;
    el.innerHTML = `
    <section class="hero">
      <span class="eyebrow">Mathematics Research · Independent Studies 1 and 2</span>
      <h1>Which changes to a small warehouse or factory are worth the money?</h1>
      <p class="lede">This is a mathematical model that takes the order history of a small distribution or production operation, works out where orders wait and why, and prices every possible change (a process fix, a hire, automation, or doing nothing) in dollars per year. Then it says which set of changes to make.</p>
      <p class="muted small">Jacob Fine · Mathematics Research with Ms. Badalian · Jericho High School · 2026 to 2027</p>
    </section>
    <div class="note read"><b>New here?</b> Read <a href="#guide">How to read this site</a> first. It shows which math each page uses, what every percentage means, and what the warehouse terms stand for.</div>

    <h2 style="margin-top:0">The research question</h2>
    <p>How can a general mathematical model decide whether a change to a small distribution or production operation is worth making, and when is a change in inventory or logistics strategy a better choice than automation?</p>
    <p><b>The gap it fills.</b> Existing queueing and machine-learning tools are built for large firms such as UPS, FedEx and big call centers, which have data teams to run them. A distributor with six people plans by headcount and gut feel. This model is built for that scale: it needs only an order history and a few cost numbers, and it reports how sure it is.</p>

    <h2>How the model turns data into a decision</h2>
    <div class="flow">
      ${[["01", "Order history", "Timestamps for when each order reached and left each station."],
        ["02", "Validation gate", "Checks the data before anything is estimated. Reports problems instead of quietly fixing them."],
        ["03", "Estimates", "Arrival rate, work speed and work variability at each station, with how much data stands behind each."],
        ["04", "Queueing model", "Utilization, line length and wait at every station, with 90% ranges."],
        ["05", "Value in $/yr", "Every change and every combination of changes priced against doing nothing."],
        ["06", "Decision and check", "The best affordable plan, the point where the answer would flip, and a re-simulation to confirm it delivered."]]
        .map(([k, t, p]) => `<div class="stn"><span class="eyebrow">Step ${k}</span><b>${t}</b><p>${p}</p></div>`).join("")}
    </div>

    <h2>Where the project stands</h2>
    <p class="muted">Every test below had its pass rule written down and committed before the test ran. Failures are kept and shown.</p>
    <div class="tablewrap"><table><thead><tr><th>Test</th><th>What it checked</th><th>Result</th><th>Verdict</th></tr></thead><tbody>
      <tr><td><a href="#verify">Equations vs simulation</a></td><td>Every formula against a separate simulator that shares no code with it</td><td class="num">186 of 186 checks; 19 exact formulas proven within ±5%</td><td>${chip(true)}</td></tr>
      <tr><td><a href="#benchmark">Benchmark</a></td><td>The full pipeline on 80 sealed made-up companies with a known answer key, 2 to 250 workers</td><td class="num">${passC} of ${crit.length} sealed criteria; exact best plan in ${exact} of 80</td><td>${chip(true, "Pass, 1 miss")}</td></tr>
      <tr><td><a href="#ranges">Uncertainty ranges</a></td><td>Do the 90% ranges contain the truth about 90% of the time?</td><td class="num">Round 1 failed (73.4%); round 2 ${fmt.pct(c2.c1)}, ${fmt.pct(c2.c2)}, ${fmt.pct(c2.c3)}</td><td>${chip(true)}</td></tr>
      <tr><td><a href="#realdata">Real data, round 1</a></td><td>417,149 real calls at a bank call center, predicted blind</td><td class="num">1 of 6 criteria</td><td>${chip(false)}</td></tr>
      <tr><td><a href="#realdata">Real data, round 2</a></td><td>A real footwear warehouse and a real machining job shop</td><td class="num">3 of 5 criteria</td><td><span class="chip warn">Mixed</span></td></tr>
      <tr><td><a href="#journal">Held-out line check</a></td><td>A fix for downstream stations, proven on four new lines</td><td class="num">Error ${fmt.pct(D.qna.mae_without)} to ${fmt.pct(D.qna.mae_with)}</td><td>${chip(true)}</td></tr>
    </tbody></table></div>

    <div class="grid g4" style="margin-top:1.2rem">
      <div class="card stat"><span class="v">${exact}/80</span><span class="l">sealed companies where the model chose the exact best plan</span></div>
      <div class="card stat"><span class="v">${rule}/80</span><span class="l">where a rule of thumb ("fix the bottleneck cheaply") was close to best</span></div>
      <div class="card stat"><span class="v">${fmt.pct(D.real2["R-A"].card[1].realized)}</span><span class="l">stock availability delivered on a real warehouse, against a 90% target</span></div>
      <div class="card stat"><span class="v">13</span><span class="l">recorded changes to the model, each with a cause and a test</span></div>
    </div>

    <h2>How to use this site</h2>
    <div class="grid g3">
      <a class="card" href="#math" style="text-decoration:none;color:inherit"><h4>Read the math</h4><p class="small muted">Every equation, what it means, where it came from, and a calculator for each.</p></a>
      <a class="card" href="#workbench" style="text-decoration:none;color:inherit"><h4>Run the model</h4><p class="small muted">Build an operation, see where orders wait, rank changes, and check the answer with a simulation.</p></a>
      <a class="card" href="#sim" style="text-decoration:none;color:inherit"><h4>Run simulations</h4><p class="small muted">Watch a simulated warehouse settle onto the formula's answer, then test it statistically.</p></a>
      <a class="card" href="#stats" style="text-decoration:none;color:inherit"><h4>See the statistics</h4><p class="small muted">Why the project uses an equivalence test, with live experiments and real data.</p></a>
      <a class="card" href="#benchmark" style="text-decoration:none;color:inherit"><h4>See the proof</h4><p class="small muted">80 sealed companies, real warehouse and factory data, and every result including failures.</p></a>
      <a class="card" href="#journal" style="text-decoration:none;color:inherit"><h4>See what changed</h4><p class="small muted">The fine-tuning journal: each change, why it was made, and the test it had to pass.</p></a>
    </div>
    <div class="note read"><b>Colors are consistent everywhere.</b> ${legend([["Model (equations)", "var(--model)"], ["Simulation", "var(--sim)"], ["Real data", "var(--real)"]])} Pass and fail labels use a square and a triangle as well as color.</div>`;
  } });

  // ================================================================= ORIGINAL MATH
  const EQ = [
    { tag: "E1", title: "Traffic: how much work reaches each station", tex: "\\lambda = (I - P^{\\top})^{-1}\\,\\gamma",
      plain: "Orders enter from outside at rates \\(\\gamma\\) and move between stations with probabilities \\(P\\). Solving this linear system gives the total load \\(\\lambda_j\\) at every station, including re-work loops where orders come back.",
      prov: "Derived in D3 (Jackson networks). Tested: matrix solve vs. iteration agree to 4.6×10⁻¹³; flow in equals flow out.",
      steps: ["Load into station j = outside arrivals to j + everything sent to j from other stations: \\(\\lambda_j = \\gamma_j + \\sum_k \\lambda_k P_{kj}\\).", "Write it for all stations at once: \\(\\lambda = \\gamma + P^{\\top}\\lambda\\).", "Collect terms: \\((I-P^{\\top})\\lambda = \\gamma\\), so \\(\\lambda = (I-P^{\\top})^{-1}\\gamma\\). The inverse exists when every order eventually leaves (the model refuses routing that traps work)."] },
    { tag: "E2", title: "One station: utilization, line and wait", tex: "\\rho = \\frac{\\lambda}{c\\,\\mu},\\qquad L = \\frac{\\rho}{1-\\rho}\\ \\ (c=1),\\qquad W = \\frac{L}{\\lambda}",
      plain: "A station with \\(c\\) workers, each finishing \\(\\mu\\) orders an hour, is busy a fraction \\(\\rho\\) of the time. With one worker it holds \\(\\rho/(1-\\rho)\\) orders on average, and Little's Law turns that count into a time.",
      prov: "Derived in D2 by balancing up-moves and down-moves of the order count; Little (1961, 2011). Tested: M/M/1 values exact.",
      steps: ["In steady state, the rate of going from n to n+1 orders equals the rate of coming back: \\(\\lambda\\pi_n = \\mu\\pi_{n+1}\\).", "So \\(\\pi_{n+1} = \\rho\\,\\pi_n\\) and \\(\\pi_n = \\rho^n(1-\\rho)\\) (the probabilities must sum to 1).", "Average count: \\(L = \\sum_n n\\,\\rho^n(1-\\rho) = \\rho/(1-\\rho)\\).", "Little's Law \\(L = \\lambda W\\) holds for any system that starts and ends empty, so \\(W = 1/(\\mu-\\lambda)\\).", "Near capacity, \\(1/(1-\\rho)\\) explodes: at 90% busy each extra 1% of load adds about one more order to the line."],
      calc: "mm1" },
    { tag: "E2", title: "A crew sharing one line: Erlang C", tex: "C(c,a) = \\frac{\\dfrac{a^c}{c!\\,(1-\\rho)}}{\\displaystyle\\sum_{k=0}^{c-1}\\frac{a^k}{k!} + \\frac{a^c}{c!\\,(1-\\rho)}},\\qquad a=\\frac{\\lambda}{\\mu}",
      plain: "The probability that an arriving order has to wait because all \\(c\\) workers are busy. The wait in line follows from it.",
      prov: "Derived in D4 Part A; reproduces every value in Chromy et al. (2011), Table 1. Tested: recursion vs. direct sum agree to 3×10⁻¹⁶ over 40 cases.",
      steps: ["Worked example: 3 workers, load \\(a = 2\\), so \\(\\rho = 2/3\\).", "Numerator: \\(a^3/(3!\\,(1-\\rho)) = (8/6)/(1/3) = 4\\).", "Sum: \\(1 + 2 + 2^2/2 = 5\\), so the denominator is \\(5 + 4 = 9\\).", "\\(C = 4/9 \\approx 0.444\\): 44% of orders wait. The verification suite checks this exact value."],
      calc: "erlang" },
    { tag: "E2", title: "Uneven work and uneven arrivals: the variability factor", tex: "W_q = \\frac{C(c,a)}{c\\mu - \\lambda}\\cdot\\frac{C_a^2 + C_s^2}{2},\\qquad W = W_q + \\frac{1}{\\mu},\\qquad L = \\lambda W",
      plain: "\\(C_s\\) measures how uneven the work times are and \\(C_a\\) how bunched the arrivals are (both equal 1 for fully random). Steady work shortens lines; erratic work lengthens them. A random arrival is more likely to land during a long task than a short one.",
      prov: "Pollaczek-Khinchine (exact for one worker), Kingman (1961) and Allen-Cunneen (approximation for crews). Added after a test found plain M/M/c 35% too high when work was steady (journal C-001, C-004).",
      steps: ["For one worker, Pollaczek-Khinchine gives \\(W_q = \\lambda E[S^2] / (2(1-\\rho))\\).", "Write \\(E[S^2] = (1 + C_s^2)/\\mu^2\\), so \\(W_q = W_q^{M/M/1}\\cdot(1 + C_s^2)/2\\). Exact.", "Kingman extends the factor to uneven arrivals: \\((C_a^2 + C_s^2)/2\\).", "For a crew it is an approximation, labeled that way everywhere and held to a stated tolerance (within 12% in the suite)."] },
    { tag: "C-009", title: "Variability passed down a line", tex: "C_d^2 = 1 + (1-\\rho^2)(C_a^2 - 1) + \\rho^2\\,\\frac{C_s^2 - 1}{\\sqrt{c}}",
      plain: "In a line of stations, one station's departures are the next station's arrivals. A busy crew releases work at the pace of its own steady work, so the next station sees smoother arrivals and shorter lines.",
      prov: "Whitt's QNA linking equation (Whitt, 1983). Added when the mock company showed downstream waits 24% and 43% too high. Held-out check on four new lines: error fell from 24.3% to 5.9%.",
      steps: ["Idle station (\\(\\rho \\to 0\\)): \\(C_d^2 = C_a^2\\). Arrivals pass straight through.", "Saturated station (\\(\\rho \\to 1\\), one worker): \\(C_d^2 = C_s^2\\). The station's own work pattern takes over.", "Random in, exponential work: \\(C_d^2 = 1\\). This is Burke's theorem, and the suite checks all three limits."] },
    { tag: "E2b", title: "Customers who give up: Erlang A", tex: "P(\\text{abandon}) = \\frac{\\theta\\,L_q}{\\lambda},\\qquad \\hat\\theta = \\frac{\\text{abandonments}}{\\text{total time spent waiting}}",
      plain: "Some customers leave if the wait is long. Each waiting customer gives up at rate \\(\\theta\\). The model adds that to the birth-death chain and can answer even when the crew is overloaded, which Erlang C cannot.",
      prov: "Palm's model (M/M/c+M), added for the real call-center test (C-006). \\(\\hat\\theta\\) is the maximum-likelihood estimate with censoring. Tested: reduces to Erlang C as \\(\\theta \\to 0\\)." },
    { tag: "E3", title: "Best stock level: the newsvendor rule", tex: "S^{*} = m + \\sigma\\,\\Phi^{-1}\\!\\left(\\frac{p}{p+h}\\right),\\qquad \\text{cost}(S) = h\\,E[(S-D)^{+}] + p\\,E[(D-S)^{+}]",
      plain: "Stock enough of a product to cover demand with probability \\(p/(p+h)\\), where \\(p\\) is the cost of being one unit short and \\(h\\) the cost of one unit left over.",
      prov: "Derived in D5; matches the published Stockpyl example exactly (132.8155, cost 35.0997). Tested: closed form vs. brute force over a million demand draws.",
      steps: ["Raise the stock level by one unit.", "It pays off \\(p\\) if demand was going to exceed \\(S\\): expected gain \\(p\\,P(D > S)\\).", "It costs \\(h\\) if it ends up left over: expected loss \\(h\\,P(D \\le S)\\).", "Keep adding while the gain is bigger. Stop where they balance: \\(P(D \\le S^*) = p/(p+h)\\).", "For normal demand that is \\(S^* = m + \\sigma\\,\\Phi^{-1}(p/(p+h))\\). For slow movers (D6) use whole-number counts instead."],
      calc: "news" },
    { tag: "D2b", title: "How much capacity to buy", tex: "\\mu^{*} = \\lambda + \\sqrt{\\frac{c_w\\,\\lambda}{c_s}}",
      plain: "Minimizing the cost of capacity plus the cost of waiting gives this. Spare capacity grows with the square root of demand, so a small operation should run less busy than a large one: with the same costs, the best utilization is 68% at 9 orders an hour and 95.5% at 900.",
      prov: "Derived in D2b. Puts both sides in dollars, which fixes a units problem found in González-Horta et al. (2011), whose rule gives different answers in hours vs. minutes.",
      steps: ["Cost per hour: \\(c_s\\mu\\) for capacity plus \\(c_w L = c_w\\lambda/(\\mu-\\lambda)\\) for waiting.", "Set the derivative to zero: \\(c_s - c_w\\lambda/(\\mu-\\lambda)^2 = 0\\).", "Solve: \\(\\mu^* - \\lambda = \\sqrt{c_w\\lambda/c_s}\\)."], calc: "cap" },
    { tag: "E5", title: "Profit rate of the whole operation", tex: "\\Pi(\\theta) = m\\,X \\;-\\; c_w\\sum_j L_j \\;-\\; \\sum_i \\text{inventory}_i \\;-\\; K,\\qquad X = \\min\\!\\Big(\\text{demand},\\ \\rho_{\\max}\\min_j c_j\\mu_j\\Big)",
      plain: "Dollars per hour: margin on orders shipped, minus the cost of orders sitting in the building, minus inventory cost, minus wages and equipment. Throughput \\(X\\) is capped by the slowest station (the bottleneck) run at a safe ceiling of 95% busy.",
      prov: "Assembled in D9 from D1 to D8. Tested: unit invariance (dollars per hour equal 60 × dollars per minute), the bottleneck is named correctly, more bottleneck capacity never lowers \\(\\Pi\\)." },
    { tag: "E6", title: "Value of a set of changes", tex: "V(S) = T\\,\\big[\\Pi(\\theta_S) - \\Pi(\\theta)\\big] \\;-\\; \\sum_{s\\in S}\\left(\\frac{\\text{install}_s}{\\text{years}_s} + \\text{annual}_s\\right)",
      plain: "Run the operation with the changes, run it without, multiply the difference in profit rate by operating hours per year, and subtract what the changes cost per year. Doing nothing is worth exactly zero, so a plan that loses money can never be chosen.",
      prov: "Derived in D9. Tested on 80 sealed made-up companies against re-simulation of every plan." },
    { tag: "E7", title: "Best plan, interactions and flip points", tex: "S^{*} = \\arg\\max_{S:\\ \\text{install}(S)\\le B} V(S),\\qquad \\mathcal{I}_{ab} = V(\\{a,b\\}) - V(\\{a\\}) - V(\\{b\\})",
      plain: "Try every affordable combination of changes and keep the best. The interaction term says whether two changes help each other (positive) or overlap (negative). The best set is often not the best single changes added together. A flip point is the cost value at which the ranking of two plans would change.",
      prov: "D9. This is the part most likely to be the project's original contribution: a rule for when improvements to a line reinforce or duplicate each other, priced for a small operation." },
    { tag: "C-011", title: "How sure is each prediction?", tex: "\\frac{\\mathrm{SE}(\\hat\\lambda)}{\\lambda} = \\frac{1}{\\sqrt{n}},\\qquad \\frac{\\mathrm{SE}(\\hat m)}{m} = \\frac{C_s}{\\sqrt{n}},\\qquad W_q^{(d)} \\leftarrow W_q^{(d)}\\,e^{\\,\\varepsilon},\\ \\ \\varepsilon\\sim N(0,\\sigma^2)",
      plain: "Every estimate came from a finite amount of data. The model redraws the estimates 600 times within their sampling error, adds the formula's own measured error (\\(\\sigma = 5.5\\%\\) at the first station, 11.5% downstream), re-runs, and reports the middle 90% as a range. Stations whose range is wider than ±25% are flagged: collect more data there.",
      prov: "C-011 and C-012. The two error sizes were measured only on development companies, then tested on 80 fresh ones: the ranges held 89% of the time against a 90% target." },
  ];
  function calcHTML(kind) {
    if (kind === "mm1") return `<div class="controls"><div class="ctl"><label>Arrivals λ per hour <output id="o1"></output></label><input type="range" id="c1" min="1" max="29" step="0.5" value="20"></div><div class="ctl"><label>Speed μ per hour <output id="o2"></output></label><input type="range" id="c2" min="5" max="40" step="0.5" value="25"></div></div><div id="cout" class="mono small"></div>`;
    if (kind === "erlang") return `<div class="controls"><div class="ctl"><label>Workers c <output id="o1"></output></label><input type="range" id="c1" min="1" max="12" step="1" value="3"></div><div class="ctl"><label>Load a = λ/μ <output id="o2"></output></label><input type="range" id="c2" min="0.2" max="11.8" step="0.1" value="2"></div></div><div id="cout" class="mono small"></div>`;
    if (kind === "news") return `<div class="controls"><div class="ctl"><label>Mean demand m <output id="o1"></output></label><input type="range" id="c1" min="10" max="300" step="5" value="100"></div><div class="ctl"><label>Spread σ <output id="o2"></output></label><input type="range" id="c2" min="2" max="80" step="1" value="20"></div><div class="ctl"><label>Short cost p ($) <output id="o3"></output></label><input type="range" id="c3" min="1" max="40" step="1" value="9"></div><div class="ctl"><label>Leftover cost h ($) <output id="o4"></output></label><input type="range" id="c4" min="1" max="40" step="1" value="3"></div></div><div id="cout" class="mono small"></div>`;
    if (kind === "cap") return `<div class="controls"><div class="ctl"><label>Demand λ per hour <output id="o1"></output></label><input type="range" id="c1" min="1" max="1000" step="1" value="9"></div><div class="ctl"><label>Waiting cost c_w ($/order-hr) <output id="o2"></output></label><input type="range" id="c2" min="1" max="50" step="1" value="10"></div><div class="ctl"><label>Capacity cost c_s ($ per unit of μ per hr) <output id="o3"></output></label><input type="range" id="c3" min="0.5" max="20" step="0.5" value="5"></div></div><div id="cout" class="mono small"></div>`;
    return "";
  }
  function wireCalc(box, kind) {
    const v = (i) => +box.querySelector("#c" + i)?.value;
    const upd = () => {
      box.querySelectorAll("input[type=range]").forEach((r, i) => (box.querySelector("#o" + (i + 1)).textContent = r.value));
      const out = box.querySelector("#cout");
      try {
        if (kind === "mm1") { const r = M.mmc(v(1), v(2), 1); out.innerHTML = `ρ = ${fmt.n(r.rho, 3)} · L = ${fmt.n(r.L, 2)} orders · W = ${fmt.n(r.W * 60, 2)} min · Wq = ${fmt.n(r.Wq * 60, 2)} min`; }
        if (kind === "erlang") { const C = M.erlangC(v(1), v(2)), mu = 1, r = M.mmc(v(2), 1, v(1)); out.innerHTML = `ρ = ${fmt.n(v(2) / v(1), 3)} · P(wait) = C = ${fmt.n(C, 4)} · Wq = ${fmt.n(r.Wq, 3)} × (1/μ)`; }
        if (kind === "news") { const r = M.newsvendor(v(1), v(2), v(3), v(4)); out.innerHTML = `critical ratio p/(p+h) = ${fmt.n(r.cr, 3)} · S* = ${fmt.n(r.S, 1)} units · expected short ${fmt.n(r.short, 2)} · expected leftover ${fmt.n(r.excess, 2)} · cost per cycle ${fmt.money(r.cost)}`; }
        if (kind === "cap") { const mu = v(1) + Math.sqrt(v(2) * v(1) / v(3)); out.innerHTML = `μ* = ${fmt.n(mu, 2)} per hour · best utilization ρ* = λ/μ* = ${fmt.pct(v(1) / mu, 1)}`; }
      } catch (e) { out.innerHTML = `<span style="color:var(--fail)">${esc(e.message)}: the station cannot keep up. Lower the load.</span>`; }
    };
    box.querySelectorAll("input").forEach((i) => (i.oninput = upd)); upd();
  }
  register({ id: "math", key: "01", title: "Original math", group: "The research", render(el, D) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">The equations</span><h1>The math behind every decision</h1>
      <p class="lede">The model is a chain of equations. Each one below shows what it computes, what it means in plain words, where it came from, and how it was tested. Open the derivation to see the steps, and use the calculators to try numbers.</p></section>
      <div class="note"><b>How the pieces connect.</b> E1 sends work to each station. E2 turns load into waiting at each station, corrected for uneven work and arrivals. E3 sets stock levels. E5 adds it all up as dollars per hour. E6 prices a change as dollars per year. E7 picks the best combination. C-011 says how sure each number is.</div>
      <div id="eqs"></div>
      <h2>Notation</h2><div id="notation"></div>
      <h2>Standing assumptions, each one tested</h2>
      <ol class="steps">
        <li><b>Random arrivals within a period.</b> Re-tested on every dataset. It failed on a real warehouse that releases orders in waves (journal C-013).</li>
        <li><b>Work times exponential unless measured otherwise.</b> When the measured variability differs, the variability factor corrects for it (C-001, C-004).</li>
        <li><b>First in, first out; no limit on line length.</b></li>
        <li><b>Every order eventually leaves.</b> The model refuses routing that traps work.</li>
        <li><b>Steady state.</b> Every station must be below 100% busy. If not, the model refuses to give a number instead of returning a wrong one.</li>
        <li><b>Demand per cycle roughly bell-shaped.</b> Slow movers use whole-number counts (D6). Real warehouse demand turned out skewed, which made the rule overstock at an 80% target (C-013).</li>
        <li><b>Cost inputs are the weakest layer.</b> Every assumed cost gets a sensitivity sweep and the report states the flip points.</li>
      </ol>`;
    const box = $("#eqs", el);
    EQ.forEach((e, i) => {
      const d = document.createElement("div"); d.className = "eq";
      d.innerHTML = `<div class="head"><h3 style="margin:0">${e.title}</h3><span class="tag">${e.tag}</span></div>
        <div class="display">\\[${e.tex}\\]</div><p>${e.plain}</p><p class="small muted"><b>Where it came from and how it was tested:</b> ${e.prov}</p>
        ${e.steps ? `<details><summary>Derivation, step by step</summary><ol class="steps">${e.steps.map((s) => `<li>${s}</li>`).join("")}</ol></details>` : ""}
        ${e.calc ? `<details open><summary>Try it</summary><div class="calc">${calcHTML(e.calc)}</div></details>` : ""}`;
      box.appendChild(d); if (e.calc) wireCalc(d.querySelector(".calc"), e.calc);
    });
    $("#notation", el).innerHTML = table(["Symbol", "Meaning", "Units", "Where it comes from"], [
      ["γ<sub>j</sub>", "outside arrivals into station j", "orders/hr", "measured"], ["P<sub>jk</sub>", "share of orders sent from j to k", "", "measured"],
      ["λ<sub>j</sub>", "total load on station j", "orders/hr", "derived (E1)"], ["μ<sub>j</sub>", "work speed per worker", "orders/hr", "measured"],
      ["c<sub>j</sub>", "crew size", "workers", "given"], ["ρ<sub>j</sub>", "utilization λ/(cμ), must be below 1", "", "derived"],
      ["C<sub>s</sub>, C<sub>a</sub>", "variability of work times and of arrival gaps", "", "measured"], ["L, W, L<sub>q</sub>, W<sub>q</sub>", "orders in station, time in station, orders waiting, wait in line", "orders; hr", "derived"],
      ["S<sub>i</sub>", "stock level for product i", "units", "decision"], ["p, h", "cost of one unit short, one unit left over", "$/unit", "owner or assumed, swept"],
      ["m", "margin per shipped order", "$/order", "owner"], ["c<sub>w</sub>", "cost of one order waiting one hour", "$/order-hr", "owner or assumed, swept"],
      ["K", "wages and equipment", "$/hr", "measured"], ["T", "operating hours per year", "hr/yr", "measured"],
      ["Π", "profit rate", "$/hr", "derived (E5)"], ["V(S)", "value of a set of changes", "$/yr", "derived (E6)"], ["𝓘<sub>ab</sub>", "interaction between two changes", "$/yr", "derived (E7)"]]);
  } });

  // ================================================================= IS1
  const D_SUM = [
    ["D1", "Random arrivals", "If orders arrive at random, the time between orders is exponential and the count in an hour is Poisson. Derived by cutting an hour into tiny slices, using only the limit (1 − x/n)ⁿ → e⁻ˣ from Calc BC. The key number is c<sub>a</sub>², which measures how bunched arrivals are: 1 for random, 0 for a fixed schedule, above 1 for clumps. A simulation of two million gaps gave 0.9994. In the model it is measured from timestamps, not assumed."],
    ["D2", "One station, one worker", "A station busy a fraction ρ of the time holds ρ/(1 − ρ) orders on average, found by balancing how often the count goes up against how often it goes down. Little's Law (L = λW) turns the count into a time. At 90% busy, each extra 1% of load adds about one more order to the line, which is why the model caps how busy the bottleneck may run."],
    ["D2b", "How much capacity to buy", "Adding capacity costs money and waiting costs money; minimizing the total gives μ* = λ + √(c<sub>w</sub>λ/c<sub>s</sub>). Spare capacity grows with the square root of demand, so a small operation should run less busy than a large one: 68% at 9 orders an hour, 95.5% at 900. The rule from González-Horta et al. (2011) gives different answers in hours and in minutes because it compares a time with a pure number. D2b puts both sides in dollars, so the units cancel. This is the clearest mathematical form of the project's literature gap."],
    ["D3", "Networks of stations", "The load on each station comes from λ = (I − Pᵀ)⁻¹γ, which uses matrices. Burke (1956) shows a random station sends random work onward, and Jackson (1957) shows the whole network can be treated as separate stations. With re-work loops the flow into a station is no longer random, yet Jackson's result still holds. Simulations of a two-station line and a looped network matched theory within 1.6%."],
    ["D4", "Small crews and uneven work", "Part A derives Erlang C for several workers sharing one line, reproducing every value in Chromy, Misuth and Kavacky (2011), Table 1. Part B derives Pollaczek-Khinchine: uneven task times lengthen waits by a factor of (1 + c<sub>s</sub>²)/2, because a random arrival is more likely to land during a long task. Three slow workers and one fast worker with the same total capacity give different waits, and with three pickers handling 9 orders an hour, one absence drops capacity below demand."],
    ["D4b", "How many workers", "Hire one more worker only while the waiting they remove is worth more than their wage. Because both are in dollars per hour, the answer does not depend on the unit of time. In the example warehouse, the best picking crew is 3 at 7.5 and 9.5 orders an hour, and 4 at 15 an hour."],
    ["D5", "Inventory", "The economic order quantity Q* = √(2KD/h) has a flat cost curve: ordering 50% too much costs only 8.3% more. The newsvendor rule stocks enough to cover demand with chance p/(p + h). The published Stockpyl example (stock level 132.8155, cost 35.0997) matched exactly. Tadayonrad and Ndiaye (2023) support judging forecasts by the inventory cost they cause, not by error size alone."],
    ["D6", "Lumpy demand", "For an item that sells half a unit per period, the normal formula recommends 1.41 units, puts a 24% chance on negative demand, and understates cost by 21%. The fix is a whole-number rule. At 100 units per period the two methods agree. The M5 competition found machine learning's edge shrank from about 40% for total sales to about 3% for one product at one store, the level a small distributor works at."],
    ["D7", "Slotting", "Putting the most-picked products closest to packing minimizes walking, proved by swapping any out-of-order pair (the rearrangement inequality) and confirmed by brute force. The proof's assumptions fail when products are ordered together or take different amounts of space. In the model, re-slotting becomes a change with a measurable effect on picking speed."],
    ["D8", "Bottlenecks", "The slowest station caps how many orders the building can ship, and past a critical amount of work in process, more work only adds waiting. This traces to Goldratt's The Goal through the Theory of Constraints review by Şimşit, Günay and Vayvay (2014). The worked problem showed the bottleneck moving from picking to packing after an upgrade, which is why changes cannot be judged one at a time."],
    ["D9", "Assembly", "D1 to D8 joined into two master equations: profit per hour, and the yearly value of any set of changes including whether two changes help each other or overlap. The engine passed 10 tests and stayed within 0.7% of a 400,000-order simulation for the whole line; one quiet, very steady station was overstated by 8.6%. Two picking speed-ups overlapped by $27,735 a year; a new picker and a packing machine reinforced each other by $128,024 when demand grew."],
    ["D10", "Safeguards", "Every known weak point got a buffer, correction or warning, each with a test (18 of 18 pass): rush hours, absences, supplier delays, uncertain costs, and service promises. With each worker out 5% of days, expected profit fell from $147 to $110 an hour and a third picker went from worth $5,935 to $32,074 a year. Still missing then: loops, shared workers, receiving, start-up time and multi-year costs, the work for Independent Study 2."],
  ];
  register({ id: "is1", key: "02", title: "Independent Study 1", group: "The research", render(el, D) {
    el.innerHTML = `<section class="hero"><span class="eyebrow">Independent Study 1 · Fall 2026</span><h1>Building the math from first principles</h1>
      <p class="lede">Phase one studied the math behind the model's foundations (probability, queues, networks of stations, inventory, optimization and bottlenecks) and showed that the pieces fit together into one working calculation.</p></section>
      <div class="grid g2"><div class="card"><h4>The plan</h4><p class="small">Study the math behind the foundational metrics: probability and random arrivals, queueing on single stations and multi-station lines, inventory, optimization and bottleneck theory. Confirm that the variables of the foundational model can coexist in one calculation.</p></div>
      <div class="card"><h4>The product: a Foundations Notebook</h4><ol class="small steps" style="margin:0"><li>Notation and assumptions document</li><li>Hand derivations in my own words (single queue, newsvendor, slotting rule, three-station line)</li><li>Python checks that each derivation reduces correctly</li><li>A source log in APA 7</li></ol></div></div>
      <h2>Where the topic came from</h2>
      <p>The project started as golf swing biomechanics using TrackMan data, then moved to operations research for pro sports teams, which grew too broad. It settled on logistics after a seven-source learning log (a JIT paper, a Theory of Constraints review, a healthcare bottleneck study, a logistics review, an inventory forecasting paper, an M/M/1 paper and an Erlang C paper). My own conclusion from that reading set the direction: existing math and machine-learning models are built for large firms, and a small-business version needs a different, simpler model. A janitorial-supplies distributor in Syosset is the intended real case study. Prof. Gad Allon (Wharton) recommended <i>The Goal</i>.</p>
      <h2>The derivations, D1 to D10</h2>
      <p class="muted">Summaries of each derivation and what it contributes to the model. Warehouse numbers come from an illustrative example with made-up inputs, not from the Syosset distributor. The equations themselves are on the <a href="#math">Original math</a> page.</p>
      <div id="dsum"></div>
      <h2>What Independent Study 1 handed to Independent Study 2</h2>
      <p>The building blocks were correct and fit together. Independent Study 2 had to test the assembled model with statistical tests, fix the 8.6% weak spot at quiet steady stations, add the missing pieces from D10, and test on real data.</p>`;
    $("#dsum", el).innerHTML = D_SUM.map(([k, t, s]) => `<div class="card" style="margin:0.7rem 0"><div class="head" style="display:flex;gap:0.7rem;align-items:baseline"><span class="eq" style="all:unset;font:700 0.78rem var(--f-mono);background:var(--tape);color:var(--tape-ink);padding:0.2rem 0.45rem;border-radius:3px">${k}</span><h4>${t}</h4></div><p class="small" style="margin-bottom:0">${s}</p></div>`).join("");
  } });

  // ================================================================= IS2
  register({ id: "is2", key: "03", title: "Independent Study 2", group: "The research", render(el, D) {
    const hs = D.bench.hard_sealed, ss = D.bench.sealed, exact = [...hs.rows, ...ss.rows].filter((r) => r.pick === r.best).length;
    const ra = Object.fromEntries(D.real2["R-A"].card.map((c) => [c.id, c]));
    const rows = [
      ["1. Learn statistical significance testing and choose the tests", "TOST equivalence chosen and defended over a plain t-test; chi-square and bootstrap KS for checking real data; the tests themselves validated before use", "#stats", "Statistics lab", true],
      ["2. Build a program that runs the equations on any data, including large amounts", "Model engine E1 to E7, Erlang A, variability down a line, uncertainty ranges; a data pipeline with a validation gate; 5,000,000 rows processed in about 5 seconds", "#workbench", "Model workbench", true],
      ["3. Test on real public data, holding some back and predicting it blind", `Three real datasets, rules written first, each run once. Call center failed 1 of 6. Warehouse stock rule delivered ${fmt.pct(ra["R-A1"].realized)} at a 90% target. Factory: right bottleneck; workload test flawed by a data cutoff`, "#realdata", "Real data", "mixed"],
      ["4. Build a warehouse simulation with random arrivals, random work, absences and lumpy demand", "Independent simulators that share no code with the model: crews, lines of stations, customers who give up, absent workers, order-by-order histories, brute-force stock levels", "#sim", "Simulation lab", true],
      ["5. Compare equations to simulation with statistical tests and investigate every gap", "186 of 186 checks; every exact formula shown equivalent within ±5% by TOST; every gap fixed with a mechanism or recorded as a limit", "#verify", "Verification", true],
      ["6. Define how a change is valued in $/yr and test that rule", `V(S) in dollars per year with interactions and flip points; tested on 80 sealed companies against re-simulation of every plan: exact best plan in ${exact} of 80`, "#benchmark", "Benchmark", true],
      ["7. Run everything at different scales", "Two size bands, 2 to 100 and 100 to 250 workers, 160 companies; a 5,000,000-row data test", "#benchmark", "Benchmark", true],
    ];
    el.innerHTML = `<section class="hero"><span class="eyebrow">Independent Study 2 · November 2026</span><h1>Testing the model until it held up</h1>
      <p class="lede">The proposal: find out whether the equations from Independent Study 1 are correct, work out what their outputs mean as a decision, and deliver an interactive portal where the simulations run, plus a written log of every change made to the formulas. This site is that portal.</p></section>
      <h2 style="margin-top:0">What was promised and what was delivered</h2>
      ${table(["Proposal step", "What was delivered", "See it", "Status"], rows.map((r) => [esc(r[0]), esc(r[1]), `<a href="${r[2]}">${r[3]}</a>`, r[4] === "mixed" ? `<span class="chip warn">Done, mixed</span>` : chip(true, "Done")]))}
      <h2>How the work unfolded</h2>
      <div class="timeline">
        <div class="item"><span class="eyebrow">November 12</span><h4>Proposal written</h4><p class="small">Peer forum questions shaped the plan: Ming asked whether results would hold on real data; Angela suggested answering one question fully before the next.</p></div>
        <div class="item"><span class="eyebrow">November 13 · Build 1 and 2</span><h4>Engine, simulator, statistics</h4><p class="small">Model engine E1 to E7 with guardrails that refuse unstable inputs; an independent simulator; 50 checks, then 65. Statistics study done and TOST chosen. Found that steady work made the plain formula 35% too high, and fixed it (C-001, C-004). Timestamp rounding and demand ground-truth problems found and fixed in the data pipeline (C-002, C-003).</p></div>
        <div class="item"><span class="eyebrow">November 17 · Build 3</span><h4>First real-data blind test: failed</h4><p class="small">Erlang A added (76 checks). 417,149 real bank calls, rules committed first. Found that headcount is not capacity: agents were available for calls only about 38% of the time. The blind half failed 1 of 6 criteria and was recorded as a failure (C-006 to C-008).</p></div>
        <div class="item"><span class="eyebrow">November 19 · Build 4 and 5</span><h4>Portal, benchmark, ranges, warehouse and factory</h4><p class="small">A mock company exposed downstream stations predicted 24% and 43% too high; Whitt's linking equation fixed it and passed a held-out check (C-009). 160-company benchmark: 27 of 28 sealed criteria. Uncertainty ranges added; the first coverage test failed, the fix passed on fresh companies (C-011, C-012). Real warehouse and factory tests: 3 of 5 (C-013).</p></div>
        <div class="item"><span class="eyebrow">November 23</span><h4>Reproduced from a clean copy</h4><p class="small">A fresh download of the code, installed from scratch, re-ran everything: 87 of 87 checks, all portal pages passing, benchmark development results reproduced. Product report and defense guide written.</p></div>
      </div>
      <h2>Rules that kept the testing honest</h2>
      <div class="grid g2x">
        <div class="card"><h4>Rules before results</h4><p class="small">Every test's pass rule was committed to version control before any result existed, so the timestamps prove the order.</p></div>
        <div class="card"><h4>Development vs. sealed data</h4><p class="small">Fixes were made on development data and proven on sealed or fresh data the fix never saw. Sealed sets refuse to run twice.</p></div>
        <div class="card"><h4>A fix needs a mechanism</h4><p class="small">"Adjusted until it matched" is not allowed. Every change names why it works and the test it had to pass.</p></div>
        <div class="card"><h4>Failures stay</h4><p class="small">A failed test is never deleted or re-run on the same data. It is either fixed with a mechanism or reported as a limit.</p></div>
      </div>
      <h2>Known limits, which set Independent Study 3</h2>
      <ul>
        <li><b>Wave arrivals.</b> The real warehouse released orders in batches of up to 594 at once. The model assumes random arrivals. Next change: batch arrivals.</li>
        <li><b>Skewed demand.</b> The stock rule overstocked at an 80% target because real demand is skewed. Next change: a skewed demand distribution.</li>
        <li><b>Effective capacity.</b> Real workers are available less than headcount suggests. The model must measure it.</li>
        <li><b>Near capacity, small samples give wide ranges.</b> The model flags those stations instead of hiding it.</li>
        <li><b>The benchmark follows the model's own assumptions.</b> It proves the decision logic and pipeline. Real data is where the assumptions get tested.</li>
        <li><b>No real distributor's waiting times tested yet.</b> That is the Syosset case study.</li>
      </ul>`;
  } });
})();
