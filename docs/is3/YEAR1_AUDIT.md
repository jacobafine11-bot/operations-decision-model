# IS3 Step 1: Year-1 audit of Online Retail II (2026-12-03)

Exploratory audit on year 1 only (Dec 2009 - Nov 2010). Year 2 sealed. Full numbers: results/is3_year1_audit.json. Raw data, fates and workbook: data/case/online_retail_ii/. Portal page: IS3 data room. Reproduce: python adapters/online_retail_ii.py <xlsx>; python analysis/is3_year1_audit.py; python analysis/is3_build_workbook.py; python tests/test_is3_data.py

Cleaning (every raw row carries its fate; Excel and the portal both recount independently): 502,938 raw = 480,710 kept + 22,228 removed (R1 duplicates 6,544; R2 non-product 2,990; R4 price<=0 3,448; R6 cancellations 9,246). Reconciles.

1. CRITICAL, invoice time = order arrival time: PASS with caveat. Within-hour 10-min dispersion index 1.22 (Poisson = 1); same-minute gaps 7.0% vs ~11% under Poisson at an 8.65-min mean gap; no :00 clustering (1.5% vs 1.7%). Timestamp = order entry, which is when work reaches the warehouse.
2. CRITICAL, sales != demand: YES. 453 of 1,056 steady products have 2+ week zero runs (602 runs); 2,038 stock write-off lines. Censored-demand handling required before any inventory backtest.
3. Seasonality: monthly orders 1,049 (Jan) to 2,719 (Nov), 2.59x. Time-varying arrival rates required.
4. Order size: median 4 units/line, p99 120, max 19,152; top 1% of lines = 32% of units. Demand is compound (Poisson orders x heavy-tailed size).
5. Mix: top 20% of products = 78% of units. SBC classes (26+ wk history): smooth 167, erratic 995, intermittent 319, lumpy 1,589. Median weekly skewness 2.78.
6. 986 of 4,056 products have under 26 weeks of history.

N1 (found 12/03 while testing the portal's product filter): 147 products appear under two codes that differ only in letter case (e.g. 15056BL and 15056bl, same description). Left alone, this splits one product's demand into two histories. Fix: product codes are uppercased for product-level analysis (1,368 rows recoded, 0 removed; 4,203 apparent products -> 4,056 real ones). Raw values are unchanged in the raw file. Numbers in items 2, 5 and 6 are after N1. Separately, 425 product codes carry more than one description (typos and renames); codes, not descriptions, identify products.
7. Cancellations: 9,246 lines (3.5% of units); 3,099 matched exactly; partial matching still to build.
8. Open days: Mon-Fri + Sun; Saturday 30 invoices total.

Next (IS3 step 2, derivations, by hand): compound-Poisson demand -> stock rule; censored-demand estimator; time-varying arrivals. Write the test rules first.
