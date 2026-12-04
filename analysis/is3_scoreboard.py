"""is3_scoreboard.py: one table of every IS3 test, read from results/ (used by the portal and the site)."""
import json
from pathlib import Path

R = Path(__file__).resolve().parents[1] / "results"


def _j(name):
    p = R / name
    return json.loads(p.read_text()) if p.exists() else None


def scoreboard() -> dict:
    d11, t1, t2, t3a, t3b, b2, dec, bt = (_j(n) for n in ("is3_d11_test.json", "is3_t1_olist.json", "is3_t2_forecast.json", "is3_t3a_psa.json",
                                                          "is3_t3b_lookalike.json", "is3_b2.json", "is3_decision.json", "is3_backtest.json"))
    rows = [
        ["Step 1", "Year-1 audit: is invoice time the order time? do stockouts hide demand?", "2 critical checks", "Answered: yes (with caveat); yes, handled", "audit"],
        ["Step 2a", "D11 compound stock rule, later weeks of year 1", "Gated", f"{d11['passed']} of 6 passed", "pass"],
        ["Stage B T1", "Olist: does handling time grow with volume like a queue?", "Gated", f"{t1['passed']} of 3 (third is technical only): queue not supported", "fail"],
        ["Stage B T2", "Forecasting: window mean vs level-adjusted vs LightGBM, in money", "Selection rule", f"LightGBM selected ({t2['selection']['ml_saving_vs_best_simple']:.1%} cheaper)", "pass"],
        ["Stage B T3a", "Hour-by-hour queue method (PSA) vs simulation", "Gated", f"{t3a['passed']} of 3: year mean within {t3a['main']['psa_err']:+.1%}; months 8 of 12", "fail"],
        ["Stage B T3b", "Lookalike company, full inventory pipeline", "Gated", f"{t3b['passed']} of 3: wrong target, short size history", "fail"],
        ["Stage B2", "Fixes D13-D15 on a fresh lookalike", "Gated", f"{b2['passed']} of 3: value within 7% of truth; cost still {b2['fresh_lookalike_seed_20261205']['v3']['gap_vs_oracle'] + 1:.1f}x the oracle", "fail"],
        ["Stage B T4", "Practice backtest inside year 1", "Not gated", "Inventory within 0.5 to 2.9 points by month; monthly volume from recent level missed -20% to -45%", "info"],
        ["Stage C", "Year-2 backtest, B1 to B7", "Gated", (f"{bt['passed']} of 7 passed: cost -50%, coverage 98.7% vs 99.3% predicted, saving 49% of the promise" if bt else "Sealed: rules committed, code dry-run; waiting for the go/no-go decision"), "pass" if bt and bt["passed"] == 7 else ("fail" if bt else "info")],
    ]
    ranked = dec["ranked_base_case"] if dec else []
    return {"rows": rows, "ranked": ranked, "lost_sales_sweep": dec["inventory"]["lost_sales_sweep"] if dec else [],
            "backtest": bt}
