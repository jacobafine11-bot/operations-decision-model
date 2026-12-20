<!-- Copy of the Claude Doc https://claude.ai/artifact/SGziYHS3UsSaTgF4zoXdit as of 2026-12-20 (C-029). The doc is the living version. -->
# Paper Evidence Map: Operations Decision Model

Dec 14, 2026 · @Jacob

## Status

The model is finished and frozen for the paper (GitHub commit `221d3f5`, December 20, 2026). Every equation is in Model Map 2.0, every change and test is in the change journal (C-001 to C-029, failures included), and all 206 automated verification checks pass. C-028 was added on December 20, after the freeze, to fix the stock rule’s calibration.

Decision, December 14: there will be no outside distributor case study. The evidence is real public data (a UK wholesaler, a bank call center, a warehouse and a factory) plus simulated companies built from that real data. Every limit that follows from this is stated in the Limits section below.

How to use this doc: each section is one piece of the paper's argument, with the result and where to find the proof. The writing, the hand derivations and the conclusions are yours. This doc is the map you write from, not text to copy.

## Research question and answer

**Question (reworded December 8):** *How can a general mathematical model, built from a distribution warehouse's own order, staffing and inventory data, decide whether a change is worth making in dollars per year, and when is a change in inventory or warehouse operations a better investment than automation?*

**The gap it fills:** the literature you reviewed (the seven-source learning log) builds these models for large firms with engineers and rich data. Small distributors (2 to 250 workers) have only what their order and accounting systems record. Your own learning log named this gap.

**Answer, as a method:** the model turns order history into a dollar value per year for every candidate change, using queueing math for the warehouse floor and stock math for inventory. In 80 sealed simulated companies it picked a near-best plan every time, against 31 of 80 for a rule of thumb.

**Answer, for the real case company (UK wholesaler):**

- Changing inventory strategy was the most valuable change whenever more than about a quarter of short units are lost sales.
- Re-slotting fast movers wins below that.
- Adding staff never paid.
- Automation (pick-to-light) was worth about £1,000 a year at 10 minutes per order and about £17,000 at 15, because its value steps with how many whole pickers it saves (C-029).

The decision frozen on year 1 held on the unseen year 2 (7 of 7 pre-set checks).

## The model in plain terms

Four parts. Numbers match Model Map 2.0.

| Part | What it answers | Equations | Core idea in one line |
| --- | --- | --- | --- |
| 1. The warehouse floor | How long orders wait at each station, and what changes if you add a worker, speed a station up or re-slot | 1 to 8, with 4b, 4c, 5b | Queueing theory: waits explode as a station nears 100% busy (Erlang C, Kingman), and unevenness passes down the line |
| 2. Inventory | How much of each product to hold | 9 to 9h | The newsvendor rule: stock until the chance of running short equals holding cost ÷ (holding + shortage cost), using each product's real demand shape and the supplier's wait |
| 3. The decision | Which set of changes is worth the most per year after its own costs | 10 to 16 | Profit per hour from throughput, minus waiting and stock costs; try every affordable plan and keep the best |
| 4. How sure we are | A range around every prediction | 17 to 19 | Re-run the model on resampled inputs plus the formula's own measured error, and report the middle 90% |

**Your original math (what is new, not from the sources):**

- The dollar decision layer that puts floor changes, inventory changes and automation on one scale (E5 to E7, flip points).
- The fix for wave arrivals at the station after a wave station (C-019).
- Ranges that include the formula's own approximation error (C-012).
- The demand-shape selection rule and cost-based target for skewed, lumpy demand (D11, D13 to D15, 9f).
- The lead-time extensions D16 and D17.
- Choosing the forecast by its dollar cost, not its error (9e).

