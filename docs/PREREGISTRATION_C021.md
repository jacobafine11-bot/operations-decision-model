# Pre-registration C-021: measured outside-arrival variability (Upgrade 2) and skewed-demand stock rules (Upgrade 1)

**Written and committed before any new code is run on data.** Year 1 only. Year 2 was opened on 2026-12-04
(ca8d6ad) and its backtest is spent (C-020); nothing here touches it. Because Year 1 was already used to develop
the compound rule (D11, D13-D15), the Year 1 checks below are consistency checks of the general engine, not
independent evidence. Independent evidence needs a new sealed holdout (open decision, recorded in the changelog).

Practice this follows: ERP planners keep one-off large sales orders out of safety-stock demand when those orders
are known in advance (Oracle and NetSuite planning practice; Thomopoulos 2015, ch. 9, on filtering outliers);
real arrival streams are usually close to a nonhomogeneous Poisson process once the time-varying rate is
removed, and that rate variation is a different thing from over-dispersion (Kim and Whitt 2014; Brown et al. 2005).

## Part A. Upgrade 2: measure Ca,1² instead of assuming 1 (Equation 4)

### Measurement (`pipeline/arrivals.py: measure_arrival_scv`)
1. Gaps are taken only between consecutive arrivals on the same calendar day. Overnight and weekend gaps never enter.
2. Timestamps recorded to the minute get a uniform jitter inside their minute (fixed seed), so ties are neither
   zero gaps nor dropped.
3. Rate curve: lambda(month, weekday, hour) = arrivals in that cell / number of calendar days with that month and
   weekday. Each gap is rescaled to operational time by integrating that piecewise-constant rate exactly between
   the two arrival times. Ca,1² = SCV (variance / mean²) of the rescaled gaps.
4. 90% interval: 400 bootstrap resamples of whole days.
5. Also reported: raw same-day SCV (no rescaling) and naive SCV (all gaps). Only the rescaled value enters the
   model, and only alongside rates that follow the same calendar (regimes or hourly slots). Using the raw same-day
   value with time-varying rates would count the daily curve twice.

### Model changes
- `Operation.arrival_scv` (default 1.0) replaces the hardcoded 1 in `arrival_variability()`, in both the single-line
  and general-network branches. At 1.0 every existing result is unchanged.
- Guardrails: `arrival_scv <= 0` raises; `arrival_scv != 1` together with `arrival_batch_index > 1` raises (both
  describe outside clumping; C-017 would double it).

### Checks and pass rules
| ID | Check | Pass if |
|---|---|---|
| A1 | Synthetic recovery: gamma-renewal arrivals in operational time with SCV 0.5, 1.0, 2.0; a daily rate curve shaped like Year 1's; 6 open days a week; minute rounding; about 20,000 arrivals each | Each estimate within ±12% of the truth AND its 90% interval covers the truth (all 3) |
| A2 | Naive SCV (all gaps) on the SCV 1.0 synthetic set | at least 5 (confirms closures inflate the naive number) |
| A3 | Year 1 value, with interval | Reported, not gated |
| B1 | `arrival_scv = 1` gives identical numbers to the current code on the suite's operations | exact equality |
| B2 | Station 1 receives `arrival_cv = sqrt(arrival_scv)`; station 2 receives `departure_scv(arrival_scv, ...)` | exact equality |
| B3 | Guardrails above | raise |
| B4 | Model vs an independent GI/G/c simulator (`simulation/renewal.py`, no shared code): interarrival SCV 0.5 and 2, service cv 1, c in {1, 3}, rho in {0.70, 0.85}; 8 scenarios | relative error of Wq within ±15% in at least 6 of 8 and none beyond ±30% (labeled approximation, Kingman/Allen-Cunneen) |

## Part B. Upgrade 1: skewed-demand stock rule (Equation 8)

### Engine (`model/demand.py`)
Families sharing one interface, same critical ratio p/(p+h), S* = smallest S with F(S) >= p/(p+h), and
expected shortage G = sum_k (k - S)^+ P(D = k) (exact for any discrete distribution):
- `Normal(mean, sd)`: delegates to the existing `newsvendor_normal` (Equation 8 as written).
- `CompoundNB(lines_per_period, phi, size_pmf)`: delegates to `compound.pmf_nb_fft` (phi = 1 is compound Poisson).
- `Empirical(period_totals)`: refuses unless n >= 10 / (1 - CR).
- `GammaFit(mean, sd)`: gamma by moments, discretized on integers by P(D = k) = F(k + 0.5) - F(k - 0.5).
`Product` gains `demand: DemandModel | None`. None keeps the current normal behavior exactly.

