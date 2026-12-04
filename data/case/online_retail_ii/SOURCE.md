# Online Retail II: source record

- Source: UCI Machine Learning Repository, dataset 502, https://archive.ics.uci.edu/dataset/502/online+retail+ii
- Paper: Chen, D., Sain, S. L., & Guo, K. (2012). Journal of Database Marketing & Customer Strategy Management, 19(3), 197-208. https://doi.org/10.1057/dbm.2012.17
- License: CC BY 4.0 per UCI page (verify)
- Downloaded: 2026-12-03 01:51 UTC from https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip
- SHA-256 online_retail_ii.zip  572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb (45,622,418 bytes)
- SHA-256 online_retail_II.xlsx bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980 (45,622,278 bytes)
- The original zip/xlsx contains BOTH years, so it is kept out of this repository (Drive copy; verify with sha256sum). Only year 1 is stored here.
- Year-1 file: year1_raw.csv.gz, values unchanged, plus source_sheet and source_row columns. Its SHA-256 is in manifest.json and is checked on every load.

## Files in this folder
| File | What it is | Made by |
|---|---|---|
| year1_raw.csv.gz | Every year-1 row, unchanged | adapters/online_retail_ii.py |
| manifest.json | Row counts per sheet, seal, hashes | adapters/online_retail_ii.py |
| derived/row_fate.csv.gz | Fate of every raw row (kept or rule) | analysis/is3_year1_audit.py |
| derived/cleaning_log.csv | Rules in order with counts | analysis/is3_year1_audit.py |
| derived/invoices.csv.gz | One row per kept invoice: time, customer, lines, units | analysis/is3_year1_audit.py |
| derived/weekly_units_by_product.csv.gz | Units per product per week (nonzero) | analysis/is3_year1_audit.py |
| derived/stock_writeoffs.csv | Zero-price negative-quantity stock corrections | analysis/is3_year1_audit.py |
| OnlineRetailII_DataRoom_Year1.xlsx | Excel data room; recounts the cleaning log itself | analysis/is3_build_workbook.py |

## Seal
Year 1 = InvoiceDate < 2010-12-01 (502,938 rows). Year 2 = everything on or after (564,433 rows, including 22,523 rows from sheet 1 dated 2010-12-01..09 that duplicate sheet 2). Year 2 is not opened until the IS3 go/no-go gate passes and the backtest rules are committed.
