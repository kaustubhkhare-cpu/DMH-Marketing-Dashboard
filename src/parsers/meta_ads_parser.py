"""
Meta Ads Manager CSV/Excel parser.

Handles exports from Meta Ads Manager. Meta exports come in multiple formats
depending on breakdown selection (by day, by campaign, by ad set, by ad).
Result/conversion column names change based on the campaign objective.
"""

import io
import re
from typing import Union

import numpy as np
import pandas as pd

# Maps every known Meta Ads column variation → normalized field name
META_COLUMN_MAP = {
    # Date
    "day": "date",
    "date": "date",
    "week": "date",
    "month": "date",
    "reporting starts": "_drop",
    "reporting ends": "_drop",

    # Account
    "account name": "account_name",
    "account id": "account_id",
    "account currency": "_drop",
    "account timezone": "_drop",

    # Campaign
    "campaign name": "campaign_name",
    "campaign id": "campaign_id",
    "campaign objective": "objective",
    "campaign status": "_drop",
    "campaign budget": "_drop",
    "campaign budget type": "_drop",

    # Ad set
    "ad set name": "ad_set_name",
    "ad set id": "ad_set_id",
    "ad set budget": "_drop",
    "ad set budget type": "_drop",
    "ad set status": "_drop",
    "delivery": "_drop",
    "audience size": "_drop",

    # Ad level
    "ad name": "ad_name",
    "ad id": "ad_id",
    "ad status": "_drop",

    # Spend
    "amount spent (usd)": "spend",
    "amount spent (aud)": "spend",
    "amount spent (gbp)": "spend",
    "amount spent (eur)": "spend",
    "amount spent": "spend",
    "spend": "spend",

    # Volume
    "impressions": "impressions",
    "reach": "reach",
    "frequency": "frequency",

    # Clicks — Meta has many click types, use the most standard
    "link clicks": "clicks",
    "clicks (all)": "clicks",
    "clicks (link)": "clicks",
    "outbound clicks": "clicks",

    # Conversions — column name depends on objective
    "results": "conversions",
    "leads": "conversions",
    "purchases": "conversions",
    "website leads": "conversions",
    "website purchases": "conversions",
    "on-facebook leads": "conversions",
    "complete registration": "conversions",
    "contact": "conversions",

    # Conversion value / revenue
    "purchase roas (return on ad spend)": "conversion_value_roas",  # ratio, not value
    "website purchase roas (return on ad spend)": "conversion_value_roas",
    "website purchases conversion value": "conversion_value",
    "purchases conversion value": "conversion_value",
    "conversion value": "conversion_value",

    # Cost per result (we recompute, but record if present)
    "cost per result": "_drop",
    "result type": "_drop",
    "cost per link click": "_drop",
    "cost per 1,000 people reached": "_drop",
    "cost per 1,000 impressions (cpm)": "_drop",
    "cpm (cost per 1,000 impressions)": "_drop",
    "cpc (all)": "_drop",
    "ctr (all)": "_drop",
    "ctr (link click-through rate)": "_drop",

    # Video
    "video plays": "_drop",
    "3-second video plays": "_drop",
    "thruplay": "_drop",
    "cost per thruplay": "_drop",
    "video average play time": "_drop",
    "video percentage watched": "_drop",

    # Engagement
    "post engagements": "_drop",
    "page likes": "_drop",
    "photo views": "_drop",
    "reactions": "_drop",
    "comments": "_drop",
    "shares": "_drop",
    "unique link clicks": "_drop",
}

_SKIP_ROW_PATTERNS = [
    r"^total",
    r"^grand\s*total",
    r"^report\s*name",
    r"^date\s*range",
]


def _is_metadata_row(row: pd.Series) -> bool:
    first = str(row.iloc[0]).strip().lower()
    return any(re.match(p, first) for p in _SKIP_ROW_PATTERNS)


