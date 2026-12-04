"""IS3 Step 2 tests: each fix, its pre-registered rules, and its result on the case company."""

import json

import pandas as pd
import streamlit as st

import core

R = json.loads((core.RESULTS / "is3_d11_test.json").read_text())
TAUS = (0.8, 0.9, 0.95)


@st.cache_data
def pairs() -> pd.DataFrame:
    return pd.read_csv(core.RESULTS / "is3_d11_pairs.csv.gz")


st.title("Independent Study 3: Step 2 tests")
st.markdown("""
Each fix the year-1 audit called for goes through the same cycle as IS2: **derive it from how the
system works, verify the math, write the test rules and commit them, then run the test once.**
""")

import sys as _sys
_sys.path.insert(0, str(core.ROOT / "analysis"))
import is3_scoreboard as SB  # noqa: E402
B = SB.scoreboard()
st.header("Every IS3 test so far")
st.dataframe(pd.DataFrame([r[:4] for r in B["rows"]], columns=["Stage", "Test", "Type", "Result"]), hide_index=True, width="stretch")
st.caption("Every gated test had its rules committed to GitHub before it ran, and ran once. Failures stay in the record "
           "with their mechanism (docs/CHANGELOG.md, C-014 to C-016).")
st.header("The decision for the case company (from year 1 only)")
st.dataframe(pd.DataFrame([{"Change": r["change"].replace("_", " "), "GBP per year (base case)": round(r["value_per_year"])} for r in B["ranked"]]),
             hide_index=True, width="stretch")
st.markdown("""
- **Inventory strategy comes first in every scenario:** positive across holding costs, margins and lost-sales shares
  (even if only 10% of shortages are lost sales, the rest back-ordered).
- **Pick-to-light only pays if picking takes about 15 minutes or more per order.** That is the one number to measure
  before buying automation.
- **Adding staff never pays here:** at this company's volume, orders hardly wait.
- **Year-2 backtest (sealed, run once): 7 of 7 passed.** Realized cost fell 50% against the old rule; coverage was 98.7%
  against 99.3% predicted; machine learning was 4.8% cheaper than the best simple forecast on the new year.
- **Known weakness, confirmed:** the realized saving was 49% of the promise in year 2 (51% in year 1). Treat the model's
  money figure as about double the likely saving.
""")
with st.expander("Lost-sales sweep for the inventory change"):
    st.dataframe(pd.DataFrame([{"Share of a shortage that is a lost sale": f"{x['lost_share_of_margin']:.0%}", "Target (critical ratio)": f"{x['critical_ratio']:.3f}",
                                "GBP per year": round(x["model_value_per_year"])} for x in B["lost_sales_sweep"]]), hide_index=True, width="stretch")
st.header("D11: stock levels for lumpy demand (compound Poisson)")
s, card = R["gated"], R["card"]
a, b, c, d = st.columns(4)
a.metric("Criteria passed", f"{R['passed']} / {len(card)}")
b.metric("Product-weeks scored (Mar to Aug 2010)", f"{s['pairs']:,}")
c.metric("Products", f"{s['products']:,}")
d.metric("Stock held at 80% target, vs old rule", f"{s['compound_meanS_0.8'] / s['normal_meanS_0.8'] - 1:+.0%}")
st.markdown("""
**The problem.** The old stock rule (E3) assumes weekly demand follows a bell curve. This company's
order lines have a long tail: the median line is 4 units, but the top 1% of lines carry 32% of all
units. The bell curve put the 80% stock level too high in IS2 (86.3% delivered) and does the same here.

**The fix (D11).** Weekly demand is a Poisson number of order lines, each with a size drawn from that
product's own history. Its exact distribution comes from the Panjer recursion, derived by
differentiating the probability generating function (docs/is3/D11_DERIVATION.md).

**The test.** For each product and each week from March to August 2010, the stock level was built from
the 12 weeks before only, then compared with that week's real demand. Rules committed first
(commit 4de1356); run once.
""")
rows = []
for x in card:
    v = x["value"]
    val = f"{v*100:+.1f} pts" if x["id"] == "D11-4" else (x.get("detail") or f"{v:.1%}")
    lo, hi = x["band"]
    band = "within ±3 pts" if x["id"] == "D11-4" else ("compound smaller" if x["id"] == "D11-5" else f"{lo:.0%} to {hi:.0%}")
    rows.append([x["id"], x["what"], val, band, "PASS" if x["pass"] else "FAIL"])
st.dataframe(pd.DataFrame(rows, columns=["ID", "Criterion", "Result", "Pass if", "Verdict"]), hide_index=True, width="stretch")

