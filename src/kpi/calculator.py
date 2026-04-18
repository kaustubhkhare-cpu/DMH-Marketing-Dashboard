"""
KPI calculation engine.

All KPIs are derived at query time — never stored. This module provides:
- compute_kpis(): add derived metric columns to any aggregated DataFrame
- aggregate(): roll up row-level data to a chosen granularity
- compare_periods(): produce current vs previous period delta tables
- top/bottom campaign helpers for ranking tables
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# ── Derived metric computation ────────────────────────────────────────────────

def safe_div(a: pd.Series | float, b: pd.Series | float, fill: float = 0.0):
    """Division that returns `fill` wherever denominator is zero or NaN."""
    with np.errstate(divide="ignore", invalid="ignore"):
        result = np.where(
            (pd.to_numeric(b, errors="coerce").fillna(0) == 0),
            fill,
            pd.to_numeric(a, errors="coerce").fillna(0) / pd.to_numeric(b, errors="coerce").fillna(1),
        )
    return result


def compute_kpis(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add derived KPI columns to any DataFrame that has the base aggregated columns:
    spend, impressions, clicks, conversions, conversion_value.
    reach and frequency are passed through unchanged (Meta only).
    """
    df = df.copy()

    df["ctr"] = safe_div(df["clicks"] * 100, df["impressions"])
    df["cpc"] = safe_div(df["spend"], df["clicks"])
    df["cpa"] = safe_div(df["spend"], df["conversions"])
    df["roas"] = safe_div(df["conversion_value"], df["spend"])
    df["cpm"] = safe_div(df["spend"] * 1000, df["impressions"])
    df["cvr"] = safe_div(df["conversions"] * 100, df["clicks"])

    return df


# ── Aggregation helpers ───────────────────────────────────────────────────────

_ADDITIVE = ["spend", "impressions", "clicks", "conversions", "conversion_value", "reach"]
_WEIGHTED = ["frequency"]  # frequency = impressions / reach (recomputed after sum)


def _agg_dict() -> dict:
    return {
        "spend": "sum",
        "impressions": "sum",
        "clicks": "sum",
        "conversions": "sum",
        "conversion_value": "sum",
        "reach": "sum",
    }


def aggregate(
    df: pd.DataFrame,
    group_by: list[str],
    platform: str | None = None,
    date_range: tuple | None = None,
) -> pd.DataFrame:
    """
    Aggregate raw normalized data grouped by `group_by` columns.
    Automatically appends derived KPIs.

    Parameters
    ----------
    df : normalized DataFrame from storage
    group_by : list of column names to group by, e.g. ["date", "campaign_name"]
    platform : "google" | "meta" | None (both)
    date_range : (start_date, end_date) tuple of date-like objects
    """
    filtered = df.copy()

    if platform:
        filtered = filtered[filtered["platform"] == platform]

    if date_range:
        start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
        filtered = filtered[
            (filtered["date"] >= start) & (filtered["date"] <= end)
        ]

    if filtered.empty:
        return pd.DataFrame()

    # Ensure numeric cols are float
    for col in _ADDITIVE:
        if col in filtered.columns:
            filtered[col] = pd.to_numeric(filtered[col], errors="coerce").fillna(0)

    agg = _agg_dict()
    existing_agg = {k: v for k, v in agg.items() if k in filtered.columns}

    # Carry through string dimensions if they are in group_by
    result = filtered.groupby(group_by, as_index=False).agg(existing_agg)

    # Recompute frequency from summed impressions / summed reach
    if "reach" in result.columns and "impressions" in result.columns:
        result["frequency"] = safe_div(result["impressions"], result["reach"])
    else:
        result["frequency"] = np.nan

    result = compute_kpis(result)
    return result


# ── Period helpers ────────────────────────────────────────────────────────────

def get_period_totals(df: pd.DataFrame, date_range: tuple, platform: str | None = None) -> dict:
    """
    Return a single-row dict of summed/computed KPIs for a date range.
    """
    agged = aggregate(df, group_by=["platform"] if not platform else ["date"],
                      platform=platform, date_range=date_range)

    if agged.empty:
        return _empty_kpi_dict()

    totals = {
        "spend": agged["spend"].sum(),
        "impressions": agged["impressions"].sum(),
        "clicks": agged["clicks"].sum(),
        "conversions": agged["conversions"].sum(),
        "conversion_value": agged["conversion_value"].sum(),
        "reach": agged["reach"].sum() if "reach" in agged else 0,
    }
    totals["frequency"] = safe_div(totals["impressions"], totals["reach"]) if totals["reach"] else 0
    totals["ctr"] = safe_div(totals["clicks"] * 100, totals["impressions"])
    totals["cpc"] = safe_div(totals["spend"], totals["clicks"])
    totals["cpa"] = safe_div(totals["spend"], totals["conversions"])
    totals["roas"] = safe_div(totals["conversion_value"], totals["spend"])
    totals["cpm"] = safe_div(totals["spend"] * 1000, totals["impressions"])
    totals["cvr"] = safe_div(totals["conversions"] * 100, totals["clicks"])
    return totals


