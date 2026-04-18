"""Reusable KPI card components."""

import streamlit as st

from src.utils.formatters import fmt_kpi, fmt_delta_pct, METRIC_LABELS
from config import METRIC_DIRECTION, COLORS


def _delta_color(metric: str, delta_pct: float) -> str:
    """Return 'normal' (green up), 'inverse' (green down), or 'off' (neutral)."""
    direction = METRIC_DIRECTION.get(metric, "neutral")
    if direction == "neutral":
        return "off"
    if direction == "positive_higher":
        return "normal"       # green when positive
    if direction == "positive_lower":
        return "inverse"      # green when negative
    return "off"


def kpi_card(label: str, metric: str, current: float, delta_pct: float) -> None:
    """Render a single st.metric KPI card with directional delta coloring."""
    formatted_value = fmt_kpi(metric, current)
    delta_str = fmt_delta_pct(delta_pct) if delta_pct != 0 else None
    color = _delta_color(metric, delta_pct)

    st.metric(
        label=METRIC_LABELS.get(metric, label),
        value=formatted_value,
        delta=delta_str,
        delta_color=color,
    )


def kpi_row(metrics: list[str], comparison: dict, n_cols: int = 4) -> None:
    """
    Render a row of KPI cards from a compare_periods() result dict.

    Parameters
    ----------
    metrics : list of metric keys to display
    comparison : dict returned by compare_periods()
    n_cols : number of columns in the row
    """
    cols = st.columns(n_cols)
    for i, metric in enumerate(metrics):
        col = cols[i % n_cols]
        with col:
            if metric in comparison:
                data = comparison[metric]
                kpi_card(
                    label=METRIC_LABELS.get(metric, metric),
                    metric=metric,
                    current=data["current"],
                    delta_pct=data["delta_pct"],
                )
            else:
                st.metric(label=METRIC_LABELS.get(metric, metric), value="N/A")


def platform_comparison_cards(google_totals: dict, meta_totals: dict, metrics: list[str]) -> None:
    """Side-by-side Google vs Meta KPI comparison."""
    st.markdown("#### Google vs Meta")
    header_cols = st.columns([2, 1, 1])
    header_cols[0].markdown("**Metric**")
    header_cols[1].markdown(f"<span style='color:{COLORS['google']}'>**Google Ads**</span>", unsafe_allow_html=True)
    header_cols[2].markdown(f"<span style='color:{COLORS['meta']}'>**Meta Ads**</span>", unsafe_allow_html=True)

    st.divider()
    for metric in metrics:
        row_cols = st.columns([2, 1, 1])
        row_cols[0].write(METRIC_LABELS.get(metric, metric))
        g_val = google_totals.get(metric, 0)
        m_val = meta_totals.get(metric, 0)
        row_cols[1].write(fmt_kpi(metric, g_val))
        row_cols[2].write(fmt_kpi(metric, m_val))