The building blocks they rest on (Erlang C, Kingman, newsvendor, Panjer recursion, Whitt's QNA) are standard and get cited.

## The research arc, step by step

The course arc, and where each step is already done.

| Course step | What you did | Where the proof is |
| --- | --- | --- |
| Choose a topic | Golf, then pro sports operations, then logistics; settled on small distribution warehouses | Learning logs; site page "Original math" |
| Synthesize literature | Seven-source learning log: JIT, Theory of Constraints (Goldratt; Şimşit et al.), healthcare bottlenecks, logistics review, inventory forecasting, M/M/1, Erlang C | Drive "Math Research" folder |
| Identify a gap | Existing models assume large firms; small distributors need a model built from the data they already have | Your learning log conclusion; research question |
| Create original math | Independent Study 1: the decision framework. IS2: fixes found by testing. IS3: lumpy demand, waves, lead times | Model Map 2.0; IS1 Derivation Summaries |
| Verify with significance tests | TOST equivalence, McNemar, pre-registered pass rules, coverage and calibration checks, sealed test sets run once | Verification report (206 checks); change journal |
| Test on real data | Bank call center, warehouse, factory (IS2); UK wholesaler, two years, second year sealed (IS3) | Site "Real-data tests" and IS3 pages |
| Write up in APA 7 | Not started (next step) |  |
| Present | Not started; the site and Model Map are ready-made visuals |  |

## Statistical testing used, and why

This is the course's second skill target. Each method below was chosen for a reason you can explain in one sentence.

| Method | Question it answers | Why this one | Where used |
| --- | --- | --- | --- |
| TOST (two one-sided tests), ±5% margin, α = 0.05 | Is the formula's answer the same as the simulation's, within 5%? | A plain t-test rewards weak evidence ("no significant difference" is easy with noisy data). TOST makes closeness the thing you must prove | Every exact formula vs simulation (C-005); 19 formulas passed |
| Batch means | What is the honest error bar on a long simulation? | Wait times next to each other are correlated, so treating them as independent would shrink the error bar falsely | All simulation comparisons |
| McNemar exact test | Does the model pick the best plan more often than a rule of thumb, on the same companies? | Paired yes/no outcomes on the same companies; only the disagreements carry information | C-018 (33 vs 13 of 40, p = 1.9 × 10⁻⁶); C-019 replication (35 vs 11 of 40, p = 8 × 10⁻⁷) |
| Coverage tests | Do the 90% ranges contain the truth about 90% of the time? | Checks the uncertainty, not just the average | C-011 (failed), C-012 (passed: 89.1%, 88.8%, 86.5%) |
| Calibration gates | Does a promised in-stock rate come true? | The business cares whether "99% in stock" is real | C-020, C-024, C-026, C-027 |
| Pre-registration and sealed sets | Were the rules chosen before seeing the answer? | Stops tuning the test until the model passes; failures stay on record | Every test from C-005 on; rules committed to GitHub first |

## Evidence table

Each row is one claim the paper can make, the result behind it, and its journal entry.

| Claim | Result | Entry |
| --- | --- | --- |
| The formulas are mathematically right | 19 exact formulas equal independent simulation within ±5% (TOST); 206 of 206 automated checks pass | C-005, Verification report |
| The model picks good plans | Exact best plan in 78 of 80 sealed simulated companies, near-best in 80 of 80; rule of thumb near-best in 31 of 80 | C-010 |
| It survives broken assumptions | 40 companies built to break it (waves, rush hours, absences): near-best 33 of 40 vs 13 for the rule of thumb, McNemar p = 1.9 × 10⁻⁶ | C-018 |
| The wave fix works on new companies | Near-best 35 of 40 vs 11 of 40, p = 8 × 10⁻⁷ | C-019 |
| Its ranges are honest | 90% ranges contained the truth 89.1% (station waits) and 88.8% (total time) of the time on 80 fresh companies | C-012 |
| It finds the bottleneck in real data | Real factory: correct bottleneck named | C-013 |
| Lumpy demand needs its own stock rule | Exact compound rule (D11): 6 of 6 on 54,238 real product-weeks | C-014 |
| The real-company decision holds on an unseen year | Frozen on year 1, opened year 2 once: 7 of 7; stock cost down 50% vs the old rule; 98.7% in stock vs 99.3% promised over 110,611 product-weeks | C-020 |
| Machine learning earns its place in dollars | LightGBM 3.5% cheaper in stock cost on year 1, 4.8% on unseen year 2 | C-015 |
| The demand-shape rule works where the truth is known | 3 simulated companies: 6 of 6, 28% to 46% cheaper than the bell-curve rule | C-024 |
| Supplier waits are handled | Fixed waits (D16): 27 of 27 gates, 17% to 24% cheaper than the textbook rule. Varying waits (D17): 18 of 18, 2.5% to 12% cheaper than planning on the average wait | C-026, C-027 |
| Strategy vs automation | Inventory change worth more than 25x the best floor change at 100% lost sales, about 2x at 25%; automation’s value steps with whole pickers saved, about £1,000 at 10 minutes and £17,000 at 15 | C-020, C-021 |
| The in-stock promise can be made to come true | Calibrated mode (forecast error in the spread + track-record target): within 0.06 points of the promise in 3 of 3 simulated companies; 99.28% vs 99.28% on an after-the-fact look at year 2. Cost lower in only 2 of 3, so it is an option, not the default | C-028 |

## Failures kept on record

These are a strength in the paper: they show the tests could fail, and each one led to a fix that was then tested on fresh data.

| Entry | What failed | What it taught, and the fix |
| --- | --- | --- |
| C-008 | First real-data blind test (bank call center): 1 of 6. Waits predicted about 2x too high | Headcount is not capacity (C-007): agents were free only about 38% of the time. The model-selection score must penalize bias, not just scatter |
| C-011 | 90% ranges held the truth only 73.4% of the time | The formula's own error was missing from the ranges. Added in C-012, which then passed on 80 fresh companies |
| C-013 | Real warehouse at the 80% target overstocked (86.3%); factory workload off by 36.9% | Demand is skewed, which led to D11; orders arrive in waves, which led to C-017 |
| C-015 | First lookalike rehearsal: 0 of 3 | Fixed target and short size history; fixes D13 to D15 written down before the next test |
| C-018 | Wave companies: 11 of 15 improved, rule needed 12 | Found a blow-up for large idle crews; fixed and replicated in C-019 |
| C-025 | Pre-registered hypothesis about censored sales: not supported as written | Still showed that savings measured on sales run low when items are out of stock, so year 2's "10% to 46% of the promise" is a floor |
| C-028 | Cost gate: the calibrated stock rule cost 1.8% more in 1 of 3 companies, and saved 5.6% less on the year-2 look | Hitting the promised stockout frequency is not the same as lowest cost when shortages sit in rare bulk orders. Kept as an optional mode; per-product or units-short calibration would be the next step |

## Limits to state in the paper

Stated plainly, these make the paper stronger. Each comes with what would remove it.

- **No private distributor data.** The evidence is public data plus simulated companies built from it. So the model is shown to work for demand like the UK wholesaler's, not proven for every distributor. *Would remove it:* running the built pilot tool on a real distributor's export.
- **The dollar value depends on the lost-sales share.** Sales data cannot show how many customers leave when an item is out, so savings are given as a range (10% to 100% lost). Year 2's realized "10% to 46% of the promise" was measured on sales, which runs low (C-025).
- **Sales are not demand.** Out-of-stock weeks hide demand; the public data has no stock-on-hand records.
- **The floor model has not met real warehouse scan times.** Picking times for the case company are assumed and swept across a range. On small online sellers (Olist), handling time is set by routines such as daily pickups, so the queue model did not fit.
- **Some situations stay rough.** Waits after a wave station and companies with heavy absences carry larger errors (C-018), though decisions mostly held. Lumpy items gain little from the new stock rules.
- **Not modeled:** minimum order quantities, shared forklifts and dock doors, and truck cutoffs.

## What you write next

The model work is done. What is left is yours to write: the paper, the derivations, the AI-use statement and the presentation.

**Paper outline (APA 7 research paper), with what feeds each section:**

| Section | What goes in it | Draw from |
| --- | --- | --- |
| Abstract | Question, method, headline results, main limit (about 250 words) | Answer section above |
| Introduction | Why small distributors decide by gut feel, the gap, the research question | Learning log; your Syosset visits |
| Literature review | Queueing, Theory of Constraints, inventory and forecasting, what they assume | Seven sources plus the standard results you build on |
| Method | The four parts of the model; the data; the testing protocol (pre-registration, sealed sets, TOST, McNemar) | Model in plain terms; statistical testing tables |
| Results | Verification, benchmark, real data, case company, lead times | Evidence table |
| Discussion | Strategy vs automation; what the failures taught; limits | Failures and Limits sections |
| Conclusion | What a small distributor can do with this |  |
| References | APA 7 reference list | List below |

**Hand derivations to write yourself** (the course expects your own math):

1. Why waits blow up near full use: M/M/1 wait, then the Erlang C idea for crews.
2. The newsvendor critical ratio p/(p+h), from "the last unit stocked is worth it only if...".
3. Kingman's correction for uneven work (state it and explain each term).
4. The protection interval: why stock must cover R + L weeks, and the mixture for a random L (D16, D17).
5. The pick-to-light staircase: pickers = ceil(peak orders × picking time ÷ (60 × 0.85)), before and after a 30% speed-up, and why the value jumps instead of crossing one threshold.

**Sources to cite** (check each in the original before citing): Goldratt, *The Goal*; Şimşit, Günay and Vayvay (2014); Kingman (1961); Whitt (1983) on QNA; Syntetos, Boylan and Croston (2005), the demand-class cutoffs; Panjer (1981); Silver, Pyke and Thomas on inventory; Hadley and Whitin (1963); Schuirmann (1987) on TOST; McNemar (1947); Ke et al. (2017) on LightGBM; Chen, Sain and Guo (2012) for the wholesaler data.

**Ready-made visuals for the presentation:** the research site (benchmark charts, year-2 backtest, simulations that run live), Model Map 2.0 for the equations, and the IS3 page for the before-and-after.

**Also owed:** an AI-use statement saying the code was written with AI help while the research design, decisions and writing are yours.