def _empty_kpi_dict() -> dict:
    return {k: 0.0 for k in [
        "spend", "impressions", "clicks", "conversions", "conversion_value",
        "reach", "frequency", "ctr", "cpc", "cpa", "roas", "cpm", "cvr"
    ]}


def compare_periods(
    df: pd.DataFrame,
    current_range: tuple,
    previous_range: tuple,
    platform: str | None = None,
) -> dict:
    """
    Return a dict with keys: current, previous, delta, delta_pct for each KPI.
    """
    current = get_period_totals(df, current_range, platform)
    previous = get_period_totals(df, previous_range, platform)

    result = {}
    for metric in current:
        cur = float(current[metric])
        prev = float(previous[metric])
        delta = cur - prev
        delta_pct = safe_div(delta * 100, abs(prev)) if prev != 0 else 0.0
        result[metric] = {
            "current": cur,
            "previous": prev,
            "delta": delta,
            "delta_pct": float(delta_pct),
        }
    return result


# ── Date range builders ───────────────────────────────────────────────────────

def build_period_ranges(latest_date: pd.Timestamp) -> dict:
    """
    Given the most recent date in the data, build comparison period pairs.
    Returns a dict with keys: daily, weekly, monthly
    Each value is (current_range, previous_range) tuple of (start, end).
    """
    d = pd.Timestamp(latest_date).normalize()

    daily_cur = (d, d)
    daily_prev = (d - pd.Timedelta(days=1), d - pd.Timedelta(days=1))

    weekly_cur = (d - pd.Timedelta(days=6), d)
    weekly_prev = (d - pd.Timedelta(days=13), d - pd.Timedelta(days=7))

    # Month-to-date vs same span in prior month
    month_start = d.replace(day=1)
    days_elapsed = (d - month_start).days
    prev_month_end = month_start - pd.Timedelta(days=1)
    prev_month_start = prev_month_end.replace(day=1)
    prev_month_equivalent_end = prev_month_start + pd.Timedelta(days=days_elapsed)

    monthly_cur = (month_start, d)
    monthly_prev = (prev_month_start, prev_month_equivalent_end)

    return {
        "daily": (daily_cur, daily_prev),
        "weekly": (weekly_cur, weekly_prev),
        "monthly": (monthly_cur, monthly_prev),
    }


# ── Campaign ranking helpers ──────────────────────────────────────────────────

def top_campaigns(
    df: pd.DataFrame,
    date_range: tuple,
    platform: str | None = None,
    sort_by: str = "spend",
    n: int = 10,
) -> pd.DataFrame:
    agged = aggregate(df, group_by=["platform", "campaign_name"],
                      platform=platform, date_range=date_range)
    if agged.empty:
        return pd.DataFrame()
    return agged.nlargest(n, sort_by).reset_index(drop=True)


def bottom_campaigns(
    df: pd.DataFrame,
    date_range: tuple,
    platform: str | None = None,
    sort_by: str = "roas",
    min_spend: float = 10.0,
    n: int = 10,
) -> pd.DataFrame:
    agged = aggregate(df, group_by=["platform", "campaign_name"],
                      platform=platform, date_range=date_range)
    if agged.empty:
        return pd.DataFrame()
    filtered = agged[agged["spend"] >= min_spend]
    if filtered.empty:
        return pd.DataFrame()
    return filtered.nsmallest(n, sort_by).reset_index(drop=True)


def campaign_daily_trend(
    df: pd.DataFrame,
    campaign_name: str,
    date_range: tuple,
) -> pd.DataFrame:
    """Daily trend for a single campaign (both platforms)."""
    filtered = df[df["campaign_name"] == campaign_name]
    return aggregate(filtered, group_by=["date", "platform"], date_range=date_range)


def daily_platform_trend(
    df: pd.DataFrame,
    date_range: tuple,
    platform: str | None = None,
) -> pd.DataFrame:
    """Daily aggregated trend, optionally filtered to one platform."""
    return aggregate(df, group_by=["date"], platform=platform, date_range=date_range)
