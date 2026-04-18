"""
Common normalized schema and transformation utilities.

All data entering the system must pass through `to_normalized()`.
Downstream code can assume these exact column names and dtypes.
"""

import pandas as pd
import numpy as np

NORMALIZED_COLUMNS = [
    "date",             # datetime64[ns]
    "platform",         # str: "google" | "meta"
    "campaign_id",      # str
    "campaign_name",    # str
    "ad_set_id",        # str
    "ad_set_name",      # str
    "ad_id",            # str (nullable)
    "ad_name",          # str (nullable)
    "account_id",       # str (nullable)
    "account_name",     # str (nullable)
    "objective",        # str (nullable)
    "spend",            # float64 — USD
    "impressions",      # float64 (stored as float to handle partial days)
    "clicks",           # float64
    "reach",            # float64 (Meta only; NaN for Google)
    "frequency",        # float64 (Meta only; NaN for Google)
    "conversions",      # float64
    "conversion_value", # float64 — revenue attributed
]

NUMERIC_COLUMNS = ["spend", "impressions", "clicks", "reach", "frequency",
                   "conversions", "conversion_value"]

STRING_COLUMNS = ["platform", "campaign_id", "campaign_name", "ad_set_id",
                  "ad_set_name", "ad_id", "ad_name", "account_id",
                  "account_name", "objective"]


def to_normalized(df: pd.DataFrame) -> pd.DataFrame:
    """
    Enforce the normalized schema on a parsed DataFrame.
    Returns a clean DataFrame with exactly NORMALIZED_COLUMNS, correct dtypes,
    and no rows with zero spend AND zero impressions.
    """
    out = pd.DataFrame()

    out["date"] = pd.to_datetime(df.get("date", pd.NaT), errors="coerce")

    for col in STRING_COLUMNS:
        raw = df.get(col, pd.Series(dtype=str))
        out[col] = raw.astype(str).str.strip().replace({"nan": "", "None": "", "<NA>": ""})

    for col in NUMERIC_COLUMNS:
        raw = df.get(col, pd.Series(0.0, index=df.index))
        out[col] = pd.to_numeric(raw, errors="coerce").fillna(0.0)

    # Drop rows that are truly empty (no spend, no impressions)
    out = out[~((out["spend"] == 0) & (out["impressions"] == 0))].copy()

    # Drop rows with unparseable dates
    out = out.dropna(subset=["date"]).reset_index(drop=True)

    # Reorder to canonical column order
    out = out[NORMALIZED_COLUMNS]

    return out


def validate(df: pd.DataFrame) -> tuple[bool, list[str]]:
    """
    Validate a normalized DataFrame. Returns (is_valid, list_of_errors).
    """
    errors = []

    missing = [c for c in NORMALIZED_COLUMNS if c not in df.columns]
    if missing:
        errors.append(f"Missing columns: {missing}")

    if df.empty:
        errors.append("No data rows after cleaning. Check file format.")

    if "date" in df.columns and df["date"].isna().all():
        errors.append("All date values failed to parse. Verify date column format (YYYY-MM-DD expected).")

    if "platform" in df.columns:
        bad_platforms = df[~df["platform"].isin(["google", "meta"])]["platform"].unique()
        if len(bad_platforms) > 0:
            errors.append(f"Unexpected platform values: {bad_platforms}")

    if "spend" in df.columns and (df["spend"] < 0).any():
        errors.append("Negative spend values found.")

    return len(errors) == 0, errors


def merge_uploads(existing: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """
    Merge new upload into existing data. Newer upload wins on same
    (date, platform, campaign_name, ad_set_name) key.
    """
    if existing.empty:
        return new

    combined = pd.concat([existing, new], ignore_index=True)
    combined = combined.drop_duplicates(
        subset=["date", "platform", "campaign_name", "ad_set_name"],
        keep="last"
    )
    return combined.sort_values("date").reset_index(drop=True)
