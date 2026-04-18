"""Number and currency formatting utilities."""

from __future__ import annotations


def fmt_currency(value: float, decimals: int = 2) -> str:
    if value >= 1_000_000:
        return f"${value/1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value/1_000:.1f}K"
    return f"${value:,.{decimals}f}"


def fmt_number(value: float, decimals: int = 0) -> str:
    if value >= 1_000_000:
        return f"{value/1_000_000:.2f}M"
    if value >= 1_000:
        return f"{value/1_000:.1f}K"
    return f"{value:,.{decimals}f}"


def fmt_pct(value: float, decimals: int = 2) -> str:
    return f"{value:.{decimals}f}%"


def fmt_multiplier(value: float, decimals: int = 2) -> str:
    return f"{value:.{decimals}f}x"


def fmt_delta_pct(delta_pct: float) -> str:
    sign = "+" if delta_pct >= 0 else ""
    return f"{sign}{delta_pct:.1f}%"


def fmt_kpi(metric: str, value: float) -> str:
    """Format a KPI value by metric name."""
    metric = metric.lower()
    if metric in ("spend", "cpc", "cpa", "conversion_value", "cpm"):
        return fmt_currency(value)
    if metric in ("ctr", "cvr", "frequency"):
        return fmt_pct(value)
    if metric == "roas":
        return fmt_multiplier(value)
    if metric in ("impressions", "clicks", "conversions", "reach"):
        return fmt_number(value)
    return f"{value:,.2f}"


METRIC_LABELS = {
    "spend": "Spend",
    "impressions": "Impressions",
    "clicks": "Clicks",
    "ctr": "CTR",
    "cpc": "CPC",
    "conversions": "Conversions",
    "cpa": "CPA",
    "conversion_value": "Revenue",
    "roas": "ROAS",
    "cpm": "CPM",
    "frequency": "Frequency",
    "cvr": "Conv. Rate",
    "reach": "Reach",
}
