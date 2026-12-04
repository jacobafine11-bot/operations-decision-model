# D11 results: compound demand stock rule on the case company, year 1

Generated 2026-12-04T01:44:06+00:00 by `analysis/is3_d11_test.py`, run once, following `docs/is3/PREREGISTRATION_D11.md` (committed beforehand). Per-pair data: `results/is3_d11_pairs.csv.gz`.

Open weeks: 50. Closed weeks dropped: 2009-12-28.
Gated: 54,238 product-weeks from 2,891 products (Mar to Aug 2010).

## Scorecard: 6 of 6 passed

| ID | Criterion | Value | Pass if | Result |
|---|---|---|---|---|
| D11-1 | E3c realized coverage, tau 0.80 | 82.1% | 75.0% to 85.0% | PASS |
| D11-2 | E3c realized coverage, tau 0.90 | 89.2% | 85.0% to 95.0% | PASS |
| D11-3 | E3c realized coverage, tau 0.95 | 93.3% | 90.0% to 99.0% | PASS |
| D11-4 | E3c realized minus predicted, tau 0.90 | -1.7 pts | within ±3 pts | PASS |
| D11-5 | E3c total miss vs E3 normal total miss | compound 0.0463, normal 0.0942 | below 0 | PASS |
| D11-6 | Lumpy products, E3c realized coverage, tau 0.90 | 90.0% | 85.0% to 95.0% | PASS |

## All three rules, gated weeks

| Target | Compound (E3c) | predicted | 95% CI | Normal (E3) | 95% CI | Empirical | Avg S: compound / normal / empirical |
|---|---|---|---|---|---|---|---|
| 80% | 82.1% | 82.0% | 81.8% to 82.5% | 86.5% | 86.2% to 86.8% | 81.7% | 56.7 / 87.6 / 56.8 |
| 90% | 89.2% | 91.0% | 89.0% to 89.5% | 90.1% | 89.8% to 90.3% | 87.9% | 83.8 / 110.4 / 79.8 |
| 95% | 93.3% | 95.6% | 93.1% to 93.5% | 92.2% | 92.0% to 92.4% | 94.0% | 163.9 / 129.3 / 179.7 |

## Lumpy products, gated (18,213 product-weeks, 2,023 products)

| Target | Compound | predicted | Normal | Empirical |
|---|---|---|---|---|
| 80% | 82.9% | 82.7% | 89.0% | 82.0% |
| 90% | 90.0% | 91.2% | 91.7% | 89.1% |
| 95% | 94.4% | 95.8% | 93.2% | 95.7% |

## Stockout-looking weeks removed, gated (53,074 product-weeks, 2,891 products)

| Target | Compound | predicted | Normal | Empirical |
|---|---|---|---|---|
| 80% | 81.7% | 82.1% | 86.2% | 81.3% |
| 90% | 89.0% | 91.0% | 89.9% | 87.6% |
| 95% | 93.1% | 95.6% | 92.0% | 93.9% |

## Sep to Nov (reported, not gated) (25,586 product-weeks, 2,580 products)

| Target | Compound | predicted | Normal | Empirical |
|---|---|---|---|---|
| 80% | 71.1% | 81.9% | 78.5% | 71.3% |
| 90% | 81.8% | 90.9% | 84.0% | 80.5% |
| 95% | 88.1% | 95.6% | 87.2% | 90.2% |
