"""
is3_build_workbook.py: builds the Excel data room for the IS3 case company (year 1 only).

The workbook is a readable copy of exactly what the code read. The Raw Y1 sheet holds every
year-1 row unchanged plus its fate (kept, or the cleaning rule that removed it), and the
Cleaning log recounts each rule from that column with COUNTIF, so Excel itself checks that
raw = kept + removed.

Run:  python analysis/is3_build_workbook.py   (after analysis/is3_year1_audit.py)
Writes data/case/online_retail_ii/OnlineRetailII_DataRoom_Year1.xlsx
"""
import json, sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
import online_retail_ii as ORI  # noqa: E402
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.comments import Comment

A = json.load(open(ROOT / 'results' / 'is3_year1_audit.json'))
raw = ORI.load_year1()
fate = pd.read_csv(ORI.OUT / 'derived' / 'row_fate.csv.gz')
assert (fate.source_row.values == raw.source_row.values).all()
raw['Fate'] = fate.fate.values
F = Font(name='Arial', size=10); B = Font(name='Arial', size=10, bold=True); H = Font(name='Arial', size=14, bold=True)
BLUE = Font(name='Arial', size=10, color='0000FF'); HDR = PatternFill('solid', fgColor='DDE4EE')
wb = Workbook(write_only=True)

def c(ws, v, font=F, fill=None, fmt=None, wrap=False):
    x = WriteOnlyCell(ws, value=v); x.font = font
    if fill: x.fill = fill
    if fmt: x.number_format = fmt
    if wrap: x.alignment = Alignment(wrap_text=True, vertical='top')
    return x
def hdr(ws, cols): ws.append([c(ws, h, B, HDR) for h in cols])
def sheet(name, widths):
    ws = wb.create_sheet(name)
    for i, w in enumerate(widths): ws.column_dimensions[chr(65+i)].width = w
    return ws

# README
ws = sheet('README', [28, 95])
ws.append([c(ws, 'Online Retail II: IS3 case company data room (Year 1 only)', H)]); ws.append([])
rows = [
 ('Company', 'UK-based non-store online giftware wholesaler, founded 1981, about 80 staff; many customers are wholesalers (Chen, Sain, & Guo, 2012).'),
 ('Source', 'UCI Machine Learning Repository, Online Retail II, dataset 502. https://archive.ics.uci.edu/dataset/502/online+retail+ii'),
 ('Citation (APA 7)', 'Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D (verify DOI on the UCI page). Chen, D., Sain, S. L., & Guo, K. (2012). Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining. Journal of Database Marketing & Customer Strategy Management, 19(3), 197-208. https://doi.org/10.1057/dbm.2012.17'),
 ('License', 'CC BY 4.0 (as listed on the UCI page; verify).'),
 ('Downloaded', '2026-12-03 01:51 UTC'),
 ('SHA-256 (zip)', '572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb'),
 ('SHA-256 (xlsx)', 'bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980'),
 ('This workbook covers', 'YEAR 1 ONLY: 2009-12-01 to 2010-11-30. 502,938 raw rows from sheet "Year 2009-2010". Year 2 (2010-12-01 onward, 564,433 raw rows) is SEALED and is not in this file.'),
 ('Sealing note', 'Sheet "Year 2009-2010" in the original runs to 2010-12-09. Its 22,523 rows dated 2010-12-01 or later belong to Year 2 and also appear in sheet "Year 2010-2011" (duplicate days). They are held with the sealed data and will be de-duplicated when Year 2 is opened.'),
 ('Rule', 'Raw data is never edited. Every change happens in code (audit_y1.py) and is counted on the Cleaning log sheet.'),
 ('Sheets', 'Data dictionary | Cleaning log | Audit findings | Monthly | Model inputs | Raw Y1'),
 ('Year-1 file SHA-256', A['source']['year1_sha256'] + ' (data/case/online_retail_ii/year1_raw.csv.gz in the GitHub repo)'),
 ('Fate column', 'Raw Y1 column I says what happened to each row: kept, or R1/R2/R4/R6 (the rule that removed it). Column J is the row number in the original UCI file.'),
 ('Rebuild', 'python adapters/online_retail_ii.py <xlsx>; python analysis/is3_year1_audit.py; python analysis/is3_build_workbook.py'),
 ('Blue text', 'Hardcoded counts produced by audit_y1.py (sources noted). Black = formulas.'),
]
for k, v in rows: ws.append([c(ws, k, B), c(ws, v, wrap=True)])

