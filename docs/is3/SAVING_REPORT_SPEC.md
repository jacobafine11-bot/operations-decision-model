# Saving report spec: written before the re-score was run

Written 2026-12-08, before any year-2 number at a lost-sales share other than 100% was computed.

## What this is
A change to how the inventory saving is REPORTED. No model, estimator, cost rule or pass rule changes.
Year 2 was already opened and scored once (C-020), so everything computed on it here is a descriptive
re-score. It is not a test and cannot be used as evidence that anything passed.

## Fixed before running
- Pipeline: analysis/is3_pipeline.py exactly as at C-020 (old rule = normal rule at 90%; new = v3).
- Lost-sales shares b: 0.10, 0.25, 0.50, 1.00. These four were listed in PREREGISTRATION_STAGE_C.md
  before year 2 was opened. No share is added or dropped after seeing results.
- Cost per short unit = b x 40% margin x price. Holding = 25% a year of unit cost (60% of price), charged on
  units left at week end. A short unit that is not lost is backordered at zero cost.
- At each b the new rule's target is b x margin / (b x margin + weekly holding), as in is3_decision.py.
  The old rule stays at 90% at every b.
- Windows: year 1 = the same 30 evaluation weeks as is3_decision.py; year 2 = the same 51 weeks as
  is3_backtest.py. Annualized by 52 / weeks.
- For each window and b: model-expected saving, realized saving, their ratio, and both split into
  (shortage cost avoided) minus (extra holding cost), with units.

## Checks that must reproduce before any new number is used
Year-1 expected at b = 0.10, 0.25, 0.50, 1.00: 47,663 / 151,754 / 364,348 / 816,632.
Year-2 realized at b = 1.00: 401,589, cost 786,520 -> 392,654.
