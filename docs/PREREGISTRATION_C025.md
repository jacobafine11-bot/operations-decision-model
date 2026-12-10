# Pre-registration C-025: is the 2x over-promise the model, or the measurement?

**Written and committed before the test script exists.** In the year-2 backtest (C-020, C-021) the realized
saving was 0.46 of the promise at 100% lost sales, and lower at smaller lost shares. In the lookalike
company (C-016, B2), where the true demand is known and no stockouts hide it, the model's value estimate was within 7%
of the truth. That difference suggests a measurement effect, not a model error.

## Hypothesis (H)
Realized savings were measured on **sales**. When the real company ran out of stock, sales were cut off at what it
had on hand, so demand above that stock never appears in the data. A rule that stocks less (the old rule) then looks
like it rarely ran short, because the weeks it would have run short are exactly the weeks the data was cut off.
So the measured saving understates the true saving. This is the censored-demand problem in the inventory literature
(sales are a downward-biased measure of demand during stockouts).

## Test
Three fresh simulated companies from the IS3 lookalike generator (real rates, real donor order sizes, real prices,
real season), true demand known. Seeds never used before: **20261213** (Poisson counts), **20261214** (negative-binomial
counts, phi from real windows), **20261215** (rates x 0.3).
- **The company's own stocking**, which censors its sales: each week it stocks to the old rule (12-week average plus
  the normal 90% margin) computed from its **own past sales**. Demand lines arrive in random order within the week;
  sales stop when stock runs out (the last line is cut to what is left).
- **The model** is built only from those sales, as it would be at a real company: the demand-shape rule (C-023/C-024),
  window 12, stock at the critical ratio. Margin 40%, holding 25% a year, 100% lost sales (as C-020's headline).
- Three numbers per company, over weeks 13 onward: **promised** saving (model's own distribution), **measured** saving
  (on sales, as in C-020), **true** saving (on the true distribution of demand).

## Prediction (judged per company, H supported only if it holds in all three)
| ID | Criterion | H supported if |
|---|---|---|
| P1 | measured / promised | at most 0.70 |
| P2 | true / promised | at least 0.80 |
| P3 | true / measured | at least 1.3 |

## What each outcome means
- **H supported:** the 2x gap is mostly how savings were measured, not the model. Year-2's measured saving is then a
  floor, not an estimate, and the report must say so, with the size of the effect from this test.
- **P2 fails (true also far below promise):** the model itself over-promises even with demand fully known in its
  scoring; the over-promise is a model problem and stays the top open weakness.
- No setting is changed and re-run on these seeds.

---

## Result of the test above (recorded before the follow-up was written)
H **not supported as written**: P1 and P2 held in all three companies, P3 failed in all three because the measured
saving was **negative** (measured/promised -0.15 to -0.18), not just smaller. True/promised was 2.32 to 2.62. The
companies' own 90% rule, fed by their own cut-off sales, lost 34% to 58% of demand (the "spiral-down" effect), far
more censoring than a functioning wholesaler is likely to have.

## Follow-up C-025b (written after the result above, before its script is run)
Same design, three new seeds **20261216** (Poisson), **20261217** (negative binomial), **20261218** (rates x 0.3), with
one change: the company stocks more generously, to the normal rule at **98%** instead of 90%, so far less demand is
cut off. Same P1, P2, P3. Also reported: the share of demand cut off, to compare with the real company.
If H holds here, censoring of a realistic size is enough to explain a measured saving well below the promise.
