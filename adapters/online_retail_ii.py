"""
online_retail_ii.py: adapter for the IS3 case company (UK giftware wholesaler).

Source: Online Retail II, UCI Machine Learning Repository, dataset 502,
https://archive.ics.uci.edu/dataset/502/online+retail+ii (CC BY 4.0).
Paper: Chen, Sain & Guo (2012), https://doi.org/10.1057/dbm.2012.17

Run:  python adapters/online_retail_ii.py <path to online_retail_II.xlsx>

What it does, in order:
  1. Refuses to run unless the file's SHA-256 matches the hash recorded on
     download (data/case/online_retail_ii/SOURCE.md). A changed file stops here.
  2. Reads both sheets exactly as published (no cleaning) and tags every row
     with its sheet and its row number in the original file.
  3. SEAL: keeps only rows dated before 2010-12-01 (year 1). Year 2 rows are
     never written into this repository until the IS3 go/no-go gate passes.
  4. Writes year 1, unchanged in value, to data/case/online_retail_ii/year1_raw.csv.gz
     and records its own SHA-256 so later steps can prove they read this exact file.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "case" / "online_retail_ii"
SOURCE_SHA256 = "bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980"
SEAL = pd.Timestamp("2010-12-01")
COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def convert(xlsx: str) -> dict:
    src = Path(xlsx)
    got = sha256(src)
    if got != SOURCE_SHA256:
        raise SystemExit(f"Checksum mismatch: {got} != recorded {SOURCE_SHA256}. Not the downloaded file.")
    sheets = pd.read_excel(src, sheet_name=None, dtype={"Invoice": str, "StockCode": str, "Description": str, "Country": str})
    parts, info = [], {}
    for name, df in sheets.items():
        df = df[COLS].copy()
        df["source_sheet"] = name
        df["source_row"] = df.index + 2  # row number as seen in Excel (header is row 1)
        info[name] = {"rows": len(df), "first": str(df.InvoiceDate.min()), "last": str(df.InvoiceDate.max()),
                      "rows_on_or_after_seal": int((df.InvoiceDate >= SEAL).sum())}
        parts.append(df)
    allrows = pd.concat(parts, ignore_index=True)
    y1 = allrows[allrows.InvoiceDate < SEAL]
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / "year1_raw.csv.gz"
    y1.to_csv(out, index=False, compression={"method": "gzip", "mtime": 0})
    rec = {"source_sha256": got, "sheets": info, "total_rows": len(allrows),
           "year1_rows": len(y1), "sealed_rows": int(len(allrows) - len(y1)),
           "seal": str(SEAL.date()), "year1_file": out.name, "year1_sha256": sha256(out)}
    (OUT / "manifest.json").write_text(json.dumps(rec, indent=1))
    return rec


def load_year1() -> pd.DataFrame:
    """Read year 1 exactly as stored, after checking its hash against the manifest."""
    man = json.loads((OUT / "manifest.json").read_text())
    p = OUT / man["year1_file"]
    if sha256(p) != man["year1_sha256"]:
        raise RuntimeError("year1_raw.csv.gz does not match its recorded hash")
    df = pd.read_csv(p, dtype={"Invoice": str, "StockCode": str, "Description": str, "Country": str},
                     parse_dates=["InvoiceDate"], keep_default_na=False, na_values={"Customer ID": [""], "Description": [""]})
    if df.InvoiceDate.max() >= SEAL:
        raise RuntimeError("Sealed year-2 rows found in the year-1 file")
    return df


if __name__ == "__main__":
    print(json.dumps(convert(sys.argv[1]), indent=1))


APPROVAL = OUT / "UNSEAL_APPROVED.txt"


def load_year2(xlsx: str) -> pd.DataFrame:
    """Year 2, for the pre-registered backtest only. Refuses unless UNSEAL_APPROVED.txt exists (written only
    after Jacob approves opening the seal) and the original file matches its recorded hash.
    Drops the 2009-2010 sheet's rows dated on or after the seal (duplicates of the 2010-2011 sheet)."""
    if not APPROVAL.exists():
        raise SystemExit("Year 2 is sealed. It opens only after the go/no-go decision is recorded in UNSEAL_APPROVED.txt.")
    if sha256(Path(xlsx)) != SOURCE_SHA256:
        raise SystemExit("Checksum mismatch: not the downloaded file.")
    s2 = pd.read_excel(xlsx, sheet_name="Year 2010-2011", dtype={"Invoice": str, "StockCode": str, "Description": str, "Country": str})
    s2 = s2[COLS].copy(); s2["source_sheet"] = "Year 2010-2011"; s2["source_row"] = s2.index + 2
    return s2
