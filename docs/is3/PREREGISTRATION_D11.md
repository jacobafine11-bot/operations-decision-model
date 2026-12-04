# Pre-registration: D11 (compound demand stock rule) on the case company, year 1

**Written and committed before the compound rule or the normal rule was run on any product of
the case company.** Exploration of this data so far: the year-1 audit (docs/is3/YEAR1_AUDIT.md),
which looked at company-wide totals (orders by month, hour and weekday), the overall order-size
distribution, demand classes, and stockout-like gaps. No stock level has been computed for any
product, and no product-week has been scored.

Year 2 is not used here. This is a test inside year 1, on weeks that come after the weeks each
stock level is built from.

## Why this test

The IS2 real-warehouse test failed at the 80% target because demand was skewed (86.3% realized).
The year-1 audit shows this company's order lines have a long tail: the median line is 4 units and
the top 1% of lines carry 32% of units. D11 replaces the bell curve with the exact distribution of
"a Poisson number of order lines, each with a size drawn from the product's own history". The
question is whether that fixes the stock level on real data that the rule never saw.

## Data

- Kept sales lines from year 1 (fate `kept`), product codes uppercased (rule N1).
- Weeks run Monday to Sunday. Only full weeks: the weeks starting 7 Dec 2009 to 22 Nov 2010.
- **Closed weeks** are dropped before anything else: a week whose company-wide number of invoices is
  below 25% of the median week (for example, Christmas closure). They are neither calibration nor
  test weeks.
- A product's demand in a week = the sum of its kept line quantities that week (0 if none).

## Rolling origin

For each test week t and each product, the stock level is built only from the **12 open weeks
before t** (the window). It is then compared with that product's demand in week t. Nothing from
week t or later is used to build the level.

**A product-week is scored** if, in its window, the product had at least 6 order lines and sales in
at least 4 different weeks.

**Gated test weeks:** weeks starting 1 Mar 2010 to 30 Aug 2010 (monthly orders were flat in this
period, 1,402 to 1,647 a month). **Reported, not gated:** weeks starting 6 Sep 2010 to 22 Nov 2010.
Demand ramps up about 2x before Christmas there, and every rule built from a 12-week window is
expected to fall short until arrival rates that change through the year are added (Step 2c).
This expectation is written down now so it cannot be used later as an excuse for a gated failure.

## Rules compared (all from the same window)

| Rule | Order-up-to level S for target tau |
|---|---|
| **E3c compound (D11, the fix)** | lam = order lines in window / 12; f = sizes of those lines; S = smallest integer with P(D <= S) >= tau, computed exactly (`model/compound.py`) |
| E3 normal (current model) | S = ceil(mean + z(tau) x sd) of the 12 weekly totals, zeros included (sd with n - 1) |
| Empirical baseline | S = the 12 weekly totals' own tau-quantile (lower value, `inverted_cdf`) |

Targets tau = 0.80, 0.90, 0.95.

## Outcome

**Realized coverage** = share of scored product-weeks whose demand is at or below S.
**Predicted coverage (E3c only)** = average over the same product-weeks of the exact P(D <= S).
Because S is a whole number, it usually overshoots tau a little, so this is the fair benchmark for
how well the compound rule describes reality.

## Pass criteria (gated weeks only)

| ID | Criterion | Pass if |
|---|---|---|
| D11-1 | E3c realized coverage, tau = 0.80 | 75% to 85% |
| D11-2 | E3c realized coverage, tau = 0.90 | 85% to 95% |
| D11-3 | E3c realized coverage, tau = 0.95 | 90% to 99% |
| D11-4 | E3c calibration at tau = 0.90: realized minus predicted | within ±3 percentage points |
| D11-5 | E3c beats E3 normal: total of absolute misses from target over the three taus | E3c's total is smaller |
| D11-6 | Lumpy products only (Syntetos-Boylan "lumpy" in their window), tau = 0.90 | 85% to 95% |

The bands for D11-1 to D11-3 are the IS2 bands (R-A1 to R-A3), unchanged.

## Reported, not gated

- The same numbers for the empirical baseline and E3 normal, and for the Sep to Nov weeks.
- **Stockout-censoring sensitivity:** the outcome is measured on sales, and a stockout makes sales
  look low, which can flatter every rule. The same scores are reported after dropping product-weeks
  that look like stockouts: zero sales in the test week and the week after, for a product that sold
  in at least 80% of its window weeks.
- A 95% cluster-bootstrap interval (resampling products, 2,000 draws, seed 20261204) for each
  realized coverage, because weeks of the same product are not independent.
- Holding needed: average S across scored product-weeks for each rule (a rule can buy coverage by
  holding more stock, so coverage alone is not the whole story).

## What happens next

The test is run once, by `analysis/is3_d11_test.py`, written after this file is committed. Results
go to `results/is3_d11_test.json` and `docs/is3/D11_RESULTS.md`. A failure is recorded as a failure,
with its mechanism, in the changelog, the same way as in IS2. Any change to the rule after seeing
these results needs new test weeks it has not seen; for this company those would be year 2, which
stays sealed until the go/no-go gate.
