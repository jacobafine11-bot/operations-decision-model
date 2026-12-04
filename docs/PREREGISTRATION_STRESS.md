# Pre-registration: the stress benchmark (C-018)

Committed to git before the sealed run. Prepared with Claude (Anthropic).

## Why

The IS2 benchmark (C-010) had one honest limit: its made-up companies
followed the model's own assumptions. Orders arrived one at a time at random,
work times were gamma, and every worker showed up every day. A model that
passes a test built on its own assumptions has only shown it is consistent
with itself.

This benchmark breaks those assumptions on purpose and asks whether the
model's decisions still hold up.

## What breaks

Each company's true behavior is drawn from its own seed
(`analysis/stress_benchmark.py`, `profile()`):

| Violation | How often | Size |
|---|---|---|
| Picking waves (orders released in batches) | 45% of companies | mean batch 2 to 8 orders, geometric or mixed (half singles, half big waves) |
| Rush hours (rate alternates each hour) | 30% | rate swings 20% to 50% above and below average |
| Plain random arrivals | 25% | none |
| Lognormal work times (heavier tail than gamma) | 50%, independent | same mean and spread as the history shows |
| Absences (each worker misses a day at random) | 40%, independent | 3% to 8% chance per worker per day |

Truth comes from `simulation/stress.py`, which shares no code with `model/`.

## What is graded

The model only sees a 30,000-order history from each company. It goes through
the real pipeline: the validation gate, then DuckDB estimates. Two versions
of the model are graded on the same companies:

* **M0**: the frozen IS2 model, which ignores waves.
* **M1**: M0 plus C-017. The batch index I is measured from the history's
  first-station arrival timestamps (orders that share a timestamp are one
  batch).

There is no fitting to truth. Nothing in either model can see the violation
profile.

## Sets

* **Dev** (S60 to S62, L60 to L62): used only to check that the harness runs
  and that its numbers are sane. Dev results were looked at. Nothing in the
  model was changed after seeing them, and nothing will be.
* **Sealed** (S40 to S59, L40 to L59, 40 companies): run once. The script
  refuses a second run and refuses to run if `model/` has uncommitted changes.

What the dev run showed, recorded here so it cannot be quietly forgotten: on
one large company with waves and lognormal work (L61), M1 overpredicted total
time by about 47% while M0 was within 9%. The crew wave formula may run high
for big crews. That is a risk for S3 below. It was not tuned away.

## Pass rules

"Near-best" uses the IS2 definition: the chosen plan's true value is within
10% of the best plan's true value, or within $2,000/yr, whichever is larger.

| ID | Claim | Test | Pass if |
|---|---|---|---|
| S1 | M1 still picks near-best plans when assumptions break | share of companies | at least 80% |
| S2 | M1 beats the rule of thumb ("process change at the bottleneck") | McNemar exact test, paired, near-best yes/no | p < 0.05 |
| S3 | On wave companies, C-017 makes the time prediction better | share of wave companies where M1's total-time error is smaller than M0's | at least 75% |
| S4 | C-017 does not make decisions worse | near-best count, M1 minus M0 | at least 0 |

All four are reported whether they pass or fail. The IS2 P1 to P3 and D1 to D4
scorecard is also reported for both versions, by company size, for
comparison. Those are descriptive only here; they are not pass rules for this
benchmark.

Reported by violation type (waves, rush hours, random, lognormal, absences):
median total-time error and near-best counts for M0, M1 and the rule of thumb.
These breakdowns are descriptive. Some groups will be small.

## What would count as bad news

* S1 fails: the model's decisions depend on assumptions real operations
  break. That limits every claim in the paper.
* S3 fails: C-017 helps on the clean grid but not on messy companies.
* S4 fails: the refinement makes decisions worse, so it should not be the
  default.

Any of these goes in the journal and the paper as found.
