"""IS3 data room: the case company's raw data, every cleaning step, and the year-1 audit."""

import hashlib
import json
import sys

import pandas as pd
import streamlit as st

import core

sys.path.insert(0, str(core.ROOT / "adapters"))
import online_retail_ii as ORI  # noqa: E402

DER = ORI.OUT / "derived"
MAN = json.loads((ORI.OUT / "manifest.json").read_text())
A = json.loads((core.RESULTS / "is3_year1_audit.json").read_text())
XLSX = ORI.OUT / "OnlineRetailII_DataRoom_Year1.xlsx"
RULES = {r["rule"].split(" ")[0]: r for r in A["cleaning_log"]}


@st.cache_data(show_spinner="Loading 502,938 raw rows...")
def raw_with_fate() -> pd.DataFrame:
    df = ORI.load_year1()
    fate = pd.read_csv(DER / "row_fate.csv.gz")
    df["fate"] = fate.fate.values
    return df


@st.cache_data
def invoices() -> pd.DataFrame:
    return pd.read_csv(DER / "invoices.csv.gz", parse_dates=["t"])


def file_hash(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


st.title("Independent Study 3: data room")
st.markdown("""
**Case company:** a UK-based online giftware wholesaler, founded 1981, with about 80 staff. Many
of its customers are themselves wholesalers (Chen, Sain, & Guo, 2012). The data is every
transaction it made from December 2009 to December 2011 (Online Retail II, UCI Machine Learning
Repository).

**Rules of this room:** the raw data is never edited. Every change happens in code and is counted,
so the cleaned data can always be traced back row by row. **Year 1 (Dec 2009 to Nov 2010) is the
only year in this repository.** Year 2 is sealed, and it stays out until the IS3 go/no-go gate
passes and the backtest rules are committed.
""")

a, b, c, d = st.columns(4)
a.metric("Rows in the original file", f"{MAN['total_rows']:,}")
b.metric("Year 1 (open)", f"{MAN['year1_rows']:,}")
c.metric("Year 2 (sealed, not here)", f"{MAN['sealed_rows']:,}")
d.metric("Year-1 rows kept as sales", f"{A['kept_sales_lines']:,}")

with st.expander("Source, license and checksums", expanded=False):
    st.markdown(f"""
| | |
|---|---|
| Dataset | Online Retail II, UCI Machine Learning Repository, dataset 502 ([page](https://archive.ics.uci.edu/dataset/502/online+retail+ii)) |
| Paper | Chen, D., Sain, S. L., & Guo, K. (2012). Data mining for the online retail industry. *Journal of Database Marketing & Customer Strategy Management, 19*(3), 197-208. https://doi.org/10.1057/dbm.2012.17 |
| License | CC BY 4.0 (per UCI) |
| Downloaded | 2026-12-03 01:51 UTC |
| SHA-256, original xlsx | `{MAN['source_sha256']}` |
| SHA-256, year-1 file in this repo | `{MAN['year1_sha256']}` |
| Seal | rows dated on or after {MAN['seal']} are year 2 |
""")
    st.caption("The adapter refuses to run on a file whose hash differs from the one recorded at download.")
    if st.button("Check the year-1 file's hash now"):
        got = file_hash(ORI.OUT / MAN["year1_file"])
        if got == MAN["year1_sha256"]:
            st.success(f"Match: the year-1 file is exactly the one recorded. `{got}`")
        else:
            st.error(f"Mismatch: `{got}`")
    st.markdown(f"""
**A problem in the original file, found during the split:** the sheet labelled 2009-2010 actually
runs to 9 December 2010. Its {MAN['sheets']['Year 2009-2010']['rows_on_or_after_seal']:,} rows from
1 to 9 December 2010 also appear in the 2010-2011 sheet. They belong to sealed year 2 and will be
removed as duplicates when year 2 is opened.
""")

tab_raw, tab_clean, tab_audit, tab_inputs, tab_dl = st.tabs(
    ["Raw rows", "Cleaning log", "Year-1 audit", "Model inputs", "Downloads"])

# ------------------------------------------------------------------ raw rows
with tab_raw:
    st.markdown("Every year-1 row exactly as published, plus **fate**: `kept`, or the rule that removed it. "
                "`source_row` is the row number in the original Excel file, so any row can be checked by hand.")
    df = raw_with_fate()
    f1, f2, f3, f4 = st.columns([2, 1, 1, 2])
    fates = f1.multiselect("Fate", ["kept"] + list(RULES), default=[], placeholder="All rows")
    sku = f2.text_input("StockCode", placeholder="e.g. 85123A", help="Matches any letter case, so 15056BL also finds 15056bl (rule N1)")
    inv = f3.text_input("Invoice", placeholder="e.g. 489434")
    desc = f4.text_input("Description contains", placeholder="e.g. heart")
    dr = st.slider("Dates", min_value=df.InvoiceDate.min().date(), max_value=df.InvoiceDate.max().date(),
                   value=(df.InvoiceDate.min().date(), df.InvoiceDate.max().date()))
    m = (df.InvoiceDate.dt.date >= dr[0]) & (df.InvoiceDate.dt.date <= dr[1])
    if fates:
        m &= df.fate.isin(fates)
    if sku:
        m &= df.StockCode.str.upper() == sku.strip().upper()
    if inv:
        m &= df.Invoice.str.upper() == inv.strip().upper()
    if desc:
        m &= df.Description.fillna("").str.contains(desc.strip(), case=False, regex=False)
    sel = df[m]
    x, y, z = st.columns(3)
    x.metric("Matching rows", f"{len(sel):,}")
    y.metric("Units on matching kept rows", f"{int(sel.loc[sel.fate == 'kept', 'Quantity'].sum()):,}")
    z.metric("Invoices", f"{sel.Invoice.nunique():,}")
    st.dataframe(sel.head(2000), hide_index=True, width="stretch",
                 column_config={"InvoiceDate": st.column_config.DatetimeColumn(format="YYYY-MM-DD HH:mm"),
                                "Customer ID": st.column_config.NumberColumn(format="%d")})
    st.caption(f"Showing the first {min(len(sel), 2000):,} of {len(sel):,} matching rows. Download all of them below.")
    st.download_button("Download matching rows (CSV)", sel.to_csv(index=False).encode(),
                       file_name="online_retail_ii_year1_filtered.csv", mime="text/csv")

# ------------------------------------------------------------------ cleaning
with tab_clean:
    st.markdown("Rules run in this order. A row removed by an earlier rule is not counted again by a later one. "
                "The **recount** column is computed live from the fate of every raw row, independently of the "
                "count the audit script recorded.")
    df = raw_with_fate()
    live = df.fate.value_counts()
    rows = [["Raw rows, year 1", A["raw_rows"], len(df), ""]]
    for code, r in RULES.items():
        rows.append([r["rule"], r["removed"], int(live.get(code, 0)), r["why"]])
    rows.append(["Kept as sales", A["kept_sales_lines"], int(live.get("kept", 0)), "What the model uses as sales"])
    t = pd.DataFrame(rows, columns=["Rule", "Recorded by audit", "Recount now", "Why"])
    t["Match"] = (t["Recorded by audit"] == t["Recount now"]).map({True: "yes", False: "NO"})
    st.dataframe(t, hide_index=True, width="stretch")
    removed = sum(int(live.get(k, 0)) for k in RULES)
    ok = removed + int(live.get("kept", 0)) == len(df) and (t.Match == "yes").all()
    (st.success if ok else st.error)(
        f"Kept {int(live.get('kept', 0)):,} + removed {removed:,} = {removed + int(live.get('kept', 0)):,}; raw = {len(df):,}. "
        + ("Every row is accounted for." if ok else "Counts do not reconcile."))
    st.markdown(f"""
**Recoded, not removed: N1, product codes.** {A['N1_stockcode_case']['rows_recoded']:,} rows had a lowercase product
code (for example `15056bl`) for a product that also appears as `15056BL`, with the same description. Codes are
uppercased for product-level analysis so one product's demand isn't split into two histories:
{A['N1_stockcode_case']['codes_before']:,} codes become {A['N1_stockcode_case']['codes_after']:,}. The raw rows above keep their
original values. (Found while testing this page's product filter.)

**Flagged, not removed**
- {A['missing_customer_id_share_sales_lines']:.1%} of kept sales lines have no customer ID. They are still real
  demand, so they stay; they are left out only of customer-level analysis.
- {A['cancel_lines']:,} cancellation lines cancel {A['cancel_units']:,} units ({A['cancel_share_of_units']:.1%} of units sold).
  Only {A['cancel_matched_exact']:,} match an earlier sale line exactly; the rest are partial cancellations or refer
  to sales before December 2009. Partial-quantity matching is an open Step 2 item.
""")
    with st.expander("See an example of each removed kind of row"):
        for code, r in RULES.items():
            ex = df[df.fate == code].head(5)
            if len(ex):
                st.markdown(f"**{r['rule']}**")
                st.dataframe(ex, hide_index=True, width="stretch")

# ------------------------------------------------------------------ audit
with tab_audit:
    d, ia, cz = A["dispersion_10min_within_hour"], A["interarrival_minutes"], A["censoring"]
    st.subheader("Critical check 1: is the invoice time the moment the order arrived?")
    st.markdown(f"""
**Why it matters:** the queueing side of the model needs to know when work arrives. If invoices were
printed in batches (for example when orders were packed), the timestamps would show the packing
schedule, and every arrival result would be wrong.

**Result: passes, with a caveat.**
- Orders arriving independently give a dispersion index of 1.0 in each 10-minute window; batch
  printing gives far more. Measured within each hour: **{d['index_of_dispersion']:.2f}** ({d['hours_used']:,} busy hours).
- If orders arrived independently at this rate (one every {ia['mean']:.1f} minutes on average), about 11%
  of gaps would be under a minute. Measured: **{ia['zero_gap_share(same minute)']:.1%}**, so there is no clumping.
- Batch printing at fixed times would pile invoices onto :00. Share on :00: **{A['minute_of_hour_uniformity']['share_at_00']:.1%}**
  (expected 1.7%).

**Caveat:** phone and email orders may be keyed in by staff, so the time is when the order entered the
system. That is still when the work reaches the warehouse, which is what the model needs.
""")
    iv = invoices()
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Orders by hour of day (year 1)**")
        st.bar_chart(iv.t.dt.hour.value_counts().sort_index().rename("orders"))
    with c2:
        st.markdown("**Orders by weekday** (Saturday is almost empty)")
        wd = iv.t.dt.day_name().value_counts().reindex(
            ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]).fillna(0)
        st.bar_chart(wd.rename("orders"), sort=False)

    st.subheader("Critical check 2: do stockouts hide demand?")
    st.markdown(f"""
**Why it matters:** the data records sales, not demand. When a product was out of stock, customers who
wanted it never appear, so demand looks lower and smoother than it really was. An inventory test built
on that would grade the model against the wrong target.

**Result: yes, this has to be handled.**
- **{cz['steady_skus_with_2plus_week_zero_run']}** of **{cz['steady_skus(>=26w life, sold >=80% of weeks)']:,}** steady products
  (sold in at least 80% of the weeks they were on sale) have a gap of 2 or more weeks with zero sales,
  **{cz['zero_runs_found']}** gaps in total. Steady sellers going silent for weeks look like stockouts.
- **{cz['stock_writeoff_lines(price0,neg qty)']:,}** stock write-off lines (zero price, negative quantity), with notes like
  "damages", "missing" and "smashed", show the warehouse's own stock corrections.

**Consequence:** the inventory backtest must use a censored-demand method, or exclude stockout weeks
by a rule written before year 2 is opened. This is Step 2 work.
""")
    st.markdown("**Stock write-offs recorded by the warehouse (first 200)**")
    st.dataframe(pd.read_csv(DER / "stock_writeoffs.csv").head(200), hide_index=True, width="stretch")

    st.subheader("Other patterns that would break a naive model")
    mon = pd.DataFrame({"orders": A["orders_by_month"], "units": A["units_by_month"]})
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**Orders per month:** {A['peak_to_trough_month_orders']:.2f}x from January to November")
        st.bar_chart(mon["orders"])
    with c2:
        st.markdown("**Orders per week**")
        st.line_chart(pd.Series(A["weekly_orders"], name="orders"))
    sbc = A["demand_classes_SBC"]
    st.markdown(f"""
| Pattern | Measured in year 1 | What the model has to do about it |
|---|---|---|
| Seasonality | {A['peak_to_trough_month_orders']:.2f}x monthly peak to trough | Use arrival rates that change through the year, not one average |
| Order sizes | median {A['line_qty']['median']:.0f} units per line; 99th percentile {A['line_qty']['p99']:.0f}; largest {A['line_qty']['max']:,} | Top 1% of lines carry {A['share_units_from_top1pct_lines']:.0%} of units. Demand is compound: Poisson orders times a heavy-tailed size |
| Product mix | top 20% of products = {A['pareto']['top20pct_skus_share_units']:.0%} of units | Slotting fast movers is a realistic candidate change |
| Demand shape (Syntetos-Boylan) | smooth {sbc['smooth']}, erratic {sbc['erratic']}, intermittent {sbc['intermittent']}, lumpy {sbc['lumpy']} | A bell-curve stock rule fails for most products; needs a skewed distribution and Croston-type forecasts |
| Product turnover | {A['skus_life_lt_26w']:,} of {A['skus_total']:,} products have under 26 weeks of history | Separate rule for short histories |
| Open days | Saturday: {A['invoices_by_weekday']['Sat']} invoices all year | Model open hours, not a 24/7 operation |
""")
    st.markdown("**Largest single order lines**")
    st.dataframe(pd.DataFrame(A["largest_lines"]), hide_index=True, width="stretch")

