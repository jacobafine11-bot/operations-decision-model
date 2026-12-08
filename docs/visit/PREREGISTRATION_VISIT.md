# Pre-registration: warehouse visit (V1 to V4)

**Committed before any visit data exists.** The code that scores it is `analysis/visit_score.py` at this
commit. Its self-test (`python analysis/visit_score.py --selftest`) shows that the rules pass when a fake
warehouse follows the model, and fail when picking slows by 30% on the test days.

## What is collected
1. **Orders**, one row per order per station, in the portal's `orders` format plus `session` and
   `release_batch` (`templates/orders_template.csv`). Upload passes the portal's validation gate and
   estimation (checked on the template).
2. **Presence**, one row per station per 30-minute block: workers scheduled, workers actually present,
   their initials or ID (`templates/presence_template.csv`). The portal does not read this yet; the
   scorer does. This is the input C-018 showed the model needs most.

## Sessions
- Session 0 is a pilot: practice, measure work-time variability, and let staff get used to being watched.
  **Not scored.**
- Scored sessions are split by date: the first half (rounded down) **build**, the rest **test**.
- Build sessions give each station's speed and variability. The arrival stream and present crew of each
  test session are taken as measured, because those are what a manager plans or knows that day.

## How a prediction is made
Each test session is simulated 400 times under the model's assumptions (random work times with the
measured variability, first-come first-served, the measured arrivals, the present crew block by block,
floor empty at the start). The middle 90% of those copies is the band. **Why not a fixed +/-10%:** in a
check with a fake warehouse that follows the model exactly, one 6-hour session's average time through
landed anywhere from 0.58 to 1.34 times the steady-state figure, and short sessions read about 15% low
because the floor starts empty. A fixed band would fail a correct model.

If the build days' batch index of arrivals is above 1.5, the waves are real and the result is reported
alongside C-017/C-019, but the rules below are scored as written.

## Rules
| ID | Rule | Pass if |
|---|---|---|
| V1 | Average time through the operation, per test session with at least 80 orders | inside its 90% band in all but at most one session (at least 3 sessions) |
| V2 | Average wait at each station, same sessions | at least 75% of station-sessions inside their bands |
| V3 | Busiest station | the model's highest-utilization station is the observed one. Not scored if the model's top two are within 5 points |
| V4 | Absences | in every test session with someone missing, the prediction from the present crew is closer to what happened than the prediction from headcount. Scored only with at least 4 short-staffed station-blocks |

**Not scored, whatever happens:** fewer than 300 timed jobs per station in the build sessions, or fewer
than 3 test sessions with at least 80 orders. Then the visit is reported as data only.

Every number is reported, pass or fail. No rule, threshold or split changes after the first test session
is entered.
