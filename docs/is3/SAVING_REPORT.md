# How the inventory saving is reported (C-021)

Source: `analysis/is3_saving_report.py` -> `results/is3_saving_report.json`. Rules written first in
`SAVING_REPORT_SPEC.md`. **No model changed.** Year 2 had already been scored once (C-020), so every
year-2 number here is a descriptive re-score, not a test. The script first reproduces the recorded
figures (816,632 / 151,754 / 47,663 / 364,348 on year 1; 401,589 on year 2) and they match to the pound.

## The headline, replaced

Old: "Changing the inventory strategy is worth GBP 816,632 a year."

New: "If a quarter to a half of the units the company runs short on are lost for good, the change
saved about **GBP 32,000 to 136,000 a year** on a year the model never saw. That is 0.3% to 1.25% of
the GBP 10.9 million of sales it covers. If every short unit is lost, it saved GBP 402,000. The model's own
forecast of the saving runs 2 to 10 times too high, and the gap is widest when fewer sales are lost."

## The range (GBP per year)

| Share of short units lost | Target the new rule stocks to | Model promised (year 1) | Realized, year 1 | Model promised (year 2) | **Realized, year 2** | Realized / promised (year 2) |
|---|---|---|---|---|---|---|
| 10% | 93.3% | 47,663 | 5,569 | 41,932 | **4,260** | 0.10 |
| 25% | 97.2% | 151,754 | 41,927 | 149,458 | **32,152** | 0.22 |
| 50% | 98.6% | 364,348 | 150,520 | 378,673 | **135,688** | 0.36 |
| 100% | 99.3% | 816,632 | 420,066 | 880,375 | **401,589** | 0.46 |

"Model promised" is the saving computed under the model's own forecast of demand. "Realized" scores
the same stock levels against what customers actually bought. A short unit that is not lost is assumed
to be backordered at no cost, so these are the two ends of the cost of being short.

**The 2x over-promise only holds when every short unit is lost.** At 25% lost the realized saving is
about one fifth of the promise, not one half. "Halve the model's number" is not a safe rule.

## Drivers (year 2, the unseen year)

Saving = (shortage cost the new rule avoids) minus (the extra holding cost of carrying more stock).

| | 25% lost | 100% lost |
|---|---|---|
| Units short a year, old rule -> new rule | 822,994 -> 373,849 (449,145 fewer) | 822,994 -> 190,996 (631,998 fewer) |
| x cost per short unit (share x 40% margin x price) | about GBP 0.21 | about GBP 0.87 |
| = Shortage cost avoided | 95,852 | 549,758 |
| Units on hand at week end, average | 143,105 -> 360,711 (+217,606) | 143,105 -> 633,449 (+490,344) |
| x holding per unit a year (25% x 60% x price) | about GBP 0.29 | about GBP 0.30 |
| = Extra holding cost | 63,700 | 148,169 |
| **Saving** | **32,152** | **401,589** |

At 25% lost, two thirds of what the new rule saves on shortages is spent carrying the extra stock. At
100% lost, about a quarter is.

## Where the promise goes wrong

The holding side is predicted almost exactly in every case (year 2 at 100%: 144,741 promised vs 148,169
realized). The whole gap is on the shortage side.

| Year 2, 100% lost | Promised | Realized | Gap it creates |
|---|---|---|---|
| Old rule's shortage cost | 1,068,219 (1.30 million units short) | 753,221 (0.82 million) | 314,998 |
| New rule's shortage cost | 43,102 (50,739 units short) | 203,463 (190,996) | 160,361 |
| Extra holding | 144,741 | 148,169 | 3,428 |
| **Total gap** | | | **478,787** |

- **Year 1:** all of the gap is the new rule running short about 13 times as many units as predicted
  (39,203 predicted vs 492,506 units). This matches the mechanism in C-020 (the forecast distribution is
  tighter than reality at a 99.3% target).
- **Year 2:** only one third is that. Two thirds is the model expecting the OLD rule to run short 1.6
  times more than it did. C-020's explanation does not cover this. Not yet diagnosed.

**Why the ratio collapses at low shares:** the shortage gain scales with the share lost, the holding bill
barely does, and the shortage side is the part that is over-promised. A smaller net built on the
over-promised side shrinks faster than the promise.

## Two findings that change the recommendation

1. **The ranking flips at a low lost-sales share.** At 10% lost the inventory change realized GBP 4,260
   on year 2, below re-slotting fast movers (GBP 15,205, itself a model estimate). Stage C's "positive in
   all 4 lost-sales shares" was true of the promise, not of what was delivered. The recommendation
   "inventory first" needs the share above somewhere between 10% and 25%.
2. **The saving is concentrated, and many products lose money.** At 100% lost, the top 1% of products
   (34 of 3,367) deliver 20% of the realized saving, and 942 products are worse off under the new rule.
   At 10% lost, the top 1% deliver more than the whole saving and 1,628 products lose money.

## What professionals do about the lost-sales share

- Distributors log a lost sale at order entry, with a reason code, when a customer will not wait for a
  backorder. ERP systems have a lost-sales report built on that log. That log is where the real share
  comes from, product by product.
- Logged lost sales are kept apart from sales history. Adding them straight back in counts the same
  request twice when a customer asks again (Schreibfeder's "phantom demand").
- Stockout weeks are flagged as censored, and lost demand is reported as a range (floor, likely, high),
  not a point.
- Published response rates are from shoppers, not wholesale buyers. In the worldwide grocery study
  (Gruen, Corsten and Bharadwaj, 2002), 31% bought the item at another store and 9% did not buy, so about
  40% was lost to the store; 15% delayed and 45% substituted. A wholesale study of a tool distributor that
  backorders found stockouts led to part of a backordered order being cancelled and to fewer future
  orders, but reports no single share.

**For this case company the share cannot be measured:** the public file has sales and cancellations but no
stock levels and no lost-sales log. So the report leads with 25% to 50% as the plausible band for a
wholesaler that offers backorders, shows 100% as the upper bound, and states that the band is assumed.

## Proposed model change (written down, NOT run)

Not done here, because it can only be tested on data that has not been used, and both years of this
company have now been used.

- **Candidate D16:** widen the predictive distribution for forecast error (treat the forecast rate as
  uncertain, mixing over its year-1 forecast errors) so the 99.3% target is set on a fatter tail.
  Mechanism: C-016 and year 1 above. It would not explain year 2's old-rule gap.
- **Diagnostic first, no model change:** on year 2, compare the F2 forecast's mean with actual weekly
  units for the weeks the old rule was scored. If F2 ran high, that explains the old-rule gap.
- **Where a test could run:** a new company's data (the visit, or a second public wholesaler), with the
  rules committed before it is opened, and the share taken from that company's own lost-sales log.
