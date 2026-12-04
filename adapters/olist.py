"""
olist.py: adapter for the Olist public e-commerce data (IS3 flow-side test T1).

Source: github.com/olist/work-at-olist-data, folder datasets/ (MIT License, (c) 2019 Olist).
Files: olist_orders_dataset.csv, olist_order_items_dataset.csv, olist_sellers_dataset.csv.

Run:  python adapters/olist.py <folder with the three csv files>
Checks each file against the SHA-256 recorded at download, then stores gzip copies (values
unchanged) in data/case/olist/ with a manifest. load() re-checks the stored hashes.
"""
from __future__ import annotations

import gzip, hashlib, json, shutil, sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "case" / "olist"
RECORDED = {  # SHA-256 at download, 2026-12-04 02:00 UTC
    "olist_orders_dataset.csv": "8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf",
    "olist_order_items_dataset.csv": "4f6abdbbc94036d0df4a76fa0520c072e31a40119d70f7f370fba1e2285d2bcb",
    "olist_sellers_dataset.csv": "31eb9bd50d684526a78f2389413ce61841e97692de7b828fe7d956b534586312",
}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def convert(folder: str) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    man = {}
    for name, h in RECORDED.items():
        raw = (Path(folder) / name).read_bytes()
        if sha(raw) != h:
            raise SystemExit(f"{name}: checksum mismatch")
        with gzip.GzipFile(OUT / (name + ".gz"), "wb", mtime=0) as g:
            g.write(raw)
        man[name] = {"sha256_raw": h, "bytes": len(raw)}
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1))
    return man


def load(name: str, **kw) -> pd.DataFrame:
    man = json.loads((OUT / "manifest.json").read_text())
    raw = gzip.decompress((OUT / (name + ".gz")).read_bytes())
    if sha(raw) != man[name]["sha256_raw"]:
        raise RuntimeError(f"{name}: stored copy does not match its recorded hash")
    import io
    return pd.read_csv(io.BytesIO(raw), **kw)


if __name__ == "__main__":
    print(json.dumps(convert(sys.argv[1]), indent=1))
