# Pilot runbook: backtest a distributor's own history

The pitch is a test, not advice: "Send one sales export. The model learns from your older months, is locked,
then is scored once on your recent months it never saw. You see whether it would have beaten how you stock today."

## Steps
1. **Intro call (20 min).** Which system they use, gross margin, what holding stock costs them per year
   (25% is the usual default), and which share of out-of-stock units they think customers buy elsewhere.
2. **They upload** the export (table in the pilot doc) to a private folder made for them. No email attachments.
3. **Check:** `python pilot/run_pilot.py check clients/<name>/sales.xlsx`
   Send them the DATA_HEALTH result and confirm anything odd (closed weeks, non-stock charges, credits).
4. **Freeze, before anything is scored:**
   `python pilot/run_pilot.py freeze clients/<name>/sales.xlsx --margin 0.30 --hold 0.25 --client "<Name>" --currency "$"`
   Email them FREEZE.json (or its hash) so they hold the timestamped rules too. One freeze per folder; it cannot be rewritten.
5. **Score, once:** `python pilot/run_pilot.py score clients/<name>/sales.xlsx`
   The runner refuses if the freeze file was edited or the data changed.
6. **Report and call.** Lead with the pass rules and the coverage table; show the promise next to the realized
   saving; list products that would have done worse.
7. **Delete** their files 90 days after the report unless they ask otherwise.

## Rules that protect the result
- Client files live only under `clients/`, which git ignores. Never commit them, never paste them into a chat.
- Customer names are hashed on read with a per-client salt; outputs never contain them.
- The model may be improved after a pilot, but only tested again on months not yet used, under a new freeze.

## What a sales-only backtest can and cannot show
- Can: whether the stock levels the model would have set covered what actually sold, and what that would have cost
  against their current rule of thumb, at each lost-sales share.
- Cannot: true demand in weeks they were out of stock (sales hide it), supplier lead times, or warehouse speed.
  Stock-on-hand snapshots and purchase receipts close the first two; pick and ship times the third.

## Verified (12/08)
- 17/17 checks in `tests/test_pilot.py` (QuickBooks Online and Desktop, NetSuite, generic layouts; privacy; freeze locks).
- Full run on Online Retail II year 1 converted to NetSuite and QuickBooks layouts: weekly units per item identical
  to the source (difference 0.0), every row accounted for, sales orders not double counted. Freeze then score:
  P1 and P2 passed (coverage gap 1.3 points; model coverage 92.6% to 98.0% vs 87.1% for the rule of thumb).
  This year helped build the model, so this checks the machinery, not the model.
- Runtime: about 3 minutes to read a 480,000-line export, about 4 minutes to score, on a laptop-class machine.
