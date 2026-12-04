# Pre-registration: IS3 Stage B (all remaining development tests before the year-2 backtest)

**Written and committed before any of the tests below was coded or run.** Exploration so far:
- Case company: the year-1 audit, and the D11 test (results in D11_RESULTS.md, including the Sep to
  Nov weeks, which were reported there). Because Sep to Nov 2010 has been seen, nothing below is
  *gated* on case-company year-1 data. The gated test of the forecasting and time-varying fixes on
  this company is the year-2 backtest (Stage C), whose rules are committed before year 2 is opened.
- Olist: file layout, row counts, status counts, date span (Sep 2016 to Oct 2018), orders per month,
  share of single-seller orders (98.7%), and the number of sellers with at least 100 orders (205).
  No handling time has been computed for any seller or week.

There are four tests. T1 and T3 are gated. T2 is a selection rule written down in advance. T4 is the
practice round and is not gated.

---

## T1: Olist, does real handling time grow with volume the way a queue predicts? (gated)

**Data.** Olist public e-commerce dataset (github.com/olist/work-at-olist-data, MIT license): orders,
order items, sellers. Stored with SHA-256 hashes like the case company.

**Orders used.** Status `delivered`; approval time and carrier hand-off time both present; all items
from one seller. **Handling time H** = carrier hand-off minus approval, in hours. Orders with H <= 0 or
H > 1,440 hours (60 days) are treated as data errors, removed, and counted.

**Seller-weeks.** Weeks run Monday to Sunday, by approval time. For each seller-week: lam_w = orders
approved that week; H_w = their mean handling time. **Calibration:** weeks starting in 2017.
**Test:** weeks starting 1 Jan 2018 to 20 Aug 2018. **Sellers scored:** at least 100 orders in total,
and at least 10 active weeks (one or more orders) in calibration and 10 in test.

**Model.** A seller is a queue: orders wait for the seller's limited capacity. The time in a single
queue with capacity kappa orders a week grows like H(lam) = s / (1 - lam/kappa) (M/M/1 time in system;
s is the handling time with no queue). Per seller, fit s and kappa on calibration weeks by least
squares: kappa over 200 log-spaced values from 1.01 x (largest calibration lam_w) to 50 x that, and for
each kappa the best s in closed form. If a test week has lam_w >= 0.95 kappa, utilization is capped
at 0.95 (counted). **Baseline:** the seller's calibration mean H (no queueing effect). The queue curve
contains the baseline as kappa grows, so it can only beat the baseline on the test weeks by being right.

| ID | Criterion | Pass if |
|---|---|---|
| O1 | Direction: per-seller Spearman correlation of lam_w and H_w (all active weeks); one-sided Wilcoxon signed-rank test that the median is above 0 | p < 0.05 |
| O2 | Shape: weeks split into each seller's own volume terciles; pooled median of H_w / (seller's median H_w) per tercile | T3 > T1 and (T3 - T2) > (T2 - T1) (the rise gets steeper, as a queue predicts) |
| O3 | Prediction on test weeks: per-seller ratio of mean absolute error, queue curve / baseline | median ratio < 1 **and** the queue curve wins for at least 50% of sellers |

**Reported, not gated:** handling-time percentiles (10th, 50th, 90th), overall and per seller;
fitted utilization levels; how many test weeks hit the 0.95 cap. Note for interpretation: H counts
calendar hours including nights and weekends, so s includes waiting for the next pickup, not only work.

---

## T2: forecasting, simple vs level-adjusted vs machine learning, in dollars (selection rule)

**Data and weeks.** Case company year 1, kept sales, rule N1, the same open weeks and closed-week rule
as D11. Forecast weeks: weeks starting 1 Mar 2010 to 22 Nov 2010. Product-weeks scored: the D11
eligibility rule (12-week window with at least 6 order lines and sales in at least 4 weeks).

