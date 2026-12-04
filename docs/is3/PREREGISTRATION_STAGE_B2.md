# Pre-registration: IS3 Stage B2 (fixes D13 to D15, tested on a fresh lookalike company)

**Written and committed after the Stage B results (C-015) and before any of D13 to D15 was coded.**

## The fixes (each from a mechanism found in C-015)

- **D13, target from costs.** Stock to the critical ratio p / (p + h) of the newsvendor (D5), with p =
  margin x price per unit short and h = holding rate x unit cost / 52 per unit left over. Not a fixed 90%.
- **D14, sizes from the full history.** A product's order-line sizes (pack sizes customers buy) are a
  stable trait, while its rate of order lines follows the season. Sizes come from **all** of the
  product's lines before the forecast week; the line rate comes from the 12-week window, scaled by the
  selected forecast (F2), as before.
- **D15, extra spread in line counts.** If the window's weekly line counts have variance-to-mean ratio
  phi > 1, line counts are negative binomial with that mean and phi (otherwise Poisson). The compound
  distribution is computed exactly by FFT of G_N(G_X(s)) with G_N(s) = (1 - (phi - 1)(s - 1))^(-mean/(phi - 1)).

The math is checked in the verification suite (special cases, independent recursion, simulation)
before any test below runs.

## Test B2-1: a fresh lookalike company (gated)

The T3b generator, unchanged except the seed: **20261205** (a company nobody has seen). Full pipeline:
F2 forecast, then D13 + D14 + D15. Costs as in Stage B (holding 25% a year, margin 40%).

| ID | Criterion | Pass if |
|---|---|---|
| L1 | Realized coverage vs the pipeline's own predicted coverage (mean of P(D <= S)) | within ±2 points |
| L2 | True expected cost of the pipeline's stock levels vs the oracle (true distribution at the critical ratio) | within 15% |
| L3 | Value of the full fix vs the old rule (normal, 0.90): model's estimate vs truth | same sign and within ±25% |

**Reported, not gated:** each fix alone (D13 only; D13 + D14; all three) on the fresh company, and all
three on the original Stage B company (seed 20261204), which has been seen.

## Test B2-2: the case company, year 1 (reported, not gated)

The same pipeline on the real company's year-1 weeks from T2 (May to Nov 2010): realized vs predicted
coverage, and cost under the Stage B cost assumptions, against the Stage B pipeline. Not gated because
year 1 has been seen. The gated real test is the year-2 backtest (Stage C).
