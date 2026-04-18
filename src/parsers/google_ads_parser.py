"""
Google Ads CSV/Excel parser.

Handles the various export formats from Google Ads UI and Google Ads Editor.
Google exports often include summary rows, dashes for zero values, and column
names that vary slightly between report types.
"""

import io
import re
from typing import Union

import numpy as np
import pandas as pd

# Maps every known Google Ads column variation → normalized field name
GOOGLE_COLUMN_MAP = {
    # Date
    "day": "date",
    "date": "date",
    "week": "date",
    "month": "date",

    # Account
    "account": "account_name",
    "account name": "account_name",
    "account id": "account_id",
    "currency code": "_drop",
    "time zone": "_drop",

    # Campaign
    "campaign": "campaign_name",
    "campaign name": "campaign_name",
    "campaign id": "campaign_id",
    "campaign type": "objective",
    "campaign subtype": "_drop",
    "campaign status": "_drop",
    "budget": "_drop",
    "budget type": "_drop",

    # Ad group
    "ad group": "ad_set_name",
    "ad group name": "ad_set_name",
    "ad group id": "ad_set_id",
    "ad group status": "_drop",
    "ad group type": "_drop",

    # Ad level
    "ad": "ad_name",
    "ad id": "ad_id",
    "ad name": "ad_name",
    "ad type": "_drop",
    "ad status": "_drop",
    "final url": "_drop",
    "description line 1": "_drop",
    "description line 2": "_drop",
    "headline": "_drop",

    # Keyword
    "keyword": "_drop",
    "keyword id": "_drop",
    "keyword match type": "_drop",

    # Spend
    "cost": "spend",
    "cost (usd)": "spend",
    "cost ($)": "spend",
    "total cost": "spend",

    # Volume
    "impr.": "impressions",
    "impressions": "impressions",
    "clicks": "clicks",

    # Conversions
    "conversions": "conversions",
    "conv.": "conversions",
    "all conv.": "conversions",
    "all conversions": "conversions",
    "conv. value": "conversion_value",
    "all conv. value": "conversion_value",
    "conversion value": "conversion_value",
    "all conversion value": "conversion_value",
    "conv. value / cost": "_drop",

    # Derived metrics (present in exports, we recompute from raw)
    "ctr": "_drop",
    "avg. cpc": "_drop",
    "avg. cpm": "_drop",
    "avg. cpv": "_drop",
    "cost / conv.": "_drop",
    "conv. rate": "_drop",
    "search impr. share": "_drop",
    "search lost is (budget)": "_drop",
    "search lost is (rank)": "_drop",
    "quality score": "_drop",
    "view rate": "_drop",
    "views": "_drop",
}

# Rows whose first cell matches these patterns are metadata/summary, not data
_SKIP_ROW_PATTERNS = [
    r"^google\s*ads",
    r"^account\s*:",
    r"^currency\s*:",
    r"^report\s*name",
    r"^date\s*range",
    r"^total",
    r"^grand\s*total",
    r"^all\s*campaigns",
]


def _is_metadata_row(row: pd.Series) -> bool:
    first = str(row.iloc[0]).strip().lower()
    return any(re.match(p, first) for p in _SKIP_ROW_PATTERNS)


def _clean_numeric(series: pd.Series) -> pd.Series:
    """Convert Google's formatted numbers ('1,234', '--', '<1') to float."""
    s = series.astype(str).str.strip()
    s = s.replace({"--": "0", "<1": "0.5", "": "0"})
    s = s.str.replace(",", "", regex=False)
    s = s.str.replace("%", "", regex=False)
    s = s.str.replace("$", "", regex=False)
    return pd.to_numeric(s, errors="coerce").fillna(0)


def _find_header_row(df_raw: pd.DataFrame) -> int:
    """Scan rows top-down to find the actual header (contains 'Campaign' or 'Day')."""
    for i, row in df_raw.iterrows():
        values = [str(v).strip().lower() for v in row.values]
        if any(v in ("day", "date", "campaign", "campaign name") for v in values):
            return i
    return 0


def parse_file(source: Union[str, io.BytesIO], filename: str = "") -> pd.DataFrame:
    """
    Parse a Google Ads export file (CSV or Excel) and return a raw DataFrame
    with columns matching GOOGLE_COLUMN_MAP keys (lowercased).

    The caller is responsible for calling normalizer.schema.to_normalized() after this.
    """
    ext = filename.lower().split(".")[-1] if filename else "csv"

    if ext in ("xlsx", "xls"):
        df_raw = pd.read_excel(source, header=None, dtype=str)
    else:
        try:
            df_raw = pd.read_csv(source, header=None, dtype=str, encoding="utf-8")
        except UnicodeDecodeError:
            if hasattr(source, "seek"):
                source.seek(0)
            df_raw = pd.read_csv(source, header=None, dtype=str, encoding="latin-1")

    header_row = _find_header_row(df_raw)
    df_raw.columns = [str(v).strip().lower() for v in df_raw.iloc[header_row].values]
    df = df_raw.iloc[header_row + 1 :].copy()
    df = df.reset_index(drop=True)

    # Drop metadata/summary rows
    mask = df.apply(_is_metadata_row, axis=1)
    df = df[~mask].copy()

    # Remove completely empty rows
    df = df.dropna(how="all").reset_index(drop=True)

    # Map columns
    rename_map = {}
    drop_cols = []
    for col in df.columns:
        mapped = GOOGLE_COLUMN_MAP.get(col.strip().lower())
        if mapped == "_drop":
            drop_cols.append(col)
        elif mapped:
            rename_map[col] = mapped

    df = df.drop(columns=drop_cols, errors="ignore")
    df = df.rename(columns=rename_map)

    # Add platform tag
    df["platform"] = "google"

    # Ensure all normalized columns exist
    for col in ["date", "campaign_id", "campaign_name", "ad_set_id", "ad_set_name",
                "ad_id", "ad_name", "account_id", "account_name", "objective",
                "spend", "impressions", "clicks", "reach", "frequency",
                "conversions", "conversion_value"]:
        if col not in df.columns:
            df[col] = np.nan

    # Type coercions
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])

    for num_col in ["spend", "impressions", "clicks", "conversions", "conversion_value"]:
        df[num_col] = _clean_numeric(df[num_col])

    # Google Ads doesn't have reach/frequency — keep as NaN
    df["reach"] = np.nan
    df["frequency"] = np.nan

    # Deduplicate identical rows (can happen with merged sheets)
    df = df.drop_duplicates(
        subset=["date", "platform", "campaign_name", "ad_set_name"],
        keep="last"
    )

    return df
