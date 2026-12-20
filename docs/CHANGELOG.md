# Change Log

Every change to an equation, estimator, or test gets an entry: what
changed, the mechanism-based reason, and the test that triggered it.
"Adjusted until the output matched" is not a valid reason and will not
appear here.

---

## C-029 — Reporting correction: pick-to-light's value is a staircase in whole pickers, not a 15-minute threshold
**Date:** 2026-12-20. Code: analysis/c029_ptl_staircase.py → results/c029_ptl_staircase.json (same code and inputs as
is3_backtest.py B7, rerun across picking times 6 to 25 minutes; no score changes).
**Why:** Jacob asked how the model knows the difference between GBP 1,033 at 10 minutes and GBP 16,935 at 15.
**Answer:** almost all of each figure is whole pickers. Staffing rule: enough pickers that the peak hour (23 orders an
hour in year 2) is at most 85% busy, so pickers = ceil(23 · t / (60 · 0.85)). Pick-to-light makes picking 30% faster, so
the same rule needs ceil(23 · 0.7t / 51) pickers. Value = (pickers saved × GBP 16,000) − GBP 15,000 a year for the
system (GBP 60,000 over 5 years + GBP 3,000 upkeep) + wait value (GBP 5 an order-hour; tens of pounds at most).
At 10 minutes: 5 → 4 pickers, 16,000 − 15,000 + 33 = 1,033. At 15 minutes: 7 → 5 pickers, 32,000 − 15,000 − 65 = 16,935.
**What was wrong:** "pick-to-light pays only if picking takes 15+ minutes per order" reads as one threshold. Across 6 to
25 minutes the value steps between about GBP 1,000 (one picker saved: 6-8, 10, 11, 13 min) and 17,000 to 49,000 (two or
more saved: 9, 12, 14-25 min). It is never negative in that range under these assumptions. B7's pre-registered gate
(below 5k at 10 minutes, above 5k at 15) still passes as written; only the interpretation is corrected.
**Also worth stating:** picking time, the 30% speed-up, the wage and the system cost are all assumed (the data has
no picking timestamps), and rounding to whole people decides the answer, so a real warehouse's own picking time
matters more than any single figure here.

---

## C-028 — Forecast error in the stock rule's spread (Fix A) and track-record calibration (Fix B): calibration fixed, cost mixed (8 of 9 gates; G3 failed in 1 company)
**Date:** 2026-12-20. **Rules:** docs/PREREGISTRATION_C028.md (0bf9c20, committed before the sealed run; one
development seed disclosed). Code: `forecast_error_kappa`, `recalibrated_target`, `randomized_pit` and stock variant
`v3AB` in analysis/is3_pipeline.py; 6 suite checks (tests/c028_calibration.py). Test: analysis/c028_forecast_spread.py
→ results/c028_sealed.json, run once.
**Why:** on year 2 the stock rule delivered 98.7% in stock against 99.3% promised, and about a third of the saving gap
was the new rule running short more than it predicted. Diagnosis: v3 treats the LightGBM forecast as the true mean
(its spread ignores forecast error) and takes its dispersion from the 12-week window, so the spread does not grow
when the forecast ramps into the busy season.
**Fix A:** line-count dispersion φ + κ·m, with κ = max(0, Σ[(n − m)² − φm] / Σm²) over the trailing 26 finished weeks
(the variance of a gamma-mixed rate with squared CV κ); κ·m² grows with the forecast level.
**Fix B:** target cr replaced by the cr-quantile of the trailing 26 finished weeks' randomized PIT values under Fix A.
**Test:** production pipeline on three fresh simulated companies (300 products, 3 years, seasons scaled and shifted
year to year, product levels drifting), scored on years 2 and 3.

| company | v3 in-stock (gap, pts) | Fix A | Fix A + B | cost, A+B vs v3 | G3 |
|---|---|---|---|---|---|
| 20261228 | 98.45% (-0.83) | 98.72% (-0.57) | 99.34% (+0.06) | -17.8% | pass |
| 20261229 | 98.41% (-0.87) | 98.75% (-0.53) | 99.27% (-0.01) | +1.8% | **fail** |
| 20261230 | 98.32% (-0.96) | 98.65% (-0.64) | 99.33% (+0.05) | -10.4% | pass |

**Result:** G1 3/3 (Fix A + B within ±0.06 points of its promise, from −0.83 to −0.96 for v3), G2 3/3, **G3 2/3**:
cheaper by 17.8% and 10.4%, but 1.8% dearer in company 20261229. There the extra stock cut units short by 27% yet
104,579 units stayed short: shortage cost sits in a few very large orders that no sensible stock covers, so the extra
holding (£28,331) outweighed the shortage saved (£24,301). Fix A alone moves calibration about a third of the way.
**Exploratory look at year 2 (spent, after the fact, not evidence):** analysis/c028_year2_lookback.py re-scored the
110,611 year-2 product-weeks. v3 reproduces C-020 exactly (98.71% in stock, saving £401,589 a year). Fix A + B
delivered **99.28% against 99.28% promised**, but its saving was **£378,900** (holding +£92,404, shortage −£69,716):
the same pattern as company 20261229.
**What it means:** both diagnosed problems are fixed. The promise now comes true, in simulation and on the real
year. But hitting the promised stockout *frequency* is not the same as minimizing cost when shortage *size* is
concentrated in rare bulk orders: pooled recalibration lifts every product's stock, including products that were
already right. **Decision:** v3 stays the default (it minimizes cost on the evidence we have); v3AB is an optional
calibrated mode for a distributor who needs a dependable in-stock promise (for example a service-level contract).
Not attempted (would be the next step): calibrating per product or on expected units short rather than frequency.
**Also fixed:** `pmf_nb_fft` now uses exp(−r·log1p(·)) and a measured noise floor, so dispersion barely above 1 no
longer fails; it agrees with the independent Panjer recursion to about 10⁻¹³ (suite check).

---

## C-027 — Random supplier lead times (D17): all 18 gates passed under the pre-registered rules
**Date:** 2026-12-14. **Rules:** docs/PREREGISTRATION_C027.md (f4a3cb3, committed before the sealed run; one
development seed disclosed there). Code: `reorder_level_random_lead` in model/demand.py; 6 suite checks (one is a
200,000-draw Monte Carlo check of the mixture). Test: analysis/c027_random_lead.py → results/c027_sealed.json, run once.
**Why:** C-026 assumed every delivery takes exactly L weeks. Real suppliers vary. No real distributor data is
available (decision 12/14), so this is a simulation test.
**Equation (D17):** P(D_prot <= s) = Σ_L P(L) · P(D over 1 + L weeks <= s); S = smallest s reaching p / (p + h).
A fixed lead time gives back D16 exactly.
**Test:** three fresh companies (seeds 20261222/23/24), 200 products, 3 years; each weekly order draws its own lead
time (V1: 1 to 3 weeks; V2: 1 to 7 weeks), same draws for every rule. D17 vs D16 at the mean lead time vs the
textbook normal rule with lead-time variance (Silver, Pyke and Thomas).

