"""
is3_year1_audit.py: IS3 Step 1, the year-1 audit of the case company (Online Retail II).

Reads ONLY year 1 (Dec 2009 to Nov 2010) through the adapter, which checks the file hash
and refuses sealed rows. Every cleaning rule is applied in a fixed order and counted, and
every raw row gets a fate (kept, or the rule that removed it), so raw = kept + removed can be
re-checked by anyone, in the portal or in Excel.

Run:  python analysis/is3_year1_audit.py
Writes results/is3_year1_audit.json and data/case/online_retail_ii/derived/*.csv
"""
import json, re, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
import online_retail_ii as ORI  # noqa: E402
DER = ORI.OUT / "derived"; DER.mkdir(exist_ok=True)

df = ORI.load_year1()
df['fate'] = 'kept'

assert df.InvoiceDate.max() < pd.Timestamp('2010-12-01'), "sealed data leaked"
R = {}
R['raw_rows'] = len(df)
df['is_cancel'] = df.Invoice.str.startswith('C')
df['is_A'] = df.Invoice.str.startswith('A')

# ---------- cleaning log (ordered rules) ----------
NONPROD = {'POST','DOT','M','BANK CHARGES','ADJUST','ADJUST2','D','C2','AMAZONFEE','TEST001','TEST002','S','B','CRUK','PADS'}
def nonprod(c):
    c = str(c).upper()
    return c in NONPROD or c.startswith('GIFT_') or c.startswith('TEST') or not re.match(r'^\d', c)
log = []
work = df.copy()
def rule(name, mask, why):
    n = int(mask.sum()); log.append({'rule': name, 'removed': n, 'why': why})
    df.loc[work.index[mask.values], 'fate'] = name.split(' ')[0]
    return work[~mask].copy(), work[mask].copy()
work, dup = rule('R1 exact duplicate rows', work.duplicated(subset=['Invoice','StockCode','Description','Quantity','InvoiceDate','Price','Customer ID','Country'], keep='first'),
                 'Same invoice line recorded twice; keep first copy')
# N1 (normalization, removes nothing): 147 products appear under two codes differing only in letter
# case (e.g. 15056BL / 15056bl, same description). Uppercase the code for product-level analysis so one
# product's demand is not split into two histories. Raw values stay unchanged in the raw file.
n1 = work.StockCode != work.StockCode.str.upper()
R['N1_stockcode_case'] = {'rows_recoded': int(n1.sum()), 'codes_before': int(work.StockCode.nunique()),
                          'codes_after': int(work.StockCode.str.upper().nunique()),
                          'why': 'Same product under upper- and lowercase codes; merged for product-level analysis, no rows removed'}
work['StockCode'] = work.StockCode.str.upper()
work, npr = rule('R2 non-product codes', work.StockCode.map(nonprod), 'Postage, fees, manual adjustments, samples, vouchers: not goods demand')
work, bad = rule('R3 bad-debt adjustments (invoice A...)', work.is_A, 'Accounting entries, not orders')
zero = work.Price <= 0
inv_events = work[zero & (work.Quantity < 0)]
work, zp = rule('R4 price <= 0', zero, 'Free/zero-price lines; negative-qty ones are stock write-offs (kept separately as inventory-event evidence)')
work, negnc = rule('R5 negative quantity on a non-cancellation invoice', (work.Quantity <= 0) & ~work.is_cancel, 'Adjustments without a C invoice')
cancels = work[work.is_cancel].copy()
sales = work[~work.is_cancel].copy()
log.append({'rule': 'R6 cancellation lines (C invoices)', 'removed': len(cancels), 'why': 'Removed from sales; netted against matched originals below'})
df.loc[cancels.index, 'fate'] = 'R6'
R['fate_counts'] = df.fate.value_counts().to_dict()
assert R['fate_counts'].get('kept') == len(sales)
R['kept_sales_lines'] = len(sales)
R['reconciles'] = R['raw_rows'] == len(sales) + sum(l['removed'] for l in log)
R['cleaning_log'] = log

# ---------- cancellation pairing ----------
s = sales[['Invoice','StockCode','Quantity','InvoiceDate','Customer ID']].reset_index().rename(columns={'index':'sidx'})
c = cancels[['Invoice','StockCode','Quantity','InvoiceDate','Customer ID']].copy(); c['Quantity'] = -c.Quantity
m = c.reset_index().merge(s, on=['StockCode','Quantity','Customer ID'], suffixes=('_c','_s'))
m = m[m.InvoiceDate_s <= m.InvoiceDate_c].sort_values('InvoiceDate_s').groupby('index').tail(1)
m = m.drop_duplicates('sidx')
R['cancel_lines'] = len(cancels); R['cancel_matched_exact'] = len(m)
R['cancel_units'] = int(-cancels.Quantity.sum()); R['cancel_units_matched'] = int(m.Quantity.sum())
R['cancel_share_of_units'] = round(-cancels.Quantity.sum() / sales.Quantity.sum(), 4)
sales['cancelled_later'] = sales.index.isin(m.sidx)
R['missing_customer_id_share_sales_lines'] = round(sales['Customer ID'].isna().mean(), 4)