**Methods** (each forecasts a product's units next week using only earlier weeks):

| ID | Method |
|---|---|
| F0 | Window mean: mean of the last 12 open weeks (what D11 used) |
| F1 | **Level-adjusted (D12, rates that change through the year):** F0 x r_t, where r_t = (company-wide units per week over the last 4 open weeks) / (company-wide units per week over the 12-week window). The company total is far less noisy than one product, so it tracks the season's turn earlier |
| F2 | **Machine learning:** one LightGBM model across all products. Features: the product's last 4 weekly units, its 4- and 12-week means, order lines per week, mean and median line size, share of zero weeks in the window, mean price, company r_t, company units last week. Tweedie objective (variance power 1.3), 300 trees, learning rate 0.05, 31 leaves, at least 50 rows per leaf, seed 20261204. **No tuning.** Retrained every 4 weeks on every scored product-week whose actual demand was already known at that point. It forecasts only weeks with at least 8 weeks of training data |
| F3 | Last week's units (the naive forecast; used only to scale errors) |

**From forecast to stock.** Each forecast feeds the D11 compound rule by scaling the order-line rate:
lam' = lam_window x (forecast / window mean). Sizes still come from the window. Target tau = 0.90.

**Costs (assumed, so they are also swept).** Unit cost = 60% of price. Holding = 25% a year of unit cost,
charged per unit left at the end of a week. Shortage = the lost margin, 40% of price per unit short.
Sweep: holding 15% to 40% a year, margin 20% to 50%.

**Scores** on the product-weeks all methods could forecast: total cost (holding + shortage), realized
coverage at 0.90, weighted absolute percentage error (WAPE), and MASE (mean absolute error divided by
F3's).

**Selection rule (fixed now).** The method with the lowest total cost at the base costs is carried into
the year-2 backtest, provided its coverage is between 85% and 95%. **Machine learning stays in the model
only if F2's total cost is at least 2% below the better of F0 and F1.** If F2 does not clear that bar,
the simple method is the recommendation, and that is reported as a finding about small businesses.

---

## T3: rehearsals on a company with a known answer (gated)

### T3a: queue predictions when arrivals change through the day and the year

The case company's orders swing by hour (busiest around noon) and by month (2.6x from January to
November). The model's flow equations assume a steady rate. The standard fix is the **pointwise
stationary approximation (PSA)**: use the steady-state formula at each hour's own rate, then average.

**Truth.** An independent simulator (new code, sharing nothing with the model) runs a full year with
Poisson arrivals whose rate changes by month, weekday and hour, set to the case company's year-1 invoice
pattern. One picking crew, first come first served, service times gamma with mean 10 minutes and cv 0.8.
The crew size is set to the smallest that keeps the busiest hour's utilization at or below 0.85. 20
independent replications, seeds 1 to 20.

**Prediction.** PSA with the model's Kingman-corrected multi-server formula (E2, C-001) at each
(month, weekday, hour) rate, weighted by the orders arriving in that hour.

| ID | Criterion | Pass if |
|---|---|---|
| Q1 | Mean wait per order over the year, PSA vs simulation | within ±10% |
| Q2 | Mean wait per order by month (12 months) | at least 10 of 12 within ±15% |
| Q3 | Mean wait the old way (one steady rate for the whole year) vs simulation | reported; expected to miss by more than PSA. Passes if PSA's error is smaller |

**Reported, not gated:** the same with the busiest hour at 0.95 utilization, where PSA is known to
lag behind the true queue (Green & Kolesar, 1991).

### T3b: the inventory pipeline on a lookalike company

**Truth.** A made-up company with 400 products. Product p's true order lines per week =
base_p x season(t), where season(t) is the case company's year-1 weekly units pattern scaled to average 1,
and base_p is drawn to match the case company's spread of line rates. Each product's line sizes come
from a real case-company product's size history (chosen at random). 52 weeks, seed 20261204. Because
the true distribution of every product-week is known, the true expected cost of any stock level can be
computed exactly.

**Run.** The full pipeline exactly as on the real company: D11 compound rule fed by the T2-selected
forecast, rolling origin, the same eligibility rule, tau = 0.90, the same costs.

| ID | Criterion | Pass if |
|---|---|---|
| R1 | Realized coverage at tau = 0.90 on Mar to Nov weeks | 85% to 95% |
| R2 | True expected cost of the pipeline's stock levels vs the oracle (true distribution, true optimal level) | within 15% |
| R3 | Value of switching from the normal rule to the compound rule: model's estimate vs the truth | within ±25%, same sign |

---

## T4: practice backtest inside year 1 (not gated)

Build on weeks starting 7 Dec 2009 to 30 Aug 2010; test on weeks starting 6 Sep to 22 Nov 2010, using
the T2-selected forecast and the D11 rule at targets 0.80, 0.90 and 0.95. Also forecast monthly order
volume for Sep, Oct and Nov from the build weeks, with the F0 and F1 logic applied to the company total,
and compare with what happened. This is the dress rehearsal for the year-2 backtest. Settings may be
changed after it, as long as every change is written into the Stage C rules before year 2 is opened.

---

## Order of work and what happens after

T1 to T4 are run once each, in this order, by scripts written after this file is committed. Results go
to `results/is3_stage_b.json` and `docs/is3/STAGE_B_RESULTS.md`. A failure is recorded as a failure,
with its mechanism, in the changelog. Then Stage C: the case company's full model run (ranked changes,
service-time and cost sweeps) and the year-2 backtest rules, committed before year 2 is opened.
