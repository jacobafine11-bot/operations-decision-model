# Pre-registration C-026: D16, supplier lead times in the stock rule

**Written and committed before D16 is coded.** Until now the stock rule set one week's stock as if a delivery arrived
within the week. A distributor reorders from suppliers who take L weeks to deliver, so stock has to cover demand until
the next order can arrive.

## D16 (the math)
Periodic review, order-up-to level S (the (R, S) policy; Silver, Pyke, & Thomas, 2017): every R weeks, order enough
to bring the inventory position (on hand + on order - backorders) up to S. An order placed now arrives in L weeks;
the next order after it arrives R weeks later. So the stock placed now must cover demand over the **protection
interval** of R + L weeks.
- Demand over k = R + L independent weeks: order-line count is Poisson with mean k x (weekly rate), or negative
  binomial with mean k x rate and the **same** phi (sums of negative binomials with a common phi stay negative binomial),
  with the same line sizes. So D11/D15's exact distribution applies with the rate multiplied by k. Gamma: mean x k,
  variance x k. Normal: mean x k, sd x sqrt(k).
- Target: P(demand over R + L <= S) = p / (p + R h), with p the cost per unit short and h the holding cost per unit per
  week. With R = 1, L = 0 this is exactly D13 (a check). The R h term is the standard approximation that a unit not
  needed is carried for one review cycle.

## Checks before the test (verification suite)
- R = 1, L = 0 gives exactly the current stock level.
- Poisson and negative-binomial interval distributions equal the k-fold convolution of the weekly distribution.
- Gamma and normal scaling match their means and variances.

## Test: simulated inventory over time, with deliveries that take L weeks
Three fresh companies from the IS3 lookalike generator (real rates, real donor order sizes, prices and season repeated
over 3 years), 200 products each, seeds **20261219**, **20261220**, **20261221**. Review every week (R = 1). Lead
times L = 1, 2 and 4 weeks. Unmet demand is backordered. Each week each rule estimates from the last 12 weeks of demand
(sizes from all earlier weeks), orders up to its S, and the simulation moves stock, orders and demand forward.
Margin 40%, holding 25% a year. Weeks 1 to 16 are warm-up and not scored.
Rules compared, same target ratio:
- **D16:** exact distribution over R + L weeks.
- **Normal over R + L:** the textbook practitioners' rule (mean x k, sd x sqrt(k)).
- **One-week rule:** today's rule, which ignores the lead time.

## Gated criteria (each of 3 companies x 3 lead times = 9 cases)
| ID | Criterion | Pass if |
|---|---|---|
| G1 | Share of weeks ending with no backorder vs D16's own predicted P(demand over R + L <= S) | within ±2.5 points in all 9 |
| G2 | D16's realized cost (holding + p per unit backordered) vs normal over R + L | at least 10% lower in all 9 |
| G3 | D16's realized cost vs the one-week rule | lower in all 9 |

Reported: in-stock share and stock held for each rule; results by Syntetos-Boylan class.
A failure is logged as found; nothing is tuned and re-run on these seeds.