### Selection rule (`choose_demand_model`), fixed now
1. At least 20 order lines in the product's history before the period: `CompoundNB` (size pmf from all earlier
   lines, line rate and phi = max(1, var/mean) from the last 12 periods' line counts).
2. Else, n periods >= 10 / (1 - CR): `Empirical`.
3. Else, at least 4 non-zero periods: `GammaFit`.
4. Else: refuse and flag ("too little history; set stock by judgment").

### Bulk-order flag
A line is bulk if its quantity exceeds T_p, the 99th percentile of that product's earlier line sizes, computed only
when the product has at least 100 earlier lines (otherwise nothing is flagged).
- Treatment K (keep): sizes include every line (current behavior).
- Treatment S (split): sizes from lines <= T_p; line rate scaled by the share of lines <= T_p; bulk lines are
  filled by special order and not stocked.
- S is scored two ways: with notice (bulk lines of the week are removed from the demand the stock must cover)
  and without notice (they still hit the stock).
- Decision rule, fixed now: recommend S only if S-with-notice is at least 5% cheaper than K AND the distributor
  confirms big customers give notice; otherwise K. The data cannot show notice, so the default is K.

### Year 1 rolling check (`analysis/c021_demand_y1.py`)
Same week frame and eligibility as `analysis/is3_decision.py`: weeks 2009-12-07 to 2010-11-22, weeks with fewer
than 25% of the median invoices dropped as closed, 12-week window, a product-week is eligible with at least 6
lines and 4 non-zero weeks in its window; scored weeks are window index >= 12. Costs: margin 40%, holding 25% a
year of unit cost (60% of price), h = 0.25 x 0.6 x price / 52, p = 0.4 x price. No forecast scaling (window
only), so this tests Equation 8 itself.

| ID | Check | Pass if |
|---|---|---|
| D1 | `Normal` equals `newsvendor_normal`; `CompoundNB` equals `compound.py` (S*, G, cost) | exact (1e-12) |
| D2 | `Empirical` S* and G equal direct computation from the sample; refuses below n | exact; raises |
| D3 | `GammaFit`: mean within 1%; G within 4 standard errors of 200,000 simulated periods | both |
| D4 | `evaluate()` with `demand=None` and with `Normal` identical to current; with `CompoundNB` equals its cost x cycles / hours | exact |
| R1 | Selection rule realized cost vs Equation 8 (normal) at the same critical ratio, same product-weeks | at least 10% lower |
| R2 | Selection rule realized coverage vs its own predicted coverage (mean of F(S*)) | within ±2.5 points |
| R3 | Same, Sep to Nov only | Reported, not gated |
| R4 | Bulk: cost of K, S-with-notice, S-without-notice; median share of a product's weekly sd that comes from flagged lines | Reported; decision rule above |

Whatever happens is recorded in docs/CHANGELOG.md as C-021. No rule above changes after results are seen; any
change becomes a dated amendment and is reported as such.

## Amendment 1 (2026-12-08, after A1 failed; written before the held-out run below)

**What failed.** A1 as pre-registered failed in all three cases: estimates 4% to 9% below the truth, and the 90%
intervals did not cover it. B1 to B4 passed.

**Mechanism (diagnosed on the same development seeds 11 to 13 only).** The rate curve is estimated from the same
arrivals it rescales. A month x weekday x hour cell holds about four days, so the fitted curve absorbs part of
the randomness and the rescaled gaps look steadier than they are. Pooling weekdays removes the bias when weekdays
are alike but overstates by up to 16% when they differ (tested with Monday 1.3x, Sunday 0.6x). A month x hour
curve times a weekday level factor (`cells="month_weekday_month"`) stayed within 4% in all six development cases,
with a residual bias of about -3%. The bootstrap interval holds the curve fixed, so it is too narrow to cover a
bias that size: it is a sampling-only interval.

**Amended method.** `cells="month_weekday_month"` becomes the default. The interval is reported as sampling-only;
the measured method error (about -3% on development data) is reported beside it. Materiality: a 3% error in
Ca,1^2 changes the Kingman factor (Ca^2 + Cs^2)/2 by about 1.5% when Cs^2 is near 1.

**Held-out test H1 (run once, after this commit).** Six fresh synthetic sets, seeds 21 to 26: true SCV 0.5, 1.0,
2.0, each without and with the weekday effect above. Pass if every estimate is within ±8% of the truth. Interval
coverage is reported, not gated.
