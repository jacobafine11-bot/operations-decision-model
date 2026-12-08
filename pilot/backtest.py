"""
backtest.py: test the stock rule on a distributor's own past, the way the IS3 year-2 test was run.

Two steps, always in this order:
  1. freeze(...)  writes FREEZE.json: the data fingerprint, the cutoff date (everything after it is held out),
                  the costs, the lost-sales shares and the pass rules. Done BEFORE any held-out week is scored.
  2. run(...)     refuses to score unless FREEZE.json exists, is unedited (its own hash matches) and was written
                  for this exact data (fingerprint matches). Then it scores every held-out product-week once.

Per product-week the model sees only weeks before it (rolling origin). It is compared with the rule of thumb
most small distributors use: last 12 weeks' average plus a safety margin for 90% coverage.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sp

ROOT = Path(__file__).resolve().parents[1]
for sub in ("model", "analysis"):
    sys.path.insert(0, str(ROOT / sub))
import compound as CP  # noqa: E402
import is3_pipeline as PL  # noqa: E402

DEFAULT_RULES = {
    "P1_coverage_gap_points": 2.0,   # held-out coverage within this many points of the model's own promise
    "P2_beats_rule_of_thumb": True,  # realized cost below the 12-week average + 90% margin rule
    "primary_lost_share": 0.5,       # the lost-sales share P1 and P2 are judged at, set with the client
}


def fingerprint(lines: pd.DataFrame) -> str:
    cols = ["date", "doc", "item", "qty", "unit_price"]
    blob = lines[cols].sort_values(cols).to_csv(index=False).encode()
    return hashlib.sha256(blob).hexdigest()


def weekly(lines: pd.DataFrame):
    """Weekly arrays from standard order lines. Gross demand = positive lines (credits are reported, not netted,
    as in the IS3 cleaning). Partial last week and closed weeks (< 25% of median lines) are dropped."""
    s = lines[lines["qty"] > 0].copy()
    s["week"] = s["date"].dt.to_period("W-SUN").dt.start_time
    per = s.groupby("week").size()
    allw = pd.date_range(per.index.min(), per.index.max(), freq="7D")
    per = per.reindex(allw, fill_value=0)
    keep = [w for w in allw if per[w] >= 0.25 * per.median()]
    if keep and per[keep[-1]] < 0.6 * per.median():
        keep = keep[:-1]
    dropped = [str(w.date()) for w in allw if w not in keep]
    wi = {w: i for i, w in enumerate(keep)}
    s = s[s["week"].isin(wi)]
    items = sorted(s["item"].unique())
    pid = {p: i for i, p in enumerate(items)}
    P, W = len(items), len(keep)
    U = np.zeros((P, W)); Lc = np.zeros((P, W)); PS = np.zeros((P, W)); lines_d = defaultdict(list)
    for it, w, q, pr in zip(s["item"].map(pid).values, s["week"].map(wi).values, s["qty"].values, s["unit_price"].fillna(0).values):
        U[it, w] += q; Lc[it, w] += 1; PS[it, w] += pr; lines_d[(it, w)].append(int(round(q)) if q >= 1 else 1)
    price = np.where(Lc > 0, PS / np.maximum(Lc, 1), np.nan)
    return U, Lc, lines_d, price, keep, items, dropped


def freeze(lines: pd.DataFrame, out_dir, *, margin: float, hold_rate: float, holdout_weeks: int = 26,
           lost_shares=(0.1, 0.25, 0.5, 1.0), rules: dict | None = None, client: str = "client", note: str = "") -> Path:
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "FREEZE.json"
    if path.exists():
        raise FileExistsError(f"{path} already exists. A freeze is written once; start a new folder for a new test.")
    _, _, _, _, weeks, items, dropped = weekly(lines)
    if len(weeks) < 40:
        raise ValueError(f"only {len(weeks)} usable weeks; need at least 40")
    holdout_weeks = min(holdout_weeks, len(weeks) - 28)
    cutoff = weeks[-holdout_weeks]
    body = {"client": client, "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "data_fingerprint": fingerprint(lines), "lines": int(len(lines)), "items": len(items),
            "first_week": str(weeks[0].date()), "last_week": str(weeks[-1].date()), "weeks_dropped": dropped,
            "cutoff_week": str(cutoff.date()), "holdout_weeks": holdout_weeks,
            "margin": margin, "hold_rate_per_year": hold_rate, "lost_shares": list(lost_shares),
            "rules": {**DEFAULT_RULES, **(rules or {})}, "note": note}
    body["freeze_hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    path.write_text(json.dumps(body, indent=2))
    return path


def _check_freeze(lines, freeze_path) -> dict:
    F = json.loads(Path(freeze_path).read_text())
    h = F.pop("freeze_hash")
    if hashlib.sha256(json.dumps(F, sort_keys=True).encode()).hexdigest() != h:
        raise ValueError("FREEZE.json was edited after it was written; the test cannot be scored")
    if fingerprint(lines) != F["data_fingerprint"]:
        raise ValueError("the data differs from the data the freeze was written for")
    F["freeze_hash"] = h
    return F


def _cost(S, y, price, margin, hold, L):
    """Realized cost of one product-week: holding the leftover vs the margin lost on the lost share of shortfall."""
    return hold * (1 - margin) * price / 52 * max(S - y, 0) + L * margin * price * max(y - S, 0)


def _exp_cost(S, pm, price, margin, hold, L):
    k = np.arange(pm.size)
    return (hold * (1 - margin) * price / 52 * float((np.clip(S - k, 0, None) * pm).sum())
            + L * margin * price * float((np.clip(k - S, 0, None) * pm).sum()))


def run(lines: pd.DataFrame, freeze_path, out_dir=None) -> dict:
    F = _check_freeze(lines, freeze_path)
    out_dir = Path(out_dir or Path(freeze_path).parent)
    U, Lc, lines_d, price, weeks, items, _ = weekly(lines)
    W = len(weeks); cut = [str(w.date()) for w in weeks].index(F["cutoff_week"])
    D = PL.features(U, Lc, lines_d, price, PL.WIN, W)
    if D.empty:
        raise ValueError("no product has enough history (6+ lines and 4+ selling weeks in 12)")
    D = PL.add_f2(D, PL.WIN + 8)
    D["forecast"] = np.where(D["F2"].notna(), "machine learning", "12-week average")
    D["F2"] = D["F2"].fillna(D["F0"])
    D["part"] = np.where(D["i"] >= cut, "held_out", "development")
    m, h = F["margin"], F["hold_rate_per_year"]
    out = {"freeze": F, "weeks_usable": W, "products_scored": int(D.p.nunique()),
           "forecast_used": D[D.part == "held_out"]["forecast"].value_counts().to_dict(), "by_share": {}}
    rows = []
    for r in D.itertuples():
        _, pm = PL.stock(r, "v3", m, h)
        if pm is None or pm.size == 0:
            pm = np.array([1.0])
        cdf = np.cumsum(pm)
        S_old = int(np.ceil(r.F0 + sp.norm.ppf(0.90) * r.sd - 1e-9)) if np.isfinite(r.sd) else int(np.ceil(r.F0))
        rec = {"p": r.p, "i": r.i, "part": r.part, "y": r.y, "price": r.price, "S_old": max(S_old, 0)}
        for L in F["lost_shares"]:
            cr = (L * m) / (L * m + h * (1 - m) / 52)
            S = int(np.searchsorted(cdf, cr - 1e-12))
            rec[f"S_{L}"] = S; rec[f"cr_{L}"] = cr
            rec[f"pred_cov_{L}"] = float(cdf[min(S, cdf.size - 1)])
            rec[f"real_new_{L}"] = _cost(S, r.y, r.price, m, h, L)
            rec[f"real_old_{L}"] = _cost(max(S_old, 0), r.y, r.price, m, h, L)
            rec[f"exp_new_{L}"] = _exp_cost(S, pm, r.price, m, h, L)
            rec[f"exp_old_{L}"] = _exp_cost(max(S_old, 0), pm, r.price, m, h, L)
        rows.append(rec)
    R = pd.DataFrame(rows)
    H = R[R.part == "held_out"]
    nw = H.i.nunique()
    ann = 52 / nw
    for L in F["lost_shares"]:
        prod = H.groupby("p")[[f"real_old_{L}", f"real_new_{L}"]].sum()
        out["by_share"][str(L)] = {
            "target": float(H[f"cr_{L}"].mean()),
            "promised_coverage": float(H[f"pred_cov_{L}"].mean()),
            "coverage_model": float((H.y <= H[f"S_{L}"]).mean()),
            "coverage_rule_of_thumb": float((H.y <= H.S_old).mean()),
            "cost_rule_of_thumb_per_year": float(H[f"real_old_{L}"].sum() * ann),
            "cost_model_per_year": float(H[f"real_new_{L}"].sum() * ann),
            "saving_realized_per_year": float((H[f"real_old_{L}"].sum() - H[f"real_new_{L}"].sum()) * ann),
            "saving_promised_per_year": float((H[f"exp_old_{L}"].sum() - H[f"exp_new_{L}"].sum()) * ann),
            "stock_units_avg_model": float(H[f"S_{L}"].sum() / nw),
            "stock_units_avg_rule_of_thumb": float(H.S_old.sum() / nw),
            "products_better_off": int((prod[f"real_new_{L}"] < prod[f"real_old_{L}"]).sum()),
            "products_worse_off": int((prod[f"real_new_{L}"] > prod[f"real_old_{L}"]).sum()),
        }
    L0 = str(F["rules"]["primary_lost_share"])
    b = out["by_share"][L0]
    gap = 100 * (b["promised_coverage"] - b["coverage_model"])
    out["rules_result"] = {
        "P1": {"rule": f"held-out coverage within {F['rules']['P1_coverage_gap_points']} points of the promise",
               "gap_points": round(gap, 2), "pass": bool(abs(gap) <= F["rules"]["P1_coverage_gap_points"])},
        "P2": {"rule": "realized cost below the rule of thumb", "saving_per_year": round(b["saving_realized_per_year"], 2),
               "pass": bool(b["saving_realized_per_year"] > 0)},
    }
    out["held_out_weeks"] = int(nw)
    out["held_out_product_weeks"] = int(len(H))
    out["scored_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "BACKTEST_RESULT.json").write_text(json.dumps(out, indent=2))
    (out_dir / "BACKTEST_REPORT.md").write_text(report_md(out, items))
    R.to_csv(out_dir / "product_weeks.csv.gz", index=False)
    return out


def report_md(out: dict, items=None) -> str:
    F = out["freeze"]; cur = F.get("currency", "$")
    L0 = str(F["rules"]["primary_lost_share"])
    lines = [f"# Backtest on {F['client']}'s own sales history", "",
             f"Rules frozen {F['written_utc']} (fingerprint {F['data_fingerprint'][:12]}), before any held-out week was scored. "
             f"Built on weeks {F['first_week']} to before {F['cutoff_week']}; tested once on the {out['held_out_weeks']} weeks after, "
             f"{out['held_out_product_weeks']:,} product-weeks across {out['products_scored']:,} products.", "",
             "## Pass rules", ""]
    for k, v in out["rules_result"].items():
        lines.append(f"- **{k} {'PASSED' if v['pass'] else 'FAILED'}:** {v['rule']} "
                     f"({', '.join(f'{a} {b}' for a, b in v.items() if a not in ('rule', 'pass'))})")
    lines += ["", f"## Result by share of short units that are lost sales (pass rules judged at {float(L0):.0%})", "",
              "| Lost share | Target | Promised coverage | Model coverage | Rule-of-thumb coverage | Model cost / yr | Rule-of-thumb cost / yr | Saving promised / yr | Saving realized / yr | Products better / worse |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for L, b in out["by_share"].items():
        lines.append(f"| {float(L):.0%} | {b['target']:.1%} | {b['promised_coverage']:.1%} | {b['coverage_model']:.1%} | "
                     f"{b['coverage_rule_of_thumb']:.1%} | {cur}{b['cost_model_per_year']:,.0f} | {cur}{b['cost_rule_of_thumb_per_year']:,.0f} | "
                     f"{cur}{b['saving_promised_per_year']:,.0f} | {cur}{b['saving_realized_per_year']:,.0f} | "
                     f"{b['products_better_off']:,} / {b['products_worse_off']:,} |")
    lines += ["", "## Read this with",
              "- Sales are not demand: weeks an item was out of stock show low sales, so coverage here is measured against what sold.",
              "- Costs use the margin and holding rate in the freeze file, agreed with the company before scoring.",
              "- Stock is treated as arriving within the week; supplier lead times are not yet modeled.",
              f"- Forecast used in held-out weeks: {out['forecast_used']}."]
    return "\n".join(lines) + "\n"
