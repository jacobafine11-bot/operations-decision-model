# Pre-registration: C-017 batch (wave) arrivals, held-out confirmation

Committed before any held-out case is simulated. The development grid
(results/c017_dev.json, 81 cases) was used to choose the crew approximation;
none of the cases below were run before this file was committed.

## What is being tested

1. **(B1) exact one-worker formula** for orders released in batches:
   Wq = E[S]/(1 - rho) * [rho(1 + c_s^2)/2 + (I - 1)/2], I = E[X^2]/E[X].
2. **Crew approximation**: geometric mean of the two mechanism-based waits
   (b2: c_a^2 = 1 + (I-1)/rho; b3: c_a^2 = 1 + (I-1)/C(c,a)), inside E2.
3. **Lines**: the batch station's effective arrival variability carried down
   the line by the QNA linking equation (C-009).

I is always measured from the simulated order timestamps (orders sharing a
timestamp form one batch), exactly as the model would measure it at a business.
Truth: simulation/stress.py, which shares no code with model/.

## Held-out cases (new seeds 9000+, grid points not in the development grid)

- **H1 (exact, one worker):** 4 scenarios, 2,000,000 orders each:
  (lam, mu, cv, batches) = (5, 10, 1.0, fixed 2), (7, 10, 0.6, geometric mean 3),
  (8.5, 10, 1.3, geometric mean 2), (6, 10, 0.8, mixed mean 3).
- **H2 (crews):** c in {4, 5, 8} x rho in {0.7, 0.85} x cv in {0.7, 1.2} x
  batches in {geometric mean 3, mixed mean 3, fixed 5} = 36 cases, 400,000 orders each.
- **H3 (lines):** 8 three-station lines with batch arrivals at the first station
  (crews 2 to 5, rho 0.6 to 0.9, cv 0.5 to 1.3, geometric batch means 2 to 5),
  200,000 orders each, drawn from a fixed seed (9100).

## Pass rules (all set before running)

| ID | Criterion | Pass if |
|----|-----------|---------|
| H1 | TOST equivalence of (B1) vs simulation, each of 4 scenarios, 20 batch means | p < 0.05 at +/-5% in all 4 |
| H2a | Crew approximation: median absolute error over 36 cases | <= 10% |
| H2b | Crew approximation: 90th percentile absolute error | <= 25% |
| H2c | Crew approximation beats the current model (ignoring batches) | in >= 95% of cases |
| H3a | Lines: median absolute error of total time through the line | <= 10% |
| H3b | Lines: median absolute error of downstream station waits (stations 2 and 3, true wait >= 0.01 h) | <= 20% |

Reported, not gated: b2 and b3 errors separately, errors by crew size and load.

## Commitments

- Run once. If a criterion fails, it is recorded as failed; any fix is a new
  journal entry with a mechanism and a new held-out test.
- If H1 fails for lack of statistical power (point difference under 1%), the
  remedy is larger runs, never a wider margin.