# ---------- CRITICAL 1: is invoice time the order time? ----------
inv = sales.groupby('Invoice').agg(t=('InvoiceDate','first'), cust=('Customer ID','first'), lines=('StockCode','size'),
                                   units=('Quantity','sum'), country=('Country','first')).reset_index()
inv['date'] = inv.t.dt.normalize(); inv['hour'] = inv.t.dt.hour; inv['minute'] = inv.t.dt.minute; inv['dow'] = inv.t.dt.dayofweek
R['invoices'] = len(inv)
R['invoices_by_weekday'] = inv.dow.value_counts().sort_index().rename({0:'Mon',1:'Tue',2:'Wed',3:'Thu',4:'Fri',5:'Sat',6:'Sun'}).to_dict()
R['invoices_by_hour'] = inv.hour.value_counts().sort_index().to_dict()
mm = inv.minute.value_counts().sort_index()
R['minute_of_hour_chi2_uniform'] = None
from scipy import stats
chi = stats.chisquare(mm.reindex(range(60), fill_value=0))
R['minute_of_hour_uniformity'] = {'chi2': round(float(chi.statistic),1), 'p': float(chi.pvalue),
    'share_at_00': round(float((inv.minute==0).mean()),4), 'expected_00': round(1/60,4)}
same_min = inv.groupby('t').size()
R['invoices_sharing_exact_minute'] = {'minutes_with_1': int((same_min==1).sum()), 'minutes_with_2': int((same_min==2).sum()),
                                      'minutes_with_3plus': int((same_min>=3).sum()), 'max_in_one_minute': int(same_min.max())}
# Poisson null for sharing: within each (date,hour) cell with n invoices, P(two land in same minute)
# Dispersion of counts in 10-min bins vs Poisson, conditional on each day-hour's own mean (removes time-of-day pattern)
inv['bin10'] = inv.t.dt.floor('10min')
cells = []
for (d,h), g in inv.groupby(['date','hour']):
    counts = g.bin10.value_counts().reindex(pd.date_range(pd.Timestamp(d)+pd.Timedelta(hours=h), periods=6, freq='10min'), fill_value=0).values
    cells.append(counts)
cells = np.array(cells)
mu = cells.mean(axis=1, keepdims=True); busy = mu[:,0] >= 1
resid_var = ((cells[busy]-mu[busy])**2).sum() / (busy.sum()*5)
R['dispersion_10min_within_hour'] = {'index_of_dispersion': round(float(resid_var / mu[busy].mean()),3),
    'hours_used': int(busy.sum()), 'note': '1.0 = Poisson-like (orders arriving independently); >>1 = batched'}
# inter-arrival CV within busy day-hours (Ca^2 estimate)
inv = inv.sort_values('t'); gaps=[]
for d,g in inv.groupby('date'):
    x = g.t.diff().dt.total_seconds().dropna()/60; gaps.append(x[(x>0)])
gaps = pd.concat(gaps); gaps = gaps[gaps < 120]
R['interarrival_minutes'] = {'mean': round(float(gaps.mean()),2), 'cv2': round(float(gaps.var()/gaps.mean()**2),3), 'n': int(len(gaps)),
                             'zero_gap_share(same minute)': round(float((inv.groupby('date').t.diff().dt.total_seconds()==0).mean()),4)}
# same-customer back-to-back invoices (sign of batching by customer)
inv['prev_cust_same'] = inv.cust.eq(inv.cust.shift()) & inv.cust.notna()
R['consecutive_same_customer_share'] = round(float(inv.prev_cust_same.mean()),4)