# Data dictionary
ws = sheet('Data dictionary', [16, 14, 60, 60])
hdr(ws, ['Column', 'Type', 'Meaning (UCI)', 'Known problems found in Year 1'])
dd = [
 ('Invoice', 'text', '6-digit invoice number, unique per transaction. Starts with C = cancellation.', '9,246 cancellation lines; only 3,099 match an earlier sale line exactly (rest are partial cancels or refer to pre-2009 sales).'),
 ('StockCode', 'text', '5-digit product code, unique per product.', 'Many codes have a letter suffix (colour variants). 147 products appear under both an upper- and a lowercase code (e.g. 15056BL / 15056bl): uppercased for product analysis (rule N1, 0 rows removed). Non-product codes (POST, DOT, M, BANK CHARGES, ADJUST, C2, AMAZONFEE, TEST, gift vouchers) are not goods: 2,990 lines.'),
 ('Description', 'text', 'Product name.', 'Blank or free text on stock write-offs ("damages", "missing", "smashed").'),
 ('Quantity', 'integer', 'Units per line.', 'Heavy tail: median 4, 99th percentile 120, max 19,152. The top 1% of lines carry 32% of units.'),
 ('InvoiceDate', 'datetime (minute)', 'Day and time the transaction was generated.', 'Audit says it behaves like order arrival time (see Audit findings). Saturdays almost empty (30 invoices); Sundays trade.'),
 ('Price', 'decimal (GBP)', 'Unit price in pounds sterling.', '3,448 lines with price 0 or below; 2,038 of them are negative-quantity stock write-offs.'),
 ('Customer ID', 'integer', '5-digit customer number.', 'Missing on 19.8% of kept sales lines. Kept for demand; excluded only from customer-level analysis.'),
 ('Country', 'text', 'Customer country.', 'None found.'),
]
for r in dd: ws.append([c(ws, r[0], B)] + [c(ws, x, wrap=True) for x in r[1:]])

# Cleaning log: Excel recounts every rule from the Fate column
ws = sheet('Cleaning log', [44, 15, 15, 10, 64])
hdr(ws, ['Rule (applied in this order)', 'Count from code', 'Excel recount', 'Match?', 'Why'])
ws.append([c(ws, 'Raw rows, Year 1', B), c(ws, A['raw_rows'], BLUE, fmt='#,##0'), c(ws, "=COUNTA('Raw Y1'!A:A)-1", fmt='#,##0'),
           c(ws, '=IF(B2=C2,"YES","NO")', B), c(ws, 'Rows in the original file dated before 2010-12-01', wrap=True)])
r = 3
for L in A['cleaning_log']:
    code = L['rule'].split(' ')[0]
    ws.append([c(ws, L['rule']), c(ws, L['removed'], BLUE, fmt='#,##0'), c(ws, f'=COUNTIF(\'Raw Y1\'!I:I,"{code}")', fmt='#,##0'),
               c(ws, f'=IF(B{r}=C{r},"YES","NO")', B), c(ws, L['why'], wrap=True)]); r += 1
ws.append([c(ws, 'Kept sales lines', B), c(ws, A['kept_sales_lines'], BLUE, fmt='#,##0'), c(ws, "=COUNTIF('Raw Y1'!I:I,\"kept\")", fmt='#,##0'),
           c(ws, f'=IF(B{r}=C{r},"YES","NO")', B), c(ws, 'What the model uses as sales')]); kept = r; r += 1