| company | case | D17 in-stock vs promised | vs textbook normal | vs D16 at mean |
|---|---|---|---|---|
| 20261222 | V1 | 97.7% vs 99.3% | -19.6% | -2.5% |
| 20261222 | V2 | 97.6% vs 99.3% | -7.5% | -5.4% |
| 20261223 | V1 | 97.7% vs 99.3% | -16.7% | -4.7% |
| 20261223 | V2 | 97.6% vs 99.3% | -1.8% | -4.3% |
| 20261224 | V1 | 97.7% vs 99.3% | -23.4% | -6.2% |
| 20261224 | V2 | 97.7% vs 99.3% | -12.5% | -12.3% |

**Result:** G1 6/6 (gap 1.6 to 1.7 points), G2 6/6, G3 6/6.
**Scoring slip, disclosed:** the script as first run scored G2 with C-026's 10% bar instead of the pre-registered
"lower cost", printing 4/6. G2 was re-scored from the saved results to the committed rule; nothing was re-run. Read
honestly: against the textbook rule the gain is large when lead times vary a little (17% to 23%) and small to modest
when they vary a lot (2% to 13%).
**What it means:** knowing only the average lead time costs 2.5% to 12% more and loses about 1 point of in-stock;
the textbook formula, which assumes a bell curve, costs more again. D17 needs the lead-time spread, which a
distributor gets from purchase-order receipt dates.

---

## C-026 — Supplier lead times (D16): order-up-to level over review + lead time (all 27 gates passed)
**Date:** 2026-12-10. **Rules:** docs/PREREGISTRATION_C026.md (fee5906, committed before any code). Code:
model/demand.py (`Tabulated`, `over_interval`, `reorder_level`), tests/c026_leadtime.py (9 checks in the suite).
Test: analysis/c026_leadtime.py → results/c026_leadtime.json, run once.
**Why:** every earlier stock rule assumed an order placed this week arrives this week. Real distributors wait 1 to 4
weeks for suppliers, so the stock has to cover review period plus lead time (R+L), and the hold cost is charged over R.
**Equation (D16):** S = smallest s with P(D over R+L periods <= s) >= p / (p + R·h). Compound negative binomial scales
its rate with R+L at the same dispersion; anything else is convolved R+L times exactly. R=1, L=0 reproduces D13.
**Test:** three fresh lookalike companies (seeds 20261219/20/21), 200 products, season repeated 3 years, weekly review,
lead time 1, 2, 4 weeks, backorders, real pipeline of orders in transit, 16-week warmup. D16 vs a normal curve over R+L
(the textbook rule) and vs the one-week rule that ignores lead time, all at the same target.

| company | lead | predicted in-stock | realized | gap (pts) | D16 vs normal R+L | D16 vs one-week | one-week in-stock |
|---|---|---|---|---|---|---|---|
| 20261219 | 1 wk | 99.3% | 98.4% | -0.95 | -21.4% | -25.6% | 93.9% |
| 20261219 | 2 wk | 99.3% | 98.0% | -1.33 | -19.5% | -56.1% | 85.2% |
| 20261219 | 4 wk | 99.3% | 97.4% | -1.90 | -16.7% | -74.7% | 67.4% |
| 20261220 | 1 wk | 99.3% | 98.4% | -0.95 | -23.6% | -30.1% | 93.9% |
| 20261220 | 2 wk | 99.3% | 98.0% | -1.30 | -22.8% | -62.1% | 85.9% |
| 20261220 | 4 wk | 99.3% | 97.4% | -1.92 | -21.2% | -76.6% | 68.2% |
| 20261221 | 1 wk | 99.3% | 98.3% | -1.09 | -22.0% | -34.5% | 93.7% |
| 20261221 | 2 wk | 99.3% | 97.8% | -1.49 | -19.4% | -61.7% | 84.9% |
| 20261221 | 4 wk | 99.3% | 97.2% | -2.17 | -18.6% | -76.2% | 66.3% |

