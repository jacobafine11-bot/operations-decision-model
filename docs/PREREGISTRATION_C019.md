# Pre-registration: C-019, the station after a wave station

Committed to git before the held-out grid and the replication are run.
Prepared with Claude (Anthropic).

## What failed

The sealed stress benchmark (C-018) found that the C-017 line rule explodes
when the wave station is a big, nearly idle crew. In 4 of 40 companies the
refined model overpredicted total time by +114% to +65,377%.

**Mechanism.** C-017 passes down the line an *effective* arrival SCV,
2 Wq / [C/(c mu - lambda)] - c_s^2. That number exists only to make E2
return the right wait at the wave station. It divides by the Erlang C
probability C, which is close to 0 for an idle crew, so it becomes huge, and
at low load the linking equation passes almost all of it on.

## The fix (model/batch.py `after_wave_wq`, model/opsmodel.py)

1. The wave station's own wait is unchanged (C-017).
2. What is passed down is the wave stream's **long-run dispersion I**. A
   stable station sends on as many orders as it receives, so over long
   periods the count variance of what leaves equals that of what arrived.
3. The station right after the wave station blends two mechanisms in log
   space, using the linking equation's own weights:

   Wq = W_smoothed^(rho_w^2) x W_intact^(1 - rho_w^2)

   * W_smoothed: E2 with the linking equation applied to I (right when the
     wave station is busy and smooths the waves out);
   * W_intact: the C-017 crew formula with the same I (right when the wave
     station is idle and the waves pass through intact);
   * rho_w: the wave station's utilization.

   There is no fitted constant.
4. Stations further down use the linking equation as before.

## How it was chosen (development only)

The practice grid (`analysis/c019_dev.py`, results/c019_dev.json) had
72 three-station lines: wave-station crews of 2, 8 and 20 at loads 0.3,
0.6 and 0.85; next-station crews of 2 and 6 at 0.75 and 0.9; geometric and
mixed waves.

| Rule | Next station, median error | Next station, worst | Total time, median | Total time, worst |
|---|---|---|---|---|
| A, C-017 as shipped | 101% | +55,259% | 53% | 40,479% |
| B, pass on I | 23.9% | +42% | 13.2% | 24% |
| C, waves intact | 27.6% | +391% | 8.9% | 31% |
| D, geometric mean of B and C | 11.5% | +164% | 5.2% | 14% |
| **E, blend by rho_w^2 (chosen)** | **8.7%** | **+101%** | **3.8%** | **13%** |

Candidates A to D were written down before the grid was run. E was added
after A to D were seen, which is allowed at the development stage. That is
why it needs the held-out test below.

The model's implementation reproduces the development rule E to 4e-16.
The verification suite still passes 139/139.

## Test 1: held-out grid (run once)

`analysis/c019_heldout.py`: 144 new three-station lines with different values
from development. Wave-station crews of 3, 12 and 30 at loads 0.2, 0.45, 0.75
and 0.9; next-station crews of 3 and 5 at 0.7 and 0.85; geometric (mean 4),
mixed (mean 3) and fixed (6) waves; new seeds; 400,000 orders each. Truth
comes from simulation/stress.py. I is measured from the simulated timestamps.

| ID | Claim | Pass if |
|---|---|---|
| H1 | No blow-up: worst next-station overprediction | at most +150% |
| H2 | Next station, median absolute error | at most 15% |
| H3a | Total time, median absolute error | at most 8% |
| H3b | Total time, 90th percentile absolute error | at most 15% |
| H4 | Beats the C-017 rule at the next station | in at least 90% of lines |

## Test 2: replication of the stress benchmark (run once)

The C-018 sealed set is used up: its results are known, so re-scoring it
with the fixed model would not be a test. Instead, 40 **new** companies
(S100 to S119, L100 to L119, never used by any earlier test) are run
through `analysis/stress_benchmark.py replication`. The script, violation
profiles, sizes and pass rules S1 to S4 are identical to
docs/PREREGISTRATION_STRESS.md. M1 is now C-017 plus C-019; M0 is the frozen
IS2 model.

The C-018 numbers for the old sealed set will also be recomputed with the
fixed model. They are labeled descriptive, not a test.

**Expected weak spot.** Absences are not modeled (C-018 finding 2), so S1
may fail on a set with many absence companies. That would be reported as
found.

**Disclosure.** The C-018 sealed companies (indices 40 to 59) share
structure seeds with the C-012 coverage test's companies. Nothing in the
model was tuned on either, so this does not leak, but it is why the
replication uses indices that no test has touched.
