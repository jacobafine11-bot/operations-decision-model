# Pre-registration: IS3 Stage C (the decision from year 1, and the year-2 backtest)

**Written and committed before year 2 is opened.** Year 2 has never been loaded: it is not in the
repository, and the adapter refuses to return it until the seal is lifted on purpose.

## Part 1: the decision, made from year 1 only (results/is3_decision.json)

Assumptions: holding 25% a year of unit cost, unit cost 60% of price, every unit short loses the 40%
margin, a picker costs GBP 16,000 a year, the current crew is sized so the busiest hour runs at 85%,
waiting cost GBP 5 per order-hour, picking time 10 minutes per order (cv 0.8). All swept.

| Rank | Change | GBP per year (base) | Robust? |
|---|---|---|---|
| 1 | Inventory strategy: F2 forecast + compound stock rule (D11, D13-D15) at the cost-based target, replacing the normal rule at 90% | **816,632** | Positive in all 9 cost scenarios (297,508 to 1,105,417) and all 4 lost-sales shares (47,663 at 10% lost, 151,754 at 25%, 364,348 at 50%) |
| 2 | Re-slot fast movers (picks 15% faster on the lines of the top 20% of products) | 15,167 | Positive at every picking time 5 to 30 min (frees one picker) |
| 3 | Pick-to-light (picks 30% faster; GBP 60,000 installed, 3,000 a year) | 1,045 | **Flips with picking time:** about 1,000 at 5 to 10 min, 17,000 at 15 to 20 min, 33,000 at 30 min |
| 4 | Temporary picker Sep to Nov | -4,700 | Negative everywhere |
| 5 | Add a picker | -15,869 | Negative everywhere |

**Recommendation:** change the inventory strategy now; re-slot fast movers; measure the picking time
per order before any automation (pick-to-light pays only at about 15 minutes or more). Do not add staff.

**Known weakness, stated before the backtest:** on year 1 the realized saving of rank 1 was about half
of what the model promised (about GBP 420,000 a year realized vs 816,632 promised, C-016).

## Part 2: the year-2 backtest (gated, run once)

**Year 2.** Rows from the original file dated 1 Dec 2010 to 9 Dec 2011. The 22,523 rows of the
2009-2010 sheet dated on or after 1 Dec 2010 are duplicates of the 2010-2011 sheet and are dropped;
the 2010-2011 sheet is used as published. The same cleaning rules R1 to R6 and N1, in the same order,
with every row's fate recorded. Weeks: full weeks starting 6 Dec 2010 to 28 Nov 2011, with the same
closed-week rule. Year 1 stays available as history (a forecast for a year-2 week can use everything
before that week).

**Pipeline, frozen as in analysis/is3_pipeline.py at this commit.** F2 retrained every 4 weeks on all
finished weeks (year 1 plus year-2 weeks already over). Stock levels from v3 (D11 + D13-D15) and the old
rule. Costs as in Part 1.

| ID | Criterion | Pass if |
|---|---|---|
| B1 | v3 realized coverage vs its own predicted coverage, all scored year-2 product-weeks | within ±2.5 points |
| B2 | v3 realized cost vs the old rule's realized cost | v3 at least 20% lower |
| B3 | Realized saving (old minus v3, per year) vs the year-1 promise of GBP 816,632 a year | positive, and at least 40% of the promise |
| B4 | Machine learning on an unseen year: F2 total cost vs the better of F0 and F1 (the T2 rule) | F2 at least 2% lower |
| B5 | Busy months: forecast for each year-2 month = the same month of year 1 (seasonal naive) | Spearman correlation with actual monthly orders >= 0.6, and the busiest actual month is the predicted busiest (November) |
| B6 | Busy hours: share of orders from 10:00 to 14:59 | year 2 within ±3 points of year 1's share, and the same peak hour |
| B7 | Decision stability: re-run Part 1's flow sweep on year-2 arrival patterns, base assumptions | inventory strategy still ranked first (by its realized year-2 saving), and pick-to-light still turns positive between 10 and 15 minutes per order |

**Clarification added before year 2 was opened (with the backtest code, after a dry run on year 1 only):**
B7's flip is operationalized as pick-to-light below GBP 5,000 a year at 10 minutes per order and above
GBP 5,000 at 15 minutes (year 1: 1,045 and 16,930), with the inventory strategy's realized year-2 saving per
year above the best flow change at 10 minutes. B5's "same month last year" pairs each year-2 month with
the same calendar month of year 1. The code that runs B1 to B7 is `analysis/is3_backtest.py` at this commit.

**Reported, not gated:** the same by month; coverage at the old rule; MAPE of the monthly forecast;
lumpy products separately.

Results go to `results/is3_backtest.json` and `docs/is3/BACKTEST_RESULTS.md`. Whatever happens is
recorded; no part of the model changes after the seal is lifted.

## The gate, honestly (as of this commit)

| Gate item | Status |
|---|---|
| Both critical assumptions resolved or stated as limits | Yes (YEAR1_AUDIT.md) |
| Every fix passed on data it was not built on | D11: 6/6 on later weeks. D13-D15: 2/3 on a fresh lookalike (L2 cost gap FAILED, 2.0x the oracle) |
| Dress rehearsal found the right recommendation | Yes after the fixes: the value of the change was within 7% of the truth, right sign (B2 L3) |
| Flow-side check passed its rules | Olist 2/3, but the queue shape failed and the "pass" was technical (C-015): no support for congestion at small sellers |
| Practice backtest passed | Inventory coverage within 0.5 to 2.9 points of prediction by month. The monthly volume forecast from the recent level missed by -20% to -45%, so the year-2 busy-month test uses last year's same month instead |
| Backtest rules committed | This file |
| Verification suite passes | 133/133 (includes C-017, the batch-arrival formula, added in a parallel session and passed on its own held-out test 6/6) |

Three rehearsal criteria failed. Opening year 2 is Jacob's decision.

Note on C-017: the case company's arrivals passed critical check 1 as close to one-at-a-time (dispersion 1.22), so Part 1 uses the one-at-a-time formula. C-017 matters for wave-releasing warehouses like the IS2 footwear site.
