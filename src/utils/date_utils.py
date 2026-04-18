"""Date range helpers for period comparisons."""

from __future__ import annotations

import pandas as pd


def get_latest_date(df: pd.DataFrame) -> pd.Timestamp | None:
    if df.empty or "date" not in df.columns:
        return None
    return df["date"].max()


def build_period_ranges(latest_date: pd.Timestamp) -> dict:
    """
    Given the most recent date in the dataset, return comparison ranges for
    daily, last-7-days, and month-to-date periods.

    Returns
    -------
    dict with keys "daily", "weekly", "monthly"
    Each value is ((cur_start, cur_end), (prev_start, prev_end))
    """
    d = pd.Timestamp(latest_date).normalize()

    daily_cur = (d, d)
    daily_prev = (d - pd.Timedelta(days=1), d - pd.Timedelta(days=1))

    weekly_cur = (d - pd.Timedelta(days=6), d)
    weekly_prev = (d - pd.Timedelta(days=13), d - pd.Timedelta(days=7))

    month_start = d.replace(day=1)
    days_elapsed = (d - month_start).days
    prev_month_end_full = month_start - pd.Timedelta(days=1)
    prev_month_start = prev_month_end_full.replace(day=1)
    prev_month_equiv_end = prev_month_start + pd.Timedelta(days=days_elapsed)

    monthly_cur = (month_start, d)
    monthly_prev = (prev_month_start, prev_month_equiv_end)

    return {
        "daily": (daily_cur, daily_prev),
        "weekly": (weekly_cur, weekly_prev),
        "monthly": (monthly_cur, monthly_prev),
    }


def format_date_range(start: pd.Timestamp, end: pd.Timestamp) -> str:
    if start == end:
        return start.strftime("%b %d, %Y")
    if start.year == end.year and start.month == end.month:
        return f"{start.strftime('%b %d')} – {end.strftime('%d, %Y')}"
    return f"{start.strftime('%b %d')} – {end.strftime('%b %d, %Y')}"


def period_label(period_key: str) -> str:
    return {"daily": "Today", "weekly": "Last 7 Days", "monthly": "Month-to-Date"}.get(
        period_key, period_key.title()
    )
