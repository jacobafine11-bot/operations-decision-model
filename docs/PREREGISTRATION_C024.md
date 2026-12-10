# Pre-registration C-024: independent simulation test of the demand-shape rule (C-023, Upgrade 1)

**Written and committed before the test script exists or anything is run.** C-023 checked Upgrade 1 only on
year 1 of the case company, which helped build D11 to D15, so it is a consistency check. Year 2 is spent
(C-020). This test gives the rule an independent check where the true demand is known.

## Why simulation is a fair test here
Every company is built from the real wholesaler's measured traits (the IS3 lookalike generator of T3b and B2,
unchanged except the settings below): each product's order-line rate is drawn from real products' rates, its line
sizes from a real donor product's full size history, its price from that donor, and every product follows the
real weekly season. Demand classes follow Syntetos and Boylan (2005): products are tagged smooth, erratic,
intermittent or lumpy by ADI 1.32 and CV^2 0.49 on their simulated weekly totals. Because the true distribution
of every product-week is known, cost is scored exactly (true expected cost), not on one noisy realization.

## Three fresh companies (seeds never used before)
| Company | Seed | What differs |
|---|---|---|
| S1 | 20261210 | 400 products, Poisson line counts (as T3b) |
| S2 | 20261211 | 400 products, extra spread in line counts: negative binomial with phi drawn per product from the real year-1 window phi values (median about 1.4) |
| S3 | 20261212 | 400 products, a smaller distributor: every line rate x 0.3 (more intermittent and lumpy products), Poisson counts |

## What is compared, per product-week (weeks 13 to the end, window 12, no forecast scaling, as in C-023)
- **Rule:** `demand.choose_demand_model` (bulk kept), stock at the critical ratio p / (p + h).
- **Equation 8:** normal from the 12-week window, same critical ratio.
- **Oracle:** the true distribution of that product-week, same critical ratio.
Costs as in C-023: margin 40%, holding 25% a year, p = 0.40 x price, h = 0.25 x 0.60 x price / 52.
Product-weeks where the rule refuses (too little history) are skipped for both and counted.

## Gated criteria (all must pass, in each of S1, S2, S3)
| ID | Criterion | Pass if |
|---|---|---|
| G1 | True expected cost of the rule vs Equation 8 | at least 10% lower |
| G2 | Realized coverage (simulated demand <= stock) vs the rule's own predicted coverage | within ±2.5 points |

## Reported, not gated
- True expected cost of the rule vs the oracle (the known IS3 weakness: about 2x on the lookalike).
- G1 and G2 by Syntetos-Boylan class; stock held (units and value) under each method; families used.

## What a failure means
A failed G1 in any company means the rule is not shown to beat Equation 8 in general and the case-company
result is the only support. A failed G2 means the rule's coverage promise is not reliable. Either is logged as
found; no setting is changed and re-run on these seeds.