st.subheader("All three rules side by side")
ci = R["gated_ci"]
t = pd.DataFrame([{
    "Target": f"{tau:.0%}",
    "Compound (new)": f"{s[f'compound_{tau}']:.1%}", "Compound predicted": f"{s[f'compound_pred_{tau}']:.1%}",
    "Compound 95% CI": f"{ci[f'compound_{tau}'][0]:.1%} to {ci[f'compound_{tau}'][1]:.1%}",
    "Normal (old)": f"{s[f'normal_{tau}']:.1%}", "Empirical": f"{s[f'empirical_{tau}']:.1%}",
    "Avg stock: compound": round(s[f"compound_meanS_{tau}"], 1), "Avg stock: normal": round(s[f"normal_meanS_{tau}"], 1),
    "Avg stock: empirical": round(s[f"empirical_meanS_{tau}"], 1)} for tau in TAUS])
st.dataframe(t, hide_index=True, width="stretch")
st.caption("Coverage = share of product-weeks whose real demand was at or below the stock level. 'Predicted' is what "
           "the compound rule itself said it would deliver (a whole-number stock level usually overshoots the target a "
           "little). The interval resamples whole products, because weeks of the same product are not independent.")

with st.expander("Lumpy products only, stockout-looking weeks removed, and Sep to Nov"):
    for name, key in (("Lumpy products (gated)", "gated_lumpy"), ("Stockout-looking weeks removed (gated)", "gated_uncensored"),
                      ("Sep to Nov 2010 (reported, not gated: the pre-Christmas ramp)", "reported_sep_nov")):
        x = R[key]
        st.markdown(f"**{name}**: {x['pairs']:,} product-weeks, {x['products']:,} products")
        st.dataframe(pd.DataFrame([{"Target": f"{tau:.0%}", "Compound": f"{x[f'compound_{tau}']:.1%}",
                                    "Predicted": f"{x[f'compound_pred_{tau}']:.1%}", "Normal": f"{x[f'normal_{tau}']:.1%}",
                                    "Empirical": f"{x[f'empirical_{tau}']:.1%}"} for tau in TAUS]), hide_index=True, width="stretch")

st.subheader("What the result means")
st.markdown(f"""
- **The fix works, and the old rule's failure repeated on a second company.** At the 80% target the normal
  rule delivered {s['normal_0.8']:.1%} (IS2: 86.3%) while holding {s['normal_meanS_0.8']:.1f} units on average. The
  compound rule delivered {s['compound_0.8']:.1%}, almost exactly its own prediction of {s['compound_pred_0.8']:.1%}, with
  {s['compound_meanS_0.8']:.1f} units.
- **A weakness at high targets.** The compound rule falls short of its own prediction more as the target rises
  ({(s['compound_0.8']-s['compound_pred_0.8'])*100:+.1f}, {(s['compound_0.9']-s['compound_pred_0.9'])*100:+.1f},
  {(s['compound_0.95']-s['compound_pred_0.95'])*100:+.1f} points). Rare very large orders are under-represented in a
  12-week window. Recorded as a finding (CHANGELOG C-014); any fix needs new data to prove.
- **The pre-Christmas ramp breaks every fixed window**, as written down before the run: at an 80% target, Sep to
  Nov coverage drops to {R['reported_sep_nov']['compound_0.8']:.1%}. That is the next fix (arrival rates that change
  through the year).
- **Stockouts hiding demand did not drive the result:** removing stockout-looking weeks moved coverage by at
  most 0.4 points.
""")

st.subheader("Look up any product")
P = pairs()
prods = sorted(P["product"].unique())
pick = st.selectbox("Product", prods, index=prods.index("85123A") if "85123A" in prods else 0)
tau = st.radio("Target", TAUS, index=1, horizontal=True, format_func=lambda x: f"{x:.0%}")
q = P[P["product"] == pick].sort_values("week")
chart = q.set_index("week")[["demand", f"Sc_{tau}", f"Sn_{tau}"]].rename(
    columns={"demand": "Real demand", f"Sc_{tau}": "Stock level: compound", f"Sn_{tau}": "Stock level: normal"})
st.line_chart(chart)
st.dataframe(q[["week", "gated", "demand", "lines_in_window", "lam", f"Sc_{tau}", f"Pc_{tau}", f"Sn_{tau}", f"Se_{tau}", "lumpy", "censor_flag"]]
             .rename(columns={f"Sc_{tau}": "S compound", f"Pc_{tau}": "P(D<=S) compound", f"Sn_{tau}": "S normal",
                              f"Se_{tau}": "S empirical", "lam": "lines/week"}), hide_index=True, width="stretch")
st.caption("Every scored product-week is in results/is3_d11_pairs.csv.gz, so any number on this page can be recounted.")