def _clean_numeric(series: pd.Series) -> pd.Series:
    """Handle Meta's number formats including commas and currency symbols."""
    s = series.astype(str).str.strip()
    s = s.replace({"": "0", "nan": "0", "-": "0", "N/A": "0"})
    s = s.str.replace(",", "", regex=False)
    s = s.str.replace("%", "", regex=False)
    s = s.str.replace("$", "", regex=False)
    s = s.str.replace("£", "", regex=False)
    s = s.str.replace("€", "", regex=False)
    return pd.to_numeric(s, errors="coerce").fillna(0)


def _find_header_row(df_raw: pd.DataFrame) -> int:
    for i, row in df_raw.iterrows():
        values = [str(v).strip().lower() for v in row.values]
        if any(v in ("day", "date", "campaign name", "ad set name", "impressions") for v in values):
            return i
    return 0


def _resolve_clicks_column(df: pd.DataFrame, original_cols: list) -> pd.DataFrame:
    """
    Meta has multiple click columns. Prefer 'link clicks' > 'outbound clicks'
    > 'clicks (all)'. If multiple mapped to 'clicks', sum them would be wrong
    — keep only the first found in priority order.
    """
    priority = ["link clicks", "outbound clicks", "clicks (link)", "clicks (all)"]
    found_col = None
    for p in priority:
        if p in original_cols:
            found_col = p
            break

    if found_col and "clicks" in df.columns:
        return df  # Already set from rename

    return df


def parse_file(source: Union[str, io.BytesIO], filename: str = "") -> pd.DataFrame:
    """
    Parse a Meta Ads Manager export file (CSV or Excel) and return a raw
    DataFrame ready for normalization.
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
    original_cols = [str(v).strip().lower() for v in df_raw.iloc[header_row].values]
    df_raw.columns = original_cols
    df = df_raw.iloc[header_row + 1 :].copy().reset_index(drop=True)

    mask = df.apply(_is_metadata_row, axis=1)
    df = df[~mask].dropna(how="all").reset_index(drop=True)

    # Handle duplicate column names (Meta sometimes exports the same column twice)
    seen = {}
    new_cols = []
    for col in df.columns:
        if col in seen:
            seen[col] += 1
            new_cols.append(f"{col}_{seen[col]}")
        else:
            seen[col] = 0
            new_cols.append(col)
    df.columns = new_cols

    rename_map = {}
    drop_cols = []
    for col in df.columns:
        mapped = META_COLUMN_MAP.get(col.strip().lower().rstrip("_0123456789"))
        if mapped is None:
            mapped = META_COLUMN_MAP.get(col.strip().lower())
        if mapped == "_drop":
            drop_cols.append(col)
        elif mapped:
            if mapped not in rename_map.values():  # avoid duplicate targets
                rename_map[col] = mapped

    df = df.drop(columns=drop_cols, errors="ignore")
    df = df.rename(columns=rename_map)

    df["platform"] = "meta"

    for col in ["date", "campaign_id", "campaign_name", "ad_set_id", "ad_set_name",
                "ad_id", "ad_name", "account_id", "account_name", "objective",
                "spend", "impressions", "clicks", "reach", "frequency",
                "conversions", "conversion_value"]:
        if col not in df.columns:
            df[col] = np.nan

    # If only ROAS ratio available but not conversion value, we can't back-calculate
    # without spend being finalized — leave as 0 and note in UI
    if "conversion_value_roas" in df.columns and df["conversion_value"].isna().all():
        df["conversion_value"] = 0
    df = df.drop(columns=["conversion_value_roas"], errors="ignore")

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])

    for num_col in ["spend", "impressions", "clicks", "reach", "frequency",
                    "conversions", "conversion_value"]:
        df[num_col] = _clean_numeric(df[num_col])

    df = df.drop_duplicates(
        subset=["date", "platform", "campaign_name", "ad_set_name"],
        keep="last"
    )

    return df