# ------------------------------------------------------------------ inputs
with tab_inputs:
    st.markdown("Every input the model needs for this company, and where it comes from. "
                "**M** = measured from the data, **E** = estimated from the data by a method that has to be defended, "
                "**A** = assumed, so the result is swept across a range and the flip point is reported.")
    mi = pd.DataFrame([
        ("Order arrival rate by month and hour", "E1, E2", "M", "Invoice timestamps (passed critical check 1)"),
        ("Arrival variability Ca²", "E2", "E", "Within-hour dispersion index, with rates that change by month"),
        ("Service time per order (pick and pack)", "E2", "A", "Not recorded. Swept between measured Olist handling times and the IS2 footwear-warehouse times"),
        ("Effective capacity (workers actually picking)", "E2", "A", "About 80 staff in total; warehouse share unknown. Swept"),
        ("Weekly demand per product: mean, spread, skew", "E3", "E", "Sales with stockout weeks handled (critical check 2); compound order-size model"),
        ("Replenishment lead time", "E3", "A", "Not recorded. Published ranges for UK giftware importers. Swept"),
        ("Price", "E5, E6", "M", "Price column, in GBP"),
        ("Margin", "E5, E6", "A", "Published wholesale giftware margin ranges. Swept"),
        ("Holding cost and stockout cost", "E3, E6", "A", "Published ranges. Flip points reported"),
        ("Labor cost per worker", "E6, E7", "A", "UK warehouse wage data for 2010 (ONS). Swept"),
        ("Pick-to-light cost", "E6, E7", "A", "Vendor and published ranges. Swept"),
    ], columns=["Input", "Used in", "M / E / A", "Source or plan"])
    st.dataframe(mi, hide_index=True, width="stretch")
    st.caption("Measured: 2. Estimated: 2. Assumed: 7. The case study's job is to show which of the 7 assumptions actually change the decision.")

# ------------------------------------------------------------------ downloads
with tab_dl:
    st.markdown("""
The same data lives in three places that always match:
1. **GitHub** (record of truth): `data/case/online_retail_ii/year1_raw.csv.gz`, its hash in `manifest.json`, and
   the scripts that made everything else (`adapters/online_retail_ii.py`, `analysis/is3_year1_audit.py`,
   `analysis/is3_build_workbook.py`).
2. **Excel** (readable copy): every raw row with its fate, the data dictionary, a cleaning log that Excel
   recounts itself with COUNTIF, the audit findings, and the model-input map.
3. **This page** (interactive copy): it reads the same files, so its numbers can't disagree with the other two.
""")
    with open(ORI.OUT / MAN["year1_file"], "rb") as f:
        st.download_button("Year-1 raw data, unchanged (CSV, gzip, 8.8 MB)", f.read(), file_name="online_retail_ii_year1_raw.csv.gz")
    if XLSX.exists():
        if st.checkbox("Prepare the Excel data room for download (29 MB)"):
            st.download_button("Excel data room (year 1)", XLSX.read_bytes(), file_name=XLSX.name,
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.download_button("Audit results (JSON)", json.dumps(A, indent=1), file_name="is3_year1_audit.json")
