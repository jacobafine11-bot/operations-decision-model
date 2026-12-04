"""is3_clean.py: the year-1 audit's cleaning rules as one function, so year 2 is cleaned by exactly the
same rules in the same order. Must reproduce every year-1 fate (checked in tests/test_is3_data.py)."""
from __future__ import annotations

import re
import pandas as pd

NONPROD = {"POST", "DOT", "M", "BANK CHARGES", "ADJUST", "ADJUST2", "D", "C2", "AMAZONFEE", "TEST001", "TEST002", "S", "B", "CRUK", "PADS"}


def _nonprod(c) -> bool:
    c = str(c).upper()
    return c in NONPROD or c.startswith("GIFT_") or c.startswith("TEST") or not re.match(r"^\d", c)


def clean(df: pd.DataFrame) -> pd.Series:
    """Returns the fate of every row (index-aligned): 'kept' or R1/R2/R4/R6 (R3/R5 if they ever occur)."""
    fate = pd.Series("kept", index=df.index)
    w = df.copy()
    dup = w.duplicated(subset=["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"], keep="first")
    fate[w.index[dup]] = "R1"; w = w[~dup].copy()
    w["StockCode"] = w.StockCode.str.upper()                       # N1 (recode, no removal)
    m = w.StockCode.map(_nonprod); fate[w.index[m]] = "R2"; w = w[~m]
    m = w.Invoice.str.startswith("A"); fate[w.index[m]] = "R3"; w = w[~m]
    m = w.Price <= 0; fate[w.index[m]] = "R4"; w = w[~m]
    canc = w.Invoice.str.startswith("C")
    m = (w.Quantity <= 0) & ~canc; fate[w.index[m]] = "R5"; w = w[~m]
    fate[w.index[w.Invoice.str.startswith("C")]] = "R6"
    return fate