**Result:** G1 9/9 (calibration within 2.5 points; D16 runs 1 to 2 points under its promise, widening with lead time),
G2 9/9 (16.7% to 23.6% cheaper than normal over R+L), G3 9/9 (25.6% to 76.6% cheaper than ignoring lead time; that
rule's in-stock share collapses to about 67% at 4 weeks).
**Honest limits:** lead times are fixed here; real supplier lead times vary, which adds variance this test does not
include. By demand class (company 20261219, L=2) the gain is concentrated in smooth (-35%) and erratic (-25%) items,
smaller on intermittent (-10%), and lumpy items are slightly worse than the normal rule (+2.7%). The small, growing
under-delivery on calibration points the same way as the 12-week estimation window lagging the season.

## C-025 — Is the over-promise the model or the measurement? Censored sales (hypothesis not supported as written)
**Date:** 2026-12-10. **Rules:** docs/PREREGISTRATION_C025.md (a5754d1; follow-up added after part A's result, before
part B ran). analysis/c025_censoring.py → results/c025_censoring.json, c025b_censoring.json. Each run once.
**Question:** year 2's realized saving was 0.46 of the promise (C-020/C-021), but on the lookalike, where demand is
fully seen, the value estimate was within 7% (C-016). Is the gap the measurement (sales cut off by stockouts)?
**Design:** six fresh simulated companies (real rates, order sizes, prices, season) whose **own** stocking cuts off their
sales; the model sees only those sales. Promised (model's distribution), measured (on sales, as C-020), true (on the
true demand distribution).
- Part A, company stocks to 90%: C1: measured/promised -0.15, true/promised 2.34, demand cut off 34%; C2: measured/promised -0.18, true/promised 2.62, demand cut off 37%; C3: measured/promised -0.18, true/promised 2.32, demand cut off 58%. P1, P2 held; **P3 failed** in all three:
  the measured saving was negative, not just smaller (the better rule looked worse).
- Part B, company stocks to 98%: B1: measured/promised 0.76, true/promised 2.23, demand cut off 26%; B2: measured/promised 0.70, true/promised 1.69, demand cut off 24%; B3: measured/promised 0.29, true/promised 2.03, demand cut off 51%. **P1 failed in B1** (0.76 vs 0.70); P2, P3 held.
- **Verdict:** H not supported as pre-registered. **What held in all six:** the true saving exceeded the promise
  (1.7 to 2.6 times), and the saving measured on sales was far below the true saving (by 2.4 to 7 times, or of the wrong
  sign). Sales-based measurement is biased **down**, and the model built on censored sales under-promises.
- **Consequence:** year 2's 0.46 cannot be read as "the model promises twice too much"; sales data cannot settle it.
  Reports now call the year-2 figure a measurement on sales, likely a floor. The decisive data is stock on hand, which
  the pilot asks for. Caveat: these simulated companies cut off 25% to 58% of demand (spiral-down), likely more than
  the real wholesaler, so the size of the effect there is unknown.

---

## C-024 — Independent simulation test of the demand-shape rule (C-023 Upgrade 1): 6 of 6 passed
**Date:** 2026-12-10. **Rules:** docs/PREREGISTRATION_C024.md (fd8cc7f), committed before the script existed. Run once:
analysis/c024_sim_demand.py → results/c024_sim_demand.json.
**Why:** C-023 checked Upgrade 1 only on year 1, which helped build it; year 2 is spent. Three fresh companies from the
IS3 lookalike generator (real rates, real donor size histories, real prices, real season), with true demand known.
- **S1:** rule -46.3% vs Equation 8 (G1 PASS); coverage 97.9% vs 99.3% promised (-1.41 points, G2 PASS); Equation 8 covered 93.6%; vs oracle: rule +80%, Equation 8 +234%; stock value +63%; 12,870 product-weeks.
- **S2:** rule -45.2% vs Equation 8 (G1 PASS); coverage 97.8% vs 99.3% promised (-1.54 points, G2 PASS); Equation 8 covered 93.4%; vs oracle: rule +48%, Equation 8 +170%; stock value +59%; 12,104 product-weeks. (S2: negative-binomial line counts, phi drawn from 21,719 real windows, median 1.24.)
- **S3:** rule -27.6% vs Equation 8 (G1 PASS); coverage 98.2% vs 99.4% promised (-1.21 points, G2 PASS); Equation 8 covered 94.4%; vs oracle: rule +94%, Equation 8 +168%; stock value +98%; 6,983 product-weeks. (S3: rates x 0.3, a smaller distributor.)
- **By demand class (Syntetos-Boylan), rule vs Equation 8:** biggest gains on erratic products (-48% to -51%); smallest
  on intermittent products in the small company (-4%). The rule never lost to Equation 8 in any class or company.
- **Still open, as before:** cost 48% to 94% above the oracle (the forecast window, not the shape, is the gap), and the
  rule holds 59% to 98% more stock value than Equation 8. Coverage runs 1.2 to 1.5 points under its promise.
- **Meaning:** Upgrade 1 now has independent support beyond the case company. It is a simulation test: it shows the rule
  works when demand behaves like this wholesaler's, not that every distributor's demand does.

---

## C-023 — Measured outside-arrival variability (Upgrade 2) and Equation 8 for skewed demand (Upgrade 1)
**Numbering:** filed as C-021 on branch `upgrades-ca-demand`; renumbered C-023 when merged to main on 2026-12-08, because
the parallel branch `saving-report-and-visit-kit` had already claimed C-021 (17:26) and C-022 (17:34). File names
(docs/PREREGISTRATION_C021.md, analysis/c021_*, results/c021_*, tests/c021_*) and commit messages keep "C021" so the
rules-first record is unchanged.
**Date:** 2026-12-08. **Rules:** docs/PREREGISTRATION_C021.md (dd0f257), Amendment 1 (06895e2). Year 1 only; Year 2
was spent by C-020 and is not touched. Year 1 helped develop D11 to D15, so R1 to R4 are consistency checks of the
general engine, not independent evidence. An independent sealed holdout is still needed (open decision).

**Upgrade 2 (Equation 4).** `Operation.arrival_scv` replaces the hardcoded Ca,1 = 1; `pipeline/arrivals.py`
measures it from timestamps (same-day gaps, tick jitter, time-rescaled by the rate curve).
- A1 FAILED as pre-registered: the month x weekday x hour rate curve, fitted to the same arrivals, absorbed part of
  their randomness (estimates 4% to 9% low, intervals missed). Diagnosed on development seeds; Amendment 1 uses a
  month x hour curve times a weekday level. Held-out H1 (6 fresh sets, with and without weekday effects) passed
  6/6 within -5.2% to +0.9%. The interval is sampling-only; method error about -3% is reported beside it.
- B1 to B4 passed: default 1.0 reproduces every earlier number; Equation 4 receives the measured value; guardrail
  refuses arrival_scv together with the C-017 batch index; model vs an independent GI/G/c simulator within the
  stated Kingman tolerance.
- **Year 1 (A3): Ca,1^2 = 1.39 (90% sampling interval 1.22 to 1.66).** Naive all-gap SCV is 58.9 and raw same-day
  SCV is 1.62; neither should be used. The excess over 1 is mostly day-to-day swings beyond the month pattern.

**Upgrade 1 (Equation 8).** `model/demand.py`: Normal (Equation 8 as written), CompoundNB, Empirical (refuses below
10/(1-CR) periods), GammaFit; same critical ratio, G as an exact sum. `Product.demand`; None keeps the old result.
D1 to D4 passed (exact agreement with newsvendor_normal and compound.py).
- **R1 PASSED:** on 79,824 Year-1 product-weeks (38 weeks from 2010-03-08), the selection rule's realized cost was
  20.5% below Equation 8 at the same critical ratio (GBP 552,621 vs 694,879 a year).
- **R2 PASSED:** realized coverage 97.7% vs 99.3% predicted (-1.7 points). Sep to Nov (R3, reported): -2.2 points.
- Equation 8 itself promised 99.4% and delivered 94.0% (92.0% in Sep to Nov): the bell curve overpromises by
  5.4 points, worst at peak. That is the mechanism behind its higher cost.
- Price of the win: the rule carries about 68% more stock at cost (GBP 782k vs 467k on hand per week). Holding cost
  is in the comparison; warehouse space and cash limits are not.
- Empirical never qualified (needs about 1,400 weeks at CR 0.993). Families used: compound 69,537, gamma 10,287.
- **R4 bulk (reported):** on 26,277 product-weeks with a threshold, bulk lines are 19.4% of units. Splitting them
  off cost GBP 64k a year if big customers give notice vs 205k keeping them, but 329k without notice. The
  "with notice" figure prices special orders at zero, so it is an upper bound on the value of notice. Decision
  rule: keep (notice unconfirmed). The pre-registered "median share of sd from bulk lines" came out 0 because most
  12-week windows hold no bulk line; it is uninformative as a median and is reported as such.

---

## C-022 — Two bugs fixed: nan ranges near capacity, and an estimator crash
**Date:** 2026-12-08
**Bug 1 (model/uncertainty.py):** when some draws pushed a station past capacity, the 90% range's upper
end came out as nan instead of "unbounded": np.quantile interpolates, and between two infinite draws that is
inf - inf. Found while sizing the visit kit (30 jobs per station: 28% of draws unstable, every upper end nan).
**Fix:** a percentile that touches an unbounded draw is reported as unbounded; finite cases are unchanged
(the C-011/C-012 checks still pass). **Did it affect past results?** No: results/coverage.json and
coverage2.json contain no nan, so no coverage test hit this case. The portal pages already printed
"unbounded" for inf; with nan they printed "nan".
**Bug 2 (pipeline/estimate.py):** a station whose orders all share one arrival time (one wave), all-zero
work times or a single timed job made the estimator return None and crashed the portal's Data pipeline page.
**Fix:** the estimator raises ModelError naming the station and the reason; the page shows it. Nothing is
estimated silently.
**Checks:** 3 new suite checks (149/149). Visit self-test now includes a case with a clear bottleneck so V3
is exercised. Removed a dead loop in analysis/is3_pipeline.py (no behavior change). Stale check counts in the
README and site updated; the site's verification and changelog data re-exported.

---

## C-021 — The inventory saving reported as a range across lost-sales shares (reporting only)
**Date:** 2026-12-08
**Why:** the 816,632 headline assumes every short unit is a lost sale, and the realized saving has been
about half the promise. docs/is3/SAVING_REPORT.md; spec written first in docs/is3/SAVING_REPORT_SPEC.md.
**What changed:** how the saving is reported. No equation, estimator or rule changed. Year 2 had already
been scored (C-020), so year-2 figures here are a descriptive re-score, not a test.
**Results (realized, year 2; GBP a year):** 4,260 at 10% lost, 32,152 at 25%, 135,688 at 50%, 401,589 at
100%. Realized over promised: 0.10, 0.22, 0.36, 0.46 (year 1: 0.12, 0.28, 0.41, 0.51).
**Findings:**
1. The 2x over-promise holds only at 100% lost; at 25% the realized saving is about a fifth of the promise.
2. The holding side is predicted almost exactly; the whole gap is the shortage side. Year 1: the new rule
   ran short about 13x more units than predicted (C-020's mechanism). Year 2: one third is that, two thirds
   is the model expecting the old rule to run short 1.6x more than it did. Not yet diagnosed.
3. At 10% lost the realized inventory saving (4,260) falls below re-slotting (15,205): the ranking depends
   on the lost share being above some value between 10% and 25%.
4. 942 of 3,367 products are worse off under the new rule at 100% lost; the top 1% deliver 20% of the saving.
**Next (written, not run):** D16 and a forecast-bias diagnostic, tested only on data not yet used.

---

## C-020 — Year-2 backtest on the case company: 7 of 7 passed (IS3)
**Date:** 2026-12-04
**What was run:** the pre-registered Stage C backtest (rules e3fde07, B7 clarified e7abb0b), once, after
Jacob lifted the seal (ca8d6ad). docs/is3/BACKTEST_RESULTS.md.
**Results:** stock coverage 98.7% vs 99.3% predicted; realized cost -50.1% vs the old rule; saving
401,589 a year (49% of the year-1 promise); LightGBM 4.8% cheaper than the best simple forecast; busy
months and busy hours repeated; the decision ranking and the pick-to-light flip point held.
**Finding:** the model's money estimate is about 2x the realized saving on both years (51%, 49%). Mechanism
to investigate with new data: expected costs are computed under the model's own predictive distribution,
which is tighter than reality (coverage short by 0.6 to 1.5 points at a 99.3% target, where each missed
point carries most of the cost). No change made; the bias is reported with every money figure.
**Script note:** B5's code included a partial 13th month (Spearman 0.71); on the rule's 12 months it is 0.78.

---

## C-019 — The station after a wave station: pass on long-run dispersion, blend by load
**Date:** 2026-12-04
**Triggered by:** C-018 finding 1 (C-017 propagated a waiting-matched SCV that divides by Erlang C and
exploded for idle big crews: +114% to +65,377% on 4 sealed companies).
**Mechanism (model/batch.py after_wave_wq, model/opsmodel.py arrival_variability):**
(1) the wave station's own wait is unchanged (C-017); (2) what is passed down is the stream's long-run
dispersion I (a stable station sends on as many orders as it receives, so long-run count variance is
preserved); (3) the next station blends two mechanisms in log space with the linking equation's own weights,
Wq = W_smoothed^(rho_w^2) x W_intact^(1 - rho_w^2), where W_smoothed is E2 with the linking equation applied
to I and W_intact is the C-017 crew formula with the same I. No fitted constant.
**Chosen on** a 72-line development grid (results/c019_dev.json; candidates A to D written first, E added
after seeing them, at the development stage): next-station median error 101% -> 8.7%, total time 53% -> 3.8%.
**Pre-registered (066c25b), run once:**
- Held-out grid, 144 new lines (results/c019_heldout.json): **4 of 5.** H1 worst next-station
  overprediction +143% (limit +150%; the C-017 rule's worst was +94 million %): PASS. H2 next-station median
  11.3%: PASS. H3a total time median 3.4%: PASS. H3b total time 90th percentile 8.8%: PASS. H4 beats the
  C-017 rule at the next station in 73% of lines (rule >= 90%): **FAIL.**
- Stress replication, 40 new companies S100-S119, L100-L119 (results/stress_replication.json): **4 of 4.**
  S1 near-best 35 of 40 (87.5%); S2 vs rule of thumb 35 vs 11, discordant 25 vs 1, p = 8.0e-7; S3 wave
  companies improved 18 of 18 (median time error 36.9% -> 13.1%); S4 35 vs 31. Worst overprediction +8%.
**Why H4 failed (after the results):** by wave-station load the new rule wins 36/36 lines at 0.2, 36/36 at
0.45, 29/36 at 0.75 and 4/36 at 0.9. At 0.9 it overpredicts by a median +40%: the 19% weight on "intact"
(itself +286% there) is too much, because a busy station smooths waves faster than rho^2 implies (B alone was
+11%). The weight's shape is the next thing to derive; it was not tuned on this grid.
**Decision:** C-019 stays the default. It removes the catastrophic failure (no prediction above +143% vs
+94,000,000%) and passed every other rule, but at very busy wave stations the next station runs about 40%
high; this is stated wherever C-019 is shown. Jacob's call whether to keep this default for the paper.
**Descriptive re-score of the C-018 set (results/stress_sealed_rescored.json; not a test, results known):**
worst total-time overprediction +3% (was +65,377%); wave companies median error 41% -> 29%, better than M0
in 15 of 15; near-best 32 of 40 (C-017 alone 33: in one company the blow-up had pushed toward the right
plan by accident).

---

## C-018 — Stress benchmark: 40 sealed companies that break the model's assumptions
**Date:** 2026-12-04
**Triggered by:** the IS2 benchmark's honest limit (C-010): its companies followed the model's own
assumptions. Pre-registered in docs/PREREGISTRATION_STRESS.md (commit 53a6c13), run once
(results/stress_sealed.json, 6.1 minutes). Truth from simulation/stress.py (waves, rush hours, lognormal
work, absences); the model saw only a 30,000-order history through the real pipeline. No model change.
**Result: 3 of 4 rules passed.**
- S1 refined model (M1) near-best in 33 of 40 (82.5%, rule >= 80%): PASS, narrowly.
- S2 M1 vs rule of thumb, McNemar exact: 33 vs 13, discordant 20 vs 0, p = 1.9e-6: PASS.
- S3 wave companies where M1's time error beats the old model (M0): 11 of 15 (73%, rule >= 75%): FAIL.
- S4 M1 decisions no worse than M0: 33 vs 30: PASS.
**By violation (median time error M0 -> M1; near-best M0 / M1 / rule):** random arrivals 1.6% -> 1.6%
(11/11/7 of 11); rush hours 18.6% -> 18.6% (11/10/4 of 14); lognormal work 23.8% -> 18.6% (18/18/6 of 22);
waves 48.4% -> 41.0% (8/12/2 of 15); absences 47.9% -> 45.1% (10/12/2 of 17); no absences 9.7% -> 6.3%
(20/21/11 of 23).
**Findings (after the results; none of these changed the sealed numbers):**
1. *C-017 blows up when the wave station is a big, nearly idle crew.* In 4 companies (S48, S50, L45, L50)
   M1 overpredicted total time by +114% to +65,377%. Mechanism: the effective arrival SCV
   2Wq/[C/(c mu - lambda)] - c_s^2 divides by the Erlang C probability C, which is tiny for an idle big
   crew, so it explodes; at low utilization the linking equation passes almost all of it to the next
   station. The decisions survived in all 4 (the overprediction pushed toward fixing station 2, which
   was in fact the problem), but the numbers are absurd. The C-017 held-out grid had wave stations at
   utilization 0.68 or higher and so never tested this case: a gap in that test's design. Fix: C-019.
2. *Absences are the largest unmodeled effect.* 17 companies; median time error near 47% for both
   versions, near-best 12 of 17. The order table does not record who was present, so the model sees full
   crews. Days with a missing worker run far busier than average (waits are convex in load).
   Candidate fix: measure present workers per day from overlapping start and finish times (a future entry).
3. *Where nothing is broken the model is still exact:* random-arrival companies 1.6% median error,
   11 of 11 near-best. On waves without absences C-017 cut the median error from 23.6% to 7.9%.

---

## C-017 — Batch (wave) arrivals: exact one-worker formula, crew approximation, lines
**Date:** 2026-12-04
**Triggered by:** C-013 (the IS2 warehouse created 32,634 orders in 768 distinct minutes, up to 594 at
once) and C-015 finding (small Olist sellers' handling times follow routines, not congestion). The model
assumed one-at-a-time random arrivals.
**Mechanism (model/batch.py):** an order released in a batch waits for the work already in the system
(the batch as one super-job, Pollaczek-Khinchine) plus the orders ahead of it in its own batch, on average
(I - 1)/2 of them, where I = E[X^2]/E[X] is the batch index measured from timestamps. One worker, exact:
Wq = E[S]/(1 - rho) [rho(1 + c_s^2)/2 + (I - 1)/2]  (B1).
**Crews (approximation, labeled so):** geometric mean of two mechanism-based waits inside E2: b2,
exact at one worker (c_a^2 = 1 + (I-1)/rho), too low for big crews; b3, every batch meets a busy crew
(c_a^2 = 1 + (I-1)/C(c,a)), too high when workers idle. Chosen on an 81-case development grid
(results/c017_dev.json); ignoring batches was off by a median 69% there.
**Lines:** the batch station's effective arrival variability is carried down the line by the C-009
linking equation. New `Operation.arrival_batch_index` (default 1 = unchanged behavior; suite still 87/87
on the IS2 checks before the IS3 additions).
**Held-out test (pre-registered a9bb8a7, run once), 6 of 6 passed:**
- H1 one worker, 4 cases x 2,000,000 orders: all within +/-5% by TOST (largest difference 1.0%, largest p 0.0065).
- H2 crews of 4 to 8, 36 cases: median error 4.5%, 90th percentile 8.1%; better than ignoring batches in 100% of cases (ignoring: median 78%). b2 alone 20%, b3 alone 15%.
- H3 8 three-station lines: total time median error 4.9% (ignoring batches: 54%); downstream station waits 19.4% (limit 20%).
**Run note:** the first run crashed in a reporting line (abs() of a list) after H1; all seeds are fixed, so
the corrected script reproduced the identical simulations. No rule or case changed.
**Findings (after the results):** the station right after a wave station is the weak point (errors up to
+103% when the wave station is lightly loaded): the linking equation passes on too much of the batch
variability. Total time stays accurate because the first station dominates. Candidate fix: a departure
formula for batch-fed crews. Needs its own derivation and test.

## C-016 — D13 to D15: cost-based target, full-history sizes, extra spread (Stage B2)
**Date:** 2026-12-04
**Change:** `model/compound.py`: critical_ratio (D13), pmf_nb_fft with an independent Panjer (a, b)
recursion check (D15); `analysis/is3_pipeline.py` uses full-history sizes (D14). Suite 119/119.
**Test (pre-registered 3636893, run once), fresh lookalike company (seed 20261205): 2 of 3.**
L1 coverage 97.4% vs predicted 99.4% (-1.97 points, pass). L3 value of the full fix: model 51,526 vs
truth 55,447 (-7%, same sign, pass; the Stage B sign error is gone). **L2 FAIL:** true cost 2.03x the
oracle (Stage B pipeline: 7.7x on the other company; old rule 5.2x here).
**Each fix's share (fresh company, true cost vs oracle):** old rule 5.17x, D13 3.02x, +D14 2.26x,
+D15 2.03x. The same order held on the seen company.
**Real company, year 1 (reported, not gated):** realized cost 595,312 (old rule) -> 352,967 (all
fixes), -41%; coverage 97.9% vs predicted 99.3%.
**Remaining mechanism:** the predictive distribution treats the forecast rate as known. The oracle knows
the true weekly rate; forecasting it from data leaves irreducible error at a 99.3% target, where each
missed point is expensive. Stated as a limit, not tuned further on rehearsal data.

## C-015 — Stage B results: Olist queue test, forecast selection, PSA, lookalike rehearsal (failed)
**Date:** 2026-12-04
**What was run:** Stage B tests (pre-registered 9884d49), each once. docs/is3/STAGE_B_RESULTS.md.
**T1 Olist (161 small sellers), 2 of 3, and the third is technical only.** Handling time rises in a
seller's busier weeks (O1, 70% of sellers, p = 2e-10), but the rise is steepest at low volume and
flattens (O2 fail), the opposite of a congested queue. O3 "passed" only because the fitted queues sit at
2% utilization, so the queue curve collapsed into the constant baseline (ratio 0.9996). Treated as no
evidence for the queue. **Finding:** small sellers' handling time (median 45 hours) is set by routines
such as daily pickups (batch service), not by congestion. Same mechanism as the IS2 warehouse waves.
**T2 forecasting, selection rule applied:** LightGBM (F2) total cost 3.5% below the best simple method
(clears the 2% bar; wins in all 9 cost scenarios); the level-adjusted D12 (F1) beat the window mean by
4.6%. F2 selected. Shortages were 97% of cost at the 0.90 target.
**T3a PSA, 2 of 3:** year mean wait within 4.2% (pass); one steady rate misses by -93% (PSA better,
pass); only 8 of 12 months within 15% (fail; PSA over-predicts quiet months by up to 38%, a few seconds
in absolute terms, because short peaks don't reach steady state).
**T3b lookalike rehearsal, 0 of 3 (FAILED):** coverage 82.3% at 0.90; true cost 7.7x the oracle; the
model said switching to E3c saves 6,519 and the truth was a 93,896 loss.
**Mechanisms (diagnosed after the results):**
1. Fixed 0.90 target: with holding at 25% a year and a 40% margin the critical ratio is 0.993. A fixed
   90% target under-stocks; the over-stocking normal rule then looks better in money. The model's own
   newsvendor rule (D5) was not used by the test pipeline.
2. Size tail from 12 weeks: rare large lines are missing from short windows (also C-014 finding 1).
3. Line counts vary more than Poisson week to week (estimated rate plus real overdispersion).
**Next (D13 to D15), each derived first and tested on a fresh lookalike with a new seed, then gated on
year 2:** D13 target = critical ratio; D14 sizes from the product's full history before the week, rate
from the recent window; D15 negative-binomial line counts when weekly line counts are overdispersed.

## C-014 — E3c: compound-Poisson demand (D11), the fix for skewed demand
**Date:** 2026-12-04
**Triggered by:** C-013 finding 1 (80% target overstocked at 86.3% on the IS2 warehouse) and the
IS3 year-1 audit of the case company: orders arrive close to independently (within-hour dispersion
1.22) while order-line sizes have a long tail (median 4, 99th percentile 120, top 1% of lines carry
32% of units).
**Mechanism:** one week's demand is a sum of a Poisson number of order lines with sizes drawn from
the product's own size history (compound Poisson). A bell curve with the same mean and spread puts
low targets too high and high targets too low.
**Change:** new E3c (`model/compound.py`): exact pmf by the Panjer recursion (D11, from the
probability generating function) and independently by FFT; order-up-to level = smallest whole S
with P(D <= S) >= tau. E3 (normal) is unchanged and kept for comparison.
**Verification:** 19 new suite checks (Poisson and negative-binomial special cases exact; Panjer vs
FFT to 1e-16; exact mean and variance; 400,000 simulated weeks; brute-force newsvendor): 106/106.
A bug was caught by these checks before any data was touched: the recursion's lower summation bound
was wrong, so the pmf summed to 0.94; the FFT disagreed and the bound was fixed.
**Real-data test (pre-registered 4de1356, run once):** case company, year 1, rolling 12-week
origin, 54,238 product-weeks in Mar to Aug 2010. **6 of 6 passed.** Realized coverage 82.1% / 89.2% /
93.3% at 80% / 90% / 95% targets; lumpy products 90.0% at 90%. The normal rule repeated the IS2
failure on a different company (86.5% at the 80% target) while holding 54% more stock than E3c.
**Findings (after the results, not used to change anything):**
1. E3c's shortfall against its own prediction grows with the target (-0.1, -1.8, -2.3 points), so the
   rare very large orders are under-represented in a 12-week window. Candidate fix: pool the size
   tail across products or use a longer window for sizes than for the line rate. Needs new data.
2. Sep to Nov, reported not gated: coverage drops to 71% / 82% / 88%, as written down beforehand.
   The pre-Christmas ramp breaks any fixed-rate window. Next: arrival rates that change through the
   year (Step 2c).
3. Removing stockout-looking weeks changed coverage by at most 0.4 points, so censoring did not drive
   these results.

## C-013 — Real-data round 2: a real warehouse and a real factory
**Date:** 2026-11-19
**What was run:** pre-registered (319b60f) tests on the project's target
kinds of operation (docs/REAL2_REPORT.md).
**Results (run once):**
- Warehouse inventory, 140 products, 19 unseen weeks: 90% target →
  90.6% delivered (PASS); 95% → 92.9% (PASS); 80% → 86.3% (FAIL,
  overstocks).
- Factory job shop: correct bottleneck identified (PASS); workload per
  machine off by a median 36.9% (FAIL).
**Findings (exploratory diagnosis, after the results):**
1. Skewed demand: symmetric products hit 80.3% at the 80% target;
   right-skewed products (most) hit 88.5%. Next model change: a skewed
   demand distribution, to be tested on data not used here.
2. Right-censoring in the factory test: the data ends mid-route for
   orders that started in March (7.1 recorded steps vs 13.8). A test-
   design flaw: compare only completed work next time.
3. Wave arrivals: the warehouse creates orders in batches (32,634 orders
   in 768 distinct minutes, up to 594 at once; variance 85 to 288 times
   the mean per 15 minutes). The random-arrival assumption fails for
   wave-based distributors. Next model change: batch arrivals.
No model change was made in response; each fix needs fresh data to prove.

## C-012 — Ranges include the formula's own approximation error
**Date:** 2026-11-19
**Triggered by:** Coverage round 1 (C-011) FAILED on station waits: only
73.4% of 90% ranges contained the truth. Diagnosis: coverage was worst at
quiet stations (44% below 70% utilization), where estimation error is
tiny so ranges were narrow, while the formula's approximation error
(about 6%) remained; downstream stations (line-variability approximation
involved) covered 69%, first stations 90%.
**Change:** each simulated draw also multiplies each station's wait by a
log-normal factor whose spread is the formula's measured approximation
error: 5.5% at first stations, 11.5% downstream. Those two numbers were
measured ONLY on development companies (60 companies, 147 stations, true
inputs vs precise truth; `analysis/approx_error.py`); the formula is
unbiased there (mean log error about 0).
**Verification:** coverage round 2, pre-registered (40f264a) before its
first run, on 80 FRESH companies (indices 60 to 79): station waits 89.1%,
total time 88.8%, near-capacity stations 86.5%. All three PASS. The
suite checks that the approximation term alone reproduces the measured
spread. Suite 87/87.

## C-011 — Uncertainty ranges for every prediction
**Date:** 2026-11-19
**Triggered by:** C-010: near capacity, estimation error is amplified.
**Mechanism:** a station's predicted wait depends on (1 − utilization);
at 93% busy a 1% error in measured speed moves utilization by about 0.01
and the wait by about 15%.
**Change:** `model/uncertainty.py` re-runs the model over the sampling
error of each estimate (arrival rate: relative SE 1/√n; mean work time:
relative SE cv/√n) and reports a 90% range per station and for total
time; a draw past capacity counts as an unbounded wait. Stations whose
range exceeds ±25% are flagged "sensitive: collect more data".
**Verification:** ranges collapse onto the point with unlimited data and
narrow as data grows (suite). Coverage round 1, pre-registered (fea57d4)
on 80 fresh companies: total time PASS (85.0%), near-capacity PASS
(82.6%), station waits FAIL (73.4%) → C-012.

## C-010 — 160-company benchmark: results and findings
**Date:** 2026-11-19
**What was run:** the pre-registered benchmark (docs/PREREGISTRATION_
BENCHMARK.md, two amendments, all committed before the sealed runs):
two size bands (2 to 100 and 100 to 250 workers), development and
sealed sets, original and "hard decisions" generators; every company
goes through the full pipeline (history → gate → estimates → model →
best plan) and is graded against brute-force re-simulation of every
plan on the true operation.
**Sealed results (run once):**
| Set | Band S (2-100) | Band L (100-250) |
|---|---|---|
| Original | 7/7 | 7/7 |
| Hard decisions | 7/7 | 6/7 (P3 station waits 23.8% vs ≤ 15%) |
The model chose the exact best plan in 78 of 80 sealed companies and a
near-best plan in 80 of 80; a fixed rule of thumb was near-best in 31 of
80. Median total-time error 0.4% to 1.3%; promised vs delivered savings
2.6% to 7.3%.
**Findings:**
1. Estimation amplification near capacity: the hard L failure involved 4
   stations at 88% to 95% utilization; with true inputs their median
   error was 5.7%, with estimated inputs 23.8% → C-011.
2. Decisions are robust to station-level errors: errors largely cancel
   in before-vs-after comparisons.
3. Test-design lessons fixed by amendment before sealed runs: decisions
   were too predictable (hard set added); P3 undefined for big companies;
   one-run truth too noisy near capacity (truth now 4 × 200,000 orders).
4. Known model limit: a steady-work crew far down a line (L8 station 5,
   cv 0.33, 89% busy) is under-predicted by about 31% even with true
   inputs.
The model itself was not changed during the benchmark.

## C-009 — Arrival variability propagates down a serial line (QNA)
**Date:** 2026-11-19
**Triggered by:** The mock distributor (portal): with estimates within 1%
of the truth, predicted waits were right at the first station (−5%) but
24% and 43% too high at the second and third.
**Mechanism:** The model treated every station's arrivals as random
(Poisson). Inside a line, a station's arrivals are the previous
station's departures; a busy crew releases work at the pace of its own
(steadier) work times, so downstream arrivals are smoother than random
and lines are shorter. Whitt's QNA linking equation (Whitt, 1983) gives
the departure variability:
Cd² = 1 + (1 − ρ²)(Ca² − 1) + ρ²(Cs² − 1)/√c, and the wait factor
becomes (Ca² + Cs²)/2.
**Change:** `mmc()` takes `arrival_cv`; `evaluate()` propagates it
station by station for serial lines (`arrival_variability()`); other
network shapes keep random arrivals, a documented limit.
**Verification:**
- Exact limiting cases in the suite: Poisson in + exponential service
  gives Poisson out (Burke); an idle server passes arrivals through; a
  saturated one passes service through; arrival_cv = 1 changes nothing.
- Held-out check, pre-registered in `analysis/qna_heldout.py` and
  committed (acbc157, 17:04:53) before its first run: four new line
  configurations, 200,000 simulated orders each. Downstream-station
  wait error fell from 24.3% to 5.9% on average; all six judged
  stations within ±10% (rule: ±25%). Rule (a) PASS, rule (b) PASS.
  Includes a case where an erratic first station correctly RAISES the
  next station's predicted wait (error −22.6% → −0.9%).
- Development numbers on the mock configuration (not evidence, shown for
  transparency): packing 24% → 8%, loading 43% → 16%.
Suite now 84/84.

## C-008 — First real-data blind test FAILED (1/6); diagnosis and lessons
**Date:** 2026-11-17
**Triggered by:** Holdout run of the pre-registered Anonymous Bank test
(docs/REAL_DATA_VALIDATION.md), frozen choice V3 Erlang A + C3.
**Result, as recorded:** predicted waits about 2x too high (median ratio
1.96, aggregate +121%), predicted abandonment 29% vs 15% observed, rank
correlation across hours 0.24 (needed 0.70). Coverage passed (97%). The
forecast version (C4, staffing from prior weeks) failed the same way.
This result is not tuned away: the July to December half is no longer
blind and will never again be used as a blind test.
**Diagnosis (exploratory, calibration half):**
1. The bias was visible before the holdout (calibration median ratio
   1.74). The model-selection score measured the size of errors only, so
   it could not see their direction. Lesson: the selection score must
   penalize what the scorecard penalizes (bias as well as scatter).
2. Rounding effective agents is not the cause (interpolating between
   neighboring crew sizes gives 1.73).
3. Leading hypothesis, mechanism-based: C3 counts busy agents during
   the moments a line exists, and lines form precisely when fewer agents
   are free. It therefore samples the worst moments of the hour and
   understates the hour's average capacity, making every prediction
   pessimistic. This is testable and is the first item for round 2.
**Status of the model:** the equations remain exactly verified against
simulation (76/76). What failed on real data is the measurement of
effective capacity from records, which the equations take as given.
**Round 2 plan:** pre-register a capacity estimator free of the
selection effect, with a selection score that matches the scorecard,
and a genuinely unseen blind set (a different real system: the Syosset
distributor's stopwatch sample, or a second public dataset).

## C-007 — Headcount is not capacity (real-data finding)
**Date:** 2026-11-17
**Triggered by:** Calibration phase of the bank test: every model variant
was off by a typical factor of about 18 using agent headcount.
**Mechanism:** Agents counted as on duty were available for inbound
calls only about 38% of the time (after-call work outside the recorded
service time, outbound work, breaks, skill restrictions). With headcount
as capacity, the model sees 47% utilization and predicts sub-second
waits; callers actually waited 49 s and 12% hung up.
**Change:** Effective-agent estimators added to the analysis (C3: busy
agents while a line exists; C4: the same from the prior four weeks,
usable as a staffing plan). Pre-registered as Amendment 1 and committed
before any holdout scoring. Error fell from a factor of about 18 to
about 2 on the calibration half.
**Implication for the project's thesis:** for a small operation, the
input most likely to be wrong is effective capacity, and the model
must measure it rather than accept a headcount.

## C-006 — Erlang A: customers who give up (abandonment)
**Date:** 2026-11-17
**Triggered by:** Real call-center data: 15.3% of queued callers hang
up, and in effective-capacity terms many hours are overloaded, which
Erlang C cannot describe at all (it refuses about 70% of hours).
**Change:** model/opsmodel.py `erlang_a()`: M/M/c+M birth-death chain
with abandonment rate θ, summed exactly until the tail is below 1e-16;
outputs by Little's law (Wq = Lq/λ, P(abandon) = θLq/λ). θ is estimated
from data by the censored-exponential MLE (abandonments / total waiting
time).
**Verification:** θ → 0 reproduces Erlang C to 6e-9; θ = μ reproduces
the Poisson identity to 1e-12; busy servers equal throughput/μ exactly;
three scenarios (one overloaded) pass TOST equivalence against an
independent abandonment simulator on both waiting time and abandonment
probability. Suite now 76/76.

## C-005 — Validation standard set: TOST equivalence testing
**Date:** 2026-11-13
**Triggered by:** Independent Study 2 step 1 (the formal stats study,
docs/STATS_STUDY.md).
**Mechanism:** A plain t-test has the wrong shape for validation:
"no significant difference" is easiest to obtain with the weakest
evidence. TOST reverses the burden of proof: H0 is "difference at least
the margin", so a small p-value is positive evidence of closeness.
**Change:** Every exact-formula-vs-simulation comparison is judged by
TOST at a pre-registered ±5% relative margin, alpha 0.05, on batch
means (df = 19). Approximations are excluded from equivalence claims and
held to labeled tolerances. The statistical machinery itself is
validated first (Layer 0 of the report).
**Verification:** TOST agrees with its independent CI formulation in
400/400 random cases and fires at ≈5% when the true difference sits on
the margin. First application immediately exercised the power rule: two
high-utilization cases had point differences under 0.4% but CIs too
wide to prove ±5%; resolved by raising those runs to 2.5M and 1.6M
customers, never by widening the margin.

## C-004 — Kingman correction wired into the model as the default
**Date:** 2026-11-13
**Triggered by:** C-001's validated finding.
**Mechanism:** Waiting time scales with service-time variability;
exponential (cv = 1) is only the special case.
**Change:** Station carries a measured service_cv (from
pipeline/estimate.py); mmc() applies the factor (1 + Cs²)/2 to Wq.
At one server this is EXACT (it is the Pollaczek-Khinchine formula for
M/G/1); at several servers it is the Allen-Cunneen/Kingman
approximation and is labeled as such everywhere.
**Verification:** cv = 1 reduces to plain M/M/c to machine precision;
M/G/1 at cv 0.5 and 1.5 passes TOST equivalence against simulation
(exact theory); M/G/3 at cv 0.5 and 1.4 sits within the 12% stated
approximation tolerance. 65/65 checks pass end to end after the change.

## C-001 — Kingman variability correction for non-exponential service
**Date:** 2026-11-13
**Triggered by:** Layer 3 assumption-breaking run (tests/run_verification.py):
with service-time cv = 0.5 at a 3-worker station (λ=10/hr, μ=4/hr), raw
M/M/c predicted Wq = 0.3511 h while the independent simulation measured
0.2291 ± CI h, a 35% overstatement.
**Mechanism:** M/M/c assumes exponential service (cv = 1). Real picking
and packing are steadier. Kingman's approximation scales queueing delay
by (Ca² + Cs²)/2, which equals 0.625 at cv = 0.5.
**Change:** When estimated service cv differs materially from 1, waiting
time predictions carry the Kingman factor (Ca² + Cs²)/2 applied to Wq.
The estimation pipeline therefore measures cv per station
(pipeline/estimate.py) so the correction is driven by data, not by choice.
**Verification:** Corrected prediction 0.2195 h vs. simulation
0.2291 h (4.4% apart, inside tolerance; raw model was 35% off).
Recorded in docs/VERIFICATION_REPORT.md, Layer 3.
**Status:** superseded by C-004, which wired the correction into the
model as the default and re-verified end to end.

## C-002 — Timestamp granularity bias in service-rate estimation
**Date:** 2026-11-13
**Triggered by:** First run of pipeline/scale_test.py: service rates
estimated 4.3–9.0% high, worst at the fastest station.
**Mechanism:** Timestamps truncated to whole seconds shave an average
0.5 s off every service time. At a 6-second mean service time that is an
8–9% understatement of duration, hence an overstatement of rate. This is
not only a test artifact: any real export with second-granularity
timestamps biases short service times the same way.
**Change:** Synthetic data generated at millisecond precision; the
validation gate's findings now include a granularity note. Policy for
real data: if an export's timestamps are second-granularity and mean
service time is under ~60 s, estimate service times from a stopwatch
sample instead, or add the expected rounding correction.
**Verification:** Recovery error fell from 9.0% worst to 0.12% worst.

## C-003 — Demand ground truth: gamma, not clipped normal
**Date:** 2026-11-13
**Triggered by:** scale_test demand recovery missing by 18% on high-cv SKUs.
**Mechanism:** Clipping a normal at zero changes its mean and sd, so the
pre-clip parameters are the wrong ground truth to test recovery against.
**Change:** Synthetic demand is gamma(mean, cv): nonnegative by
construction, generated moments are the true moments. Estimator
correctness is additionally tested against realized sample moments via
an independent engine (DuckDB vs. pandas, agreement 1.4e-15), separating
"is the estimator right" from "how big is one year's sampling error"
(answer: up to ~15% on the sd of a volatile SKU, which is itself an
input to sensitivity sweeps).
