# Pre-registration C-027: random supplier lead times (D17)

**Written:** 2026-12-14, before the sealed seeds below were run. Committed to GitHub before any sealed result exists.

## Why
C-026 (D16) passed with fixed lead times. Real suppliers deliver in 1 week sometimes and 3 weeks other times. The
standard fix in the operations literature (Hadley and Whitin; Silver, Pyke and Thomas) is to protect against demand
over a random number of periods. No real distributor data is available (decision 2026-12-14: the paper uses public
data plus research-calibrated simulation), so this is tested by simulation only.

## Equation (D17)
P(D_prot <= s) = sum over L of P(L) · P(D over R + L periods <= s), and S = smallest s with that >= p / (p + R h).
Each term uses D16's exact interval demand. A one-point lead-time distribution is exactly D16 (suite check).

## Development run (disclosed)
One development company, seed 20261299, was run to debug the code and check the gates can be reached. It is NOT
counted. It showed: D17 in-stock 1.2 to 1.5 points under its promise; D17 17.6% (V1) and 4.8% (V2) cheaper than
the textbook normal rule with lead-time variance; 5.5% and 1.1% cheaper than D16 at the mean lead time. Because of
the 4.8%, the cost gate vs the textbook rule is set at "cheaper", not "10% cheaper" as in C-026.

## Design (sealed)
- Companies: three fresh lookalikes, seeds 20261222, 20261223, 20261224; 200 products each, built exactly as C-026
  (real rates, order sizes, prices, season repeated 3 years). 12-week estimation window, 16-week warmup, backorders.
- Review weekly (R = 1). Each order draws its own lead time, independently; orders may cross. All three rules see the
  same demand and the same lead-time draws.
- Lead-time cases: V1 = 1, 2 or 3 weeks equally likely (mean 2); V2 = 1 to 7 weeks equally likely (mean 4).
- Rules, all at the same target p / (p + h):
  - D17: mixture over the known lead-time distribution (in practice estimated from purchase-order receipts).
  - D16 at the mean: D16 with L = rounded mean (what a planner does who knows only the average lead time).
  - Textbook normal: mean mu(1 + E[L]), variance (1 + E[L]) sd^2 + mu^2 Var(L) (Silver, Pyke and Thomas).

## Gates (all 6 company-case pairs must pass each)
- **G1 calibration:** D17's realized in-stock share within ±2.5 points of its predicted P(no backorder).
- **G2:** D17's total cost (holding + shortage) lower than the textbook normal rule's.
- **G3:** D17's total cost lower than D16 at the mean lead time.

Run once: `C027_SEEDS=20261222,20261223,20261224 C027_TAG=sealed python3 analysis/c027_random_lead.py`
→ results/c027_sealed.json. Any failure is recorded as a failure, not re-run.
