"""Standing checks on the IS3 case-company data room. Run: python tests/test_is3_data.py

1. The year-1 file matches the hash recorded when it was made (nothing edited since).
2. The seal holds: no row on or after 2010-12-01 anywhere in the repository's case data.
3. Every raw row has exactly one fate, and kept + removed = raw, rule by rule, matching the audit record.
4. Re-running the cleaning rules from scratch gives the same fates (the audit is reproducible).
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
import pandas as pd  # noqa: E402
import online_retail_ii as ORI  # noqa: E402

checks = []
def check(name, ok, detail=""):
    checks.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")

man = json.loads((ORI.OUT / "manifest.json").read_text())
check("year-1 file hash", ORI.sha256(ORI.OUT / man["year1_file"]) == man["year1_sha256"], man["year1_sha256"][:16])
df = ORI.load_year1()
check("seal: no year-2 rows", df.InvoiceDate.max() < ORI.SEAL, str(df.InvoiceDate.max()))
inv = pd.read_csv(ORI.OUT / "derived" / "invoices.csv.gz", parse_dates=["t"])
check("seal: derived invoices are year 1 only", inv.t.max() < ORI.SEAL)
check("row count matches manifest", len(df) == man["year1_rows"], f"{len(df):,}")
fate = pd.read_csv(ORI.OUT / "derived" / "row_fate.csv.gz")
check("one fate per raw row, same order", len(fate) == len(df) and (fate.source_row.values == df.source_row.values).all())
A = json.loads((ROOT / "results" / "is3_year1_audit.json").read_text())
vc = fate.fate.value_counts()
rule_ok = all(int(vc.get(r["rule"].split(" ")[0], 0)) == r["removed"] for r in A["cleaning_log"])
check("each rule's removed count matches the audit record", rule_ok)
check("kept + removed = raw", int(vc.sum()) == len(df) and int(vc.get("kept", 0)) == A["kept_sales_lines"],
      f"{int(vc.get('kept', 0)):,} + {int(vc.sum() - vc.get('kept', 0)):,} = {len(df):,}")
kept = df[fate.fate.values == "kept"]
check("N1: product count after uppercasing matches audit", kept.StockCode.str.upper().nunique() == A["skus_total"],
      f"{kept.StockCode.nunique():,} raw codes -> {kept.StockCode.str.upper().nunique():,} products")
sys.path.insert(0, str(ROOT / "analysis"))
import is3_clean  # noqa: E402
check("shared cleaning function reproduces every year-1 fate", (is3_clean.clean(df).values == fate.fate.values).all())
if ORI.APPROVAL.exists():
    check("seal lifted only by a recorded decision", "Jacob" in ORI.APPROVAL.read_text(), ORI.APPROVAL.read_text().splitlines()[0])
else:
    try:
        ORI.load_year2("/nonexistent.xlsx"); sealed_ok = False
    except SystemExit as e:
        sealed_ok = "sealed" in str(e)
    check("year-2 loader refuses while sealed", sealed_ok)
check("no year-2 raw rows stored in the repository", not any(p_.name.startswith("year2") for p_ in ORI.OUT.rglob("*")))
before = (ORI.OUT / "derived" / "row_fate.csv.gz").read_bytes()
subprocess.run([sys.executable, str(ROOT / "analysis" / "is3_year1_audit.py")], check=True, capture_output=True)
check("audit is reproducible (identical fates on re-run)", (ORI.OUT / "derived" / "row_fate.csv.gz").read_bytes() == before)
print(f"{sum(checks)}/{len(checks)} data-room checks passed")
raise SystemExit(0 if all(checks) else 1)