# ---------- CRITICAL 2: censored demand (stockouts hiding demand) ----------
sales['week'] = sales.InvoiceDate.dt.to_period('W-SUN').dt.start_time
weeks = pd.date_range(sales.week.min(), sales.week.max(), freq='7D')
wk = sales.groupby(['StockCode','week']).Quantity.sum().unstack(fill_value=0).reindex(columns=weeks, fill_value=0)
active = (wk>0)
first = active.idxmax(axis=1); last = active.iloc[:, ::-1].idxmax(axis=1)
life = ((last-first).dt.days//7+1)
R['skus_total'] = int(len(wk))
R['skus_life_lt_26w'] = int((life<26).sum())
# steady sellers: sold in >=80% of their active-life weeks; count interior zero runs of >=2 weeks
steady = []
gap_runs = 0; skus_with_gaps = 0
for sku,row in wk.iterrows():
    r = row.loc[first[sku]:last[sku]].values
    if len(r) < 26: continue
    if (r>0).mean() < 0.8: continue
    steady.append(sku)
    z = (r==0).astype(int); runs=[]; cnt=0
    for v in z:
        if v: cnt+=1
        else:
            if cnt>=2: runs.append(cnt)
            cnt=0
    if runs: skus_with_gaps+=1; gap_runs+=len(runs)
R['censoring'] = {'steady_skus(>=26w life, sold >=80% of weeks)': len(steady), 'steady_skus_with_2plus_week_zero_run': skus_with_gaps,
                  'zero_runs_found': gap_runs, 'stock_writeoff_lines(price0,neg qty)': int(len(inv_events)),
                  'writeoff_descriptions_top': inv_events.Description.fillna('(blank)').str.lower().value_counts().head(12).to_dict()}

# ---------- seasonality ----------
wk_orders = inv.groupby(inv.t.dt.to_period('W-SUN').dt.start_time).size()
mon = inv.groupby(inv.t.dt.to_period('M')).size(); mon.index = mon.index.astype(str)
mon_units = sales.groupby(sales.InvoiceDate.dt.to_period('M')).Quantity.sum(); mon_units.index = mon_units.index.astype(str)
R['orders_by_month'] = mon.to_dict(); R['units_by_month'] = {k:int(v) for k,v in mon_units.items()}
R['peak_to_trough_month_orders'] = round(float(mon.max()/mon.min()),2)
R['weekly_orders'] = {str(k.date()): int(v) for k,v in wk_orders.items()}

# ---------- bulk orders & skew ----------
q = sales.Quantity
R['line_qty'] = {'median': float(q.median()), 'p90': float(q.quantile(.9)), 'p99': float(q.quantile(.99)), 'max': int(q.max())}
top1 = q >= q.quantile(.99)
R['share_units_from_top1pct_lines'] = round(float(q[top1].sum()/q.sum()),3)
R['largest_lines'] = sales.nlargest(8,'Quantity')[['Invoice','StockCode','Description','Quantity','InvoiceDate','cancelled_later']].astype(str).to_dict('records')
sku_units = sales.groupby('StockCode').Quantity.sum().sort_values(ascending=False)
R['pareto'] = {'top20pct_skus_share_units': round(float(sku_units.head(int(len(sku_units)*.2)).sum()/sku_units.sum()),3),
               'top1pct_skus_share_units': round(float(sku_units.head(max(1,int(len(sku_units)*.01))).sum()/sku_units.sum()),3)}
# Syntetos-Boylan demand classes on SKUs with >=26w life (weekly, within life)
cls = {'smooth':0,'erratic':0,'intermittent':0,'lumpy':0}; skews=[]
for sku,row in wk.iterrows():
    r = row.loc[first[sku]:last[sku]].values
    if len(r) < 26: continue
    nz = r[r>0]
    if len(nz) < 2: cls['lumpy']+=1; continue
    adi = len(r)/len(nz); cv2 = (nz.std(ddof=1)/nz.mean())**2
    skews.append(stats.skew(r))
    cls[('smooth' if cv2<0.49 else 'erratic') if adi<1.32 else ('intermittent' if cv2<0.49 else 'lumpy')]+=1
R['demand_classes_SBC'] = cls
R['weekly_demand_skewness_median'] = round(float(np.median(skews)),2)

R['source'] = json.loads((ORI.OUT / 'manifest.json').read_text())
json.dump(R, open(ROOT / 'results' / 'is3_year1_audit.json', 'w'), indent=1, default=str)
# derived files the portal and the workbook read (all reproducible from year1_raw.csv.gz)
df[['source_row', 'fate']].to_csv(DER / 'row_fate.csv.gz', index=False, compression={'method': 'gzip', 'mtime': 0})
pd.DataFrame(log).to_csv(DER / 'cleaning_log.csv', index=False)
inv[['Invoice', 't', 'cust', 'lines', 'units', 'country']].to_csv(DER / 'invoices.csv.gz', index=False, compression={'method': 'gzip', 'mtime': 0})
wk.stack().rename('units').reset_index().query('units != 0').to_csv(DER / 'weekly_units_by_product.csv.gz', index=False, compression={'method': 'gzip', 'mtime': 0})
inv_events[['Invoice', 'StockCode', 'Description', 'Quantity', 'InvoiceDate']].to_csv(DER / 'stock_writeoffs.csv', index=False)
print(json.dumps({k: R[k] for k in ('raw_rows','kept_sales_lines','reconciles','fate_counts','dispersion_10min_within_hour','censoring')}, indent=1, default=str))