ws.append([c(ws, 'Total removed', B), c(ws, f'=SUM(B3:B{kept-1})', fmt='#,##0'), c(ws, f'=SUM(C3:C{kept-1})', fmt='#,##0')]); tot = r; r += 1
ws.append([c(ws, 'RECONCILES: kept + removed = raw?', B), c(ws, f'=IF(B{kept}+B{tot}=B2,"YES","NO")', B), c(ws, f'=IF(C{kept}+C{tot}=C2,"YES","NO")', B)]); r += 1
ws.append([]); ws.append([c(ws, 'Flagged, not removed', B)])
ws.append([c(ws, 'N1: product codes uppercased (rows recoded, none removed)'), c(ws, A['N1_stockcode_case']['rows_recoded'], BLUE, fmt='#,##0'), None, None, c(ws, A['N1_stockcode_case']['why'], wrap=True)])
ws.append([c(ws, 'Kept sales lines with no Customer ID'), c(ws, A['missing_customer_id_share_sales_lines'], BLUE, fmt='0.0%'), None, None, c(ws, 'Kept: still real demand')])
ws.append([c(ws, 'Cancelled units as share of sold units'), c(ws, A['cancel_share_of_units'], BLUE, fmt='0.0%'), None, None, c(ws, 'Matched cancellations are netted out of demand')])

# Audit findings
ws = sheet('Audit findings', [34, 22, 80])
hdr(ws, ['Check', 'Result', 'What it means for the model'])
d = A['dispersion_10min_within_hour']; ia = A['interarrival_minutes']
f = [
 ('CRITICAL 1: invoice time = order time?', 'PASS (with caveat)', 'Invoices arrive like independent orders, not batch printing. Within each hour, 10-minute counts have a dispersion index of %.2f (1.0 = independent arrivals; batch invoicing would be far above 1). Same-minute pairs are %.1f%% of gaps, below the ~11%% that independent arrivals at this rate would give, so there is no clumping. Invoices start at :00 only %.1f%% of the time (expected 1.7%%), so no fixed print times. Caveat: phone and email orders may be keyed in by staff, so the timestamp is when the order entered the system. That is the moment work arrives at the warehouse, which is what the model needs.' % (d['index_of_dispersion'], 100*ia['zero_gap_share(same minute)'], 100*A['minute_of_hour_uniformity']['share_at_00'])),
 ('CRITICAL 2: do stockouts hide demand?', 'YES: must handle', '%d of %d steady products (sold in at least 80%% of their weeks) have a gap of 2+ weeks with zero sales, %d gaps in total. There are also %d stock write-off lines ("damages", "missing"). Sales understate demand, so the inventory backtest must use a censored-demand method or exclude stockout weeks by a rule set in advance.' % (A['censoring']['steady_skus_with_2plus_week_zero_run'], A['censoring']['steady_skus(>=26w life, sold >=80% of weeks)'], A['censoring']['zero_runs_found'], A['censoring']['stock_writeoff_lines(price0,neg qty)'])),
 ('Seasonality', '%.2fx peak/trough' % A['peak_to_trough_month_orders'], 'Orders per month go from 1,049 (Jan) to 2,719 (Nov). A single average arrival rate is wrong; the queueing side must use month-by-month (time-varying) rates.'),
 ('Arrival variability Ca^2', '%.2f (raw gaps)' % ia['cv2'], 'Raw gaps include the daily rhythm, which inflates Ca^2. Within an hour, arrivals are close to Poisson (dispersion %.2f). Use time-varying rates with Ca^2 near 1 rather than a large fixed Ca^2.' % d['index_of_dispersion']),
 ('Bulk orders', 'Top 1%% of lines = %.0f%% of units' % (100*A['share_units_from_top1pct_lines']), 'Orders arrive steadily, but the units on them are extremely lumpy (one line of 19,152 mugs). Demand is a compound process: Poisson orders times a heavy-tailed order size. This is the derivation target for the skewed-demand fix.'),
 ('Skewed product mix', 'Top 20%% of products = %.0f%% of units' % (100*A['pareto']['top20pct_skus_share_units']), 'A strong Pareto pattern; supports slotting fast movers as a candidate change.'),
 ('Demand classes (Syntetos-Boylan)', 'smooth %d, erratic %d, intermittent %d, lumpy %d' % tuple(A['demand_classes_SBC'][k] for k in ['smooth','erratic','intermittent','lumpy']), 'Only about 5%% of products with 26+ weeks of history are smooth. Most are lumpy, so a normal-distribution stock rule will fail. Croston-type forecasts and a skewed distribution are required. Median weekly skewness %.2f.' % A['weekly_demand_skewness_median']),
 ('Short product histories', '%d of %d products' % (A['skus_life_lt_26w'], A['skus_total']), 'These products have under 26 weeks between first and last sale. They need a separate rule (pooled or category-level forecast).'),
 ('Cancellations', '%s lines, %.1f%% of units' % (f"{A['cancel_lines']:,}", 100*A['cancel_share_of_units']), 'Only a third match exactly; partial-quantity matching is still to build.'),
 ('Weekday pattern', 'Sat: 30 invoices', 'Five and a half working days (Mon to Fri and Sun). The model needs open hours, not 24/7.'),
]
for r in f: ws.append([c(ws, r[0], B, wrap=True), c(ws, r[1], wrap=True), c(ws, r[2], wrap=True)])

