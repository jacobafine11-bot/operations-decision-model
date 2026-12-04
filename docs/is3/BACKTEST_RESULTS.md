# Year-2 backtest results (Stage C, B1 to B7)

Run once on 2026-12-04 by `analysis/is3_backtest.py`, after Jacob lifted the seal (commit ca8d6ad).
Rules: `PREREGISTRATION_STAGE_C.md` (e3fde07; B7 clarified e7abb0b before the seal was lifted).
Year 2: weeks starting 6 Dec 2010 to 28 Nov 2011; 110,611 scored product-weeks over 51 weeks. Nothing in
the model changed after year 1. Raw numbers: `results/is3_backtest.json`.

## Scorecard: 7 of 7 passed

| ID | Criterion | Result | Pass if | |
|---|---|---|---|---|
| B1 | Stock rule's coverage vs its own prediction | 98.7% vs 99.3% (-0.6 points) | within ±2.5 points | PASS |
| B2 | Realized cost, new pipeline vs old rule | 392,654 vs 786,520 (-50.1%) | at least 20% lower | PASS |
| B3 | Realized saving per year vs the year-1 promise (816,632) | 401,589 a year (49% of the promise) | positive and at least 40% | PASS |
| B4 | Machine learning on an unseen year, vs the better simple method | 4.8% cheaper (F2 810,202 vs F1 851,057; F0 875,783) | at least 2% | PASS |
| B5 | Busy months: same month last year vs actual | Spearman 0.78 on the 12 months; busiest month November | >= 0.6 and November | PASS |
| B6 | Share of orders 10:00 to 14:59; peak hour | 66.3% vs 67.3% last year; peak 12:00 both years | within ±3 points; same peak | PASS |
| B7 | Decision stability on year-2 arrival patterns | Inventory saving 401,589 > best flow change 15,205; pick-to-light 1,033 at 10 min, 16,935 at 15 min | inventory first; flip between 10 and 15 min | PASS |

**Note on B5:** the script paired 13 months, including 1 to 4 December 2011 (241 orders, a partial month),
and got 0.71. The written rule names the 12 months from December 2010 to November 2011; on exactly those,
the correlation is 0.78. Both pass. Reported, not changed.

## What it means

- **The recommendation held up on a year the model never saw.** Changing the inventory strategy cut
  realized costs in half under the stated cost assumptions, and was still worth more than 25 times the
  best operational change.
- **The model's stock levels described reality:** 98.7% of product-weeks were covered against a predicted
  99.3%, across 110,611 product-weeks.
- **Machine learning earned its place on new data,** by a wider margin than in development (4.8% vs 3.5%).
- **The model over-promises by about 2x, consistently.** Year 1: about 51% of the promise realized.
  Year 2: 49%. It passed the 40% bar both times, but a business should treat the model's money figure as
  roughly double the likely saving until that bias is fixed and re-tested.
- **What this does not show:** these are costs under assumed holding and lost-sales rates, measured on
  sales rather than true demand, for a company that did not actually change its policy. The final test
  is a business acting on the recommendation.
