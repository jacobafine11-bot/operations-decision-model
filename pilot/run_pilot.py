"""
run_pilot.py: the whole pilot from a client's export, on your own computer or in Colab.

  1) check the export:    python pilot/run_pilot.py check  clients/acme/sales.xlsx
  2) freeze the rules:    python pilot/run_pilot.py freeze clients/acme/sales.xlsx --margin 0.30 --hold 0.25 --client "Acme Supply"
  3) score, once:         python pilot/run_pilot.py score  clients/acme/sales.xlsx

Outputs go next to the export in clients/<name>/out/. The clients/ folder is git-ignored: client data never
goes into the code repository. Customer names are hashed on read and never written out.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as BT  # noqa: E402
import intake as IN  # noqa: E402


def _load(a):
    cols = json.loads(a.columns) if a.columns else None
    lines, rep = IN.read_export(a.export, layout=a.layout, columns=cols, salt=a.salt)
    return lines, rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["check", "freeze", "score"])
    ap.add_argument("export")
    ap.add_argument("--layout", default="auto", choices=["auto", "qbo", "qbd", "netsuite", "generic"])
    ap.add_argument("--columns", help='JSON map, e.g. {"item": "Part #", "qty": "Ship Qty"}')
    ap.add_argument("--salt", default="pilot", help="secret word mixed into customer hashes; keep it per client")
    ap.add_argument("--margin", type=float); ap.add_argument("--hold", type=float)
    ap.add_argument("--holdout-weeks", type=int, default=26)
    ap.add_argument("--primary-lost-share", type=float, default=0.5)
    ap.add_argument("--client", default="client"); ap.add_argument("--currency", default="$")
    a = ap.parse_args(argv)
    out = Path(a.export).resolve().parent / "out"; out.mkdir(exist_ok=True)
    lines, rep = _load(a)
    (out / "DATA_HEALTH.json").write_text(json.dumps(rep.to_dict(), indent=2))
    print(rep.summary())
    if rep.fatal:
        sys.exit("The export did not pass the data check. Fix the issues above or send a sample to look at.")
    if a.step == "freeze":
        if a.margin is None or a.hold is None:
            sys.exit("--margin and --hold are required for freeze (agree them with the company first)")
        p = BT.freeze(lines, out, margin=a.margin, hold_rate=a.hold, holdout_weeks=a.holdout_weeks, client=a.client,
                      rules={"primary_lost_share": a.primary_lost_share})
        F = json.loads(p.read_text()); F.pop("freeze_hash")
        F["currency"] = a.currency
        import hashlib
        F["freeze_hash"] = hashlib.sha256(json.dumps(F, sort_keys=True).encode()).hexdigest()
        p.write_text(json.dumps(F, indent=2))
        print(f"Rules frozen in {p}. Held-out weeks start {F['cutoff_week']}. Nothing has been scored.")
    elif a.step == "score":
        res = BT.run(lines, out / "FREEZE.json", out)
        print((out / "BACKTEST_REPORT.md").read_text())
        print(f"Saved: {out}/BACKTEST_RESULT.json, BACKTEST_REPORT.md, product_weeks.csv.gz")


if __name__ == "__main__":
    main()