# Monthly
ws = sheet('Monthly', [12, 12, 14, 16])
hdr(ws, ['Month', 'Orders', 'Units', 'Units per order'])
for i, (m, o) in enumerate(A['orders_by_month'].items(), start=2):
    ws.append([c(ws, m), c(ws, o, BLUE, fmt='#,##0'), c(ws, A['units_by_month'][m], BLUE, fmt='#,##0'), c(ws, f'=IF(B{i}=0,0,C{i}/B{i})', fmt='#,##0.0')])
last = 1 + len(A['orders_by_month'])
ws.append([c(ws, 'Total', B), c(ws, f'=SUM(B2:B{last})', B, fmt='#,##0'), c(ws, f'=SUM(C2:C{last})', B, fmt='#,##0'), c(ws, f'=C{last+1}/B{last+1}', B, fmt='#,##0.0')])
ws.append([c(ws, 'Peak/trough', B), c(ws, f'=MAX(B2:B{last})/MIN(B2:B{last})', fmt='0.00"x"')])

# Model inputs map
ws = sheet('Model inputs', [36, 10, 10, 70])
hdr(ws, ['Input', 'Equation', 'M / E / A', 'Source or plan'])
mi = [
 ('Order arrival rate by month and hour', 'E1, E2', 'M', 'Invoice timestamps (audit passed critical check 1).'),
 ('Arrival variability Ca^2', 'E2', 'E', 'Within-hour dispersion; time-varying rate.'),
 ('Service time per order (pick, pack)', 'E2', 'A', 'Not recorded. Sweep across a range bounded by measured Olist handling times and the IS2 footwear-warehouse times; report flip points.'),
 ('Effective capacity (workers actually picking)', 'E2', 'A', 'About 80 staff in total (Chen et al., 2012); warehouse share unknown. Sweep.'),
 ('Weekly demand per product: mean, spread, skew', 'E3', 'E', 'Sales with stockout weeks handled (critical check 2); compound order-size model.'),
 ('Replenishment lead time', 'E3', 'A', 'Not recorded. Published ranges for UK giftware importers; sweep.'),
 ('Price', 'E5, E6', 'M', 'Price column (GBP).'),
 ('Margin', 'E5, E6', 'A', 'Published wholesale giftware margin ranges; sweep.'),
 ('Holding cost and stockout cost', 'E3, E6', 'A', 'Published ranges; flip-point analysis.'),
 ('Labor cost per worker', 'E6, E7', 'A', 'UK warehouse wage data for 2010 (ONS); sweep.'),
 ('Pick-to-light cost', 'E6, E7', 'A', 'Vendor and published cost ranges; sweep.'),
]
for r in mi: ws.append([c(ws, r[0], wrap=True), c(ws, r[1]), c(ws, r[2], B), c(ws, r[3], wrap=True)])

# Raw Y1 (unchanged values)
ws = sheet('Raw Y1', [10, 11, 36, 9, 18, 9, 11, 16, 8, 11])
cols = ['Invoice', 'StockCode', 'Description', 'Quantity', 'InvoiceDate', 'Price', 'Customer ID', 'Country', 'Fate', 'source_row']
hdr(ws, cols)
ws.freeze_panes = 'A2'
for row in raw[cols].itertuples(index=False):
    ws.append([None if (isinstance(v, float) and v != v) else (v.to_pydatetime() if hasattr(v, 'to_pydatetime') else v) for v in row])
OUTF = ORI.OUT / 'OnlineRetailII_DataRoom_Year1.xlsx'
wb.save(OUTF)
print('saved')
