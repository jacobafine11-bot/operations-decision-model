"""
is3_d11_test.py: runs the pre-registered D11 test (docs/is3/PREREGISTRATION_D11.md), once.

Compound-Poisson stock rule (E3c) vs the normal rule (E3) vs an empirical baseline, rolling origin
(12 open weeks before each test week), on the case company's year-1 kept sales.
Writes results/is3_d11_test.json and docs/is3/D11_RESULTS.md.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for sub in ("adapters", "model"):
    sys.path.insert(0, str(ROOT / sub))
import compound as CP  # noqa: E402
import online_retail_ii as ORI  # noqa: E402
from scipy import stats as sp  # noqa: E402

TAUS = (0.80, 0.90, 0.95)
WINDOW, MIN_LINES, MIN_SALE_WEEKS = 12, 6, 4
FIRST_WEEK, LAST_WEEK = pd.Timestamp("2009-12-07"), pd.Timestamp("2010-11-22")
GATED = (pd.Timestamp("2010-03-01"), pd.Timestamp("2010-08-30"))
REPORTED = (pd.Timestamp("2010-09-06"), pd.Timestamp("2010-11-22"))
BANDS = {0.80: (0.75, 0.85), 0.90: (0.85, 0.95), 0.95: (0.90, 0.99)}
SEED, BOOT = 20261204, 2000

# ------------------------------------------------------------------ data
df = ORI.load_year1()
df["fate"] = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz").fate.values
k = df[df.fate == "kept"].copy()
k["product"] = k.StockCode.str.upper()                     # rule N1
k["week"] = k.InvoiceDate.dt.to_period("W-SUN").dt.start_time
k = k[(k.week >= FIRST_WEEK) & (k.week <= LAST_WEEK)]
inv_per_week = k.groupby("week").Invoice.nunique()
all_weeks = pd.date_range(FIRST_WEEK, LAST_WEEK, freq="7D")
inv_per_week = inv_per_week.reindex(all_weeks, fill_value=0)
closed = inv_per_week[inv_per_week < 0.25 * inv_per_week.median()].index
open_weeks = [w for w in all_weeks if w not in set(closed)]
widx = {w: i for i, w in enumerate(open_weeks)}
k = k[k.week.isin(widx)]
k["wi"] = k.week.map(widx)

lines = defaultdict(list)          # (product, week index) -> list of line quantities
for p, wi, q in zip(k["product"].values, k["wi"].values, k["Quantity"].values):
    lines[(p, wi)].append(int(q))
products = sorted(k["product"].unique())
weekly = {p: np.zeros(len(open_weeks)) for p in products}
for (p, wi), qs in lines.items():
    weekly[p][wi] = sum(qs)


def sbc_lumpy(w: np.ndarray) -> bool:
    nz = w[w > 0]
    if len(nz) < 2:
        return True
    adi = len(w) / len(nz)
    cv2 = (nz.std(ddof=1) / nz.mean()) ** 2
    return adi >= 1.32 and cv2 >= 0.49


# ------------------------------------------------------------------ score every eligible product-week
rows = []
for p in products:
    wk = weekly[p]
    for i in range(WINDOW, len(open_weeks)):
        t = open_weeks[i]
        if not (GATED[0] <= t <= GATED[1] or REPORTED[0] <= t <= REPORTED[1]):
            continue
        win = range(i - WINDOW, i)
        qs = [q for j in win for q in lines.get((p, j), [])]
        tot = wk[i - WINDOW:i]
        if len(qs) < MIN_LINES or (tot > 0).sum() < MIN_SALE_WEEKS:
            continue
        lam = len(qs) / WINDOW
        f = CP.size_pmf(qs)
        cdf = np.cumsum(CP.pmf_fft(lam, f))
        mean, sd = tot.mean(), tot.std(ddof=1)
        nxt = wk[i + 1] if i + 1 < len(open_weeks) else np.nan
        r = {"product": p, "week": str(t.date()), "gated": bool(GATED[0] <= t <= GATED[1]), "demand": float(wk[i]),
             "lumpy": sbc_lumpy(tot), "lam": lam, "lines_in_window": len(qs),
             "censor_flag": bool(wk[i] == 0 and nxt == 0 and (tot > 0).sum() >= math.ceil(0.8 * WINDOW))}
        for tau in TAUS:
            S_c = int(np.searchsorted(cdf, tau - 1e-12))
            r[f"Sc_{tau}"], r[f"Pc_{tau}"] = S_c, float(cdf[min(S_c, cdf.size - 1)])
            r[f"Sn_{tau}"] = math.ceil(mean + sp.norm.ppf(tau) * sd - 1e-9)
            r[f"Se_{tau}"] = float(np.quantile(tot, tau, method="inverted_cdf"))
        rows.append(r)
R = pd.DataFrame(rows)


def score(d: pd.DataFrame) -> dict:
    out = {"pairs": int(len(d)), "products": int(d["product"].nunique())}
    for tau in TAUS:
        for rule, col in (("compound", "Sc"), ("normal", "Sn"), ("empirical", "Se")):
            out[f"{rule}_{tau}"] = float((d.demand <= d[f"{col}_{tau}"]).mean()) if len(d) else float("nan")
            out[f"{rule}_meanS_{tau}"] = float(d[f"{col}_{tau}"].mean()) if len(d) else float("nan")
        out[f"compound_pred_{tau}"] = float(d[f"Pc_{tau}"].mean()) if len(d) else float("nan")
    return out


def boot_ci(d: pd.DataFrame, col: str, tau: float) -> list[float]:
    rng = np.random.default_rng(SEED)
    g = d.assign(hit=(d.demand <= d[f"{col}_{tau}"]).astype(float)).groupby("product").hit.agg(["sum", "count"])
    s, c, n = g["sum"].values, g["count"].values, len(g)
    draws = [s[ix].sum() / c[ix].sum() for ix in (rng.integers(0, n, n) for _ in range(BOOT))]
    return [float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))]


G, Rp = R[R.gated], R[~R.gated]
res = {"gated": score(G), "reported_sep_nov": score(Rp), "gated_lumpy": score(G[G.lumpy]),
       "gated_uncensored": score(G[~G.censor_flag]), "closed_weeks": [str(w.date()) for w in closed],
       "open_weeks": len(open_weeks), "censor_flagged_gated_pairs": int(G.censor_flag.sum())}
res["gated_ci"] = {f"{r}_{t}": boot_ci(G, c, t) for t in TAUS for r, c in (("compound", "Sc"), ("normal", "Sn"), ("empirical", "Se"))}
s, sl = res["gated"], res["gated_lumpy"]
miss = lambda rule: sum(abs(s[f"{rule}_{t}"] - t) for t in TAUS)  # noqa: E731
card = [
    {"id": "D11-1", "what": "E3c realized coverage, tau 0.80", "value": s["compound_0.8"], "band": BANDS[0.80]},
    {"id": "D11-2", "what": "E3c realized coverage, tau 0.90", "value": s["compound_0.9"], "band": BANDS[0.90]},
    {"id": "D11-3", "what": "E3c realized coverage, tau 0.95", "value": s["compound_0.95"], "band": BANDS[0.95]},
    {"id": "D11-4", "what": "E3c realized minus predicted, tau 0.90", "value": s["compound_0.9"] - s["compound_pred_0.9"], "band": (-0.03, 0.03)},
    {"id": "D11-5", "what": "E3c total miss vs E3 normal total miss", "value": miss("compound") - miss("normal"), "band": (-math.inf, 0.0),
     "detail": f"compound {miss('compound'):.4f}, normal {miss('normal'):.4f}"},
    {"id": "D11-6", "what": "Lumpy products, E3c realized coverage, tau 0.90", "value": sl["compound_0.9"], "band": BANDS[0.90]},
]
for c in card:
    c["pass"] = bool(c["band"][0] <= c["value"] <= c["band"][1])
    c["band"] = [None if math.isinf(x) else x for x in c["band"]]
res["card"] = card
res["passed"] = sum(c["pass"] for c in card)
res["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
(ROOT / "results" / "is3_d11_test.json").write_text(json.dumps(res, indent=1))
R.to_csv(ROOT / "results" / "is3_d11_pairs.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})

# ------------------------------------------------------------------ report
pc = lambda x: f"{x:.1%}"  # noqa: E731
L = [f"# D11 results: compound demand stock rule on the case company, year 1",
     "", f"Generated {res['generated_utc']} by `analysis/is3_d11_test.py`, run once, following "
     "`docs/is3/PREREGISTRATION_D11.md` (committed beforehand). Per-pair data: `results/is3_d11_pairs.csv.gz`.",
     "", f"Open weeks: {res['open_weeks']}. Closed weeks dropped: {', '.join(res['closed_weeks']) or 'none'}.",
     f"Gated: {s['pairs']:,} product-weeks from {s['products']:,} products (Mar to Aug 2010).",
     "", f"## Scorecard: {res['passed']} of {len(card)} passed", "", "| ID | Criterion | Value | Pass if | Result |", "|---|---|---|---|---|"]
for c in card:
    b = c["band"]
    band = f"{pc(b[0])} to {pc(b[1])}" if b[0] is not None and c["id"] not in ("D11-4", "D11-5") else ("within ±3 pts" if c["id"] == "D11-4" else "below 0")
    val = f"{c['value']*100:+.1f} pts" if c["id"] == "D11-4" else (c.get("detail") or pc(c["value"]))
    L.append(f"| {c['id']} | {c['what']} | {val} | {band} | {'PASS' if c['pass'] else 'FAIL'} |")
L += ["", "## All three rules, gated weeks", "", "| Target | Compound (E3c) | predicted | 95% CI | Normal (E3) | 95% CI | Empirical | Avg S: compound / normal / empirical |", "|---|---|---|---|---|---|---|---|"]
for t in TAUS:
    ci = res["gated_ci"]
    L.append(f"| {t:.0%} | {pc(s[f'compound_{t}'])} | {pc(s[f'compound_pred_{t}'])} | {pc(ci[f'compound_{t}'][0])} to {pc(ci[f'compound_{t}'][1])} | "
             f"{pc(s[f'normal_{t}'])} | {pc(ci[f'normal_{t}'][0])} to {pc(ci[f'normal_{t}'][1])} | {pc(s[f'empirical_{t}'])} | "
             f"{s[f'compound_meanS_{t}']:.1f} / {s[f'normal_meanS_{t}']:.1f} / {s[f'empirical_meanS_{t}']:.1f} |")
for name, key in (("Lumpy products, gated", "gated_lumpy"), ("Stockout-looking weeks removed, gated", "gated_uncensored"), ("Sep to Nov (reported, not gated)", "reported_sep_nov")):
    x = res[key]
    L += ["", f"## {name} ({x['pairs']:,} product-weeks, {x['products']:,} products)", "", "| Target | Compound | predicted | Normal | Empirical |", "|---|---|---|---|---|"]
    for t in TAUS:
        L.append(f"| {t:.0%} | {pc(x[f'compound_{t}'])} | {pc(x[f'compound_pred_{t}'])} | {pc(x[f'normal_{t}'])} | {pc(x[f'empirical_{t}'])} |")
(ROOT / "docs" / "is3" / "D11_RESULTS.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
