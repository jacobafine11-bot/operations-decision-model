# Pre-registration C-028: forecast error in the stock rule's spread (Fix A) and track-record calibration (Fix B)

**Written:** 2026-12-20, before the sealed seeds below were run. Committed to GitHub before any sealed result exists.

## Why
On the case company's year 2 the stock rule (v3) delivered 98.7% of product-weeks in stock against 99.3% promised,
and about a third of the year-2 saving gap was the new rule running short more than it predicted (SAVING_REPORT).
Diagnosis: v3 treats the LightGBM forecast as the true mean. Its spread covers week-to-week randomness around the
forecast but never the chance that the forecast is wrong, and its dispersion comes from the trailing 12-week window,
so it does not grow when the forecast ramps into the busy season. At a 99.3% target that thins the tail.

## Fixes
- **Fix A (v3A):** count dispersion phi + kappa · m instead of phi. kappa is the pooled squared relative error of the
  line-rate forecast over the trailing 26 finished weeks, net of the count noise already in phi:
  kappa = max(0, Σ[(n − m)^2 − phi m] / Σ m^2). A gamma-mixed rate with squared CV kappa gives exactly this
  variance, and kappa · m^2 grows with the forecast level, so the spread scales with the season.
  (Forecast-error-based safety stock is standard practice; Silver, Pyke and Thomas.)
- **Fix B (v3AB):** the target probability cr is replaced by q*, the cr-quantile of the randomized PIT values
  u = F(y − 1) + V[F(y) − F(y − 1)] of the trailing 26 finished weeks under v3A, pooled across products (quantile
  recalibration; used only once at least 2,000 values exist, clipped to [0.5, 1 − 10^-6]).
Both use finished weeks only. Neither looks at the week being stocked.

## Development run (disclosed)
One development company, seed 20261298, was run to debug the code. It is NOT counted. It showed: v3 gap −0.86
points; v3A −0.50; v3AB +0.09; v3AB cost 15.4% below v3. The gates below were set after seeing only this.

## Design (sealed)
- Production pipeline unchanged (analysis/is3_pipeline.py: 12-week features, LightGBM F2 retrained every 4 weeks on
  finished weeks, sizes from full history (D14), NB counts (D15), cost-based target (D13)).
- Three fresh simulated companies, seeds 20261228, 20261229, 20261230; 300 products; real rates, order sizes, prices
  and season from the wholesaler's year 1; 3 years in which each year's season is scaled (0.85 to 1.15) and shifted
  (up to 2 weeks) and each product's level drifts (log AR(1), sd 0.04, persistence 0.97); NB line counts with real
  window dispersions. Scored product-week by product-week on years 2 and 3, as in the IS3 backtest.

## Gates (each must hold in all 3 companies)
- **G1:** v3AB's realized in-stock share within ±0.5 points of its promise.
- **G2:** v3AB's calibration gap smaller in size than v3's.
- **G3:** v3AB's total cost (holding + shortage at margin 40%, holding 25% a year) lower than v3's.

Run once: `C028_SEEDS=20261228,20261229,20261230 C028_TAG=sealed python3 analysis/c028_forecast_spread.py`
→ results/c028_sealed.json. Failures are recorded, not re-run.

## Exploratory, not a test
Year 2 of the case company was opened once in C-020 and is spent. After the sealed run, v3AB may be re-scored on
year 2 and reported only as an after-the-fact look, labeled as such, never as evidence for the fix.
