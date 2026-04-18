"""Overview page — blended performance across all platforms."""

import streamlit as st
import pandas as pd

from src.storage.store import load_data, get_date_range
from src.kpi.calculator import (
    compare_periods, daily_platform_trend, top_campaigns, aggregate
)
from src.utils.date_utils import build_period_ranges, format_date_range, period_label
from src.utils.formatters import fmt_currency, fmt_number, METRIC_LABELS
from components.kpi_cards import kpi_row, platform_comparison_cards
from components.charts import (
    spend_trend, conversions_trend, spend_distribution_pie,
    scatter_spend_vs_conversions, kpi_trend,
)

st.set_page_config(page_title="Overview | DMH Dashboard", layout="wide", page_icon="📊")

st.markdown("""
<style>
[data-testid="stMetricValue"] { font-size: 1.6rem !important; font-weight: 700; }
[data-testid="stMetricDelta"] { font-size: 0.85rem !important; }
[data-testid="stMetricLabel"] { font-size: 0.8rem !important; color: #8B949E; }
.section-header { color: #8B949E; font-size: 0.75rem; text-transform: uppercase;
                  letter-spacing: 0.08em; margin-bottom: 0.5rem; }
</style>
""", unsafe_allow_html=True)

st.title("📊 Overview")

# ── Load data ─────────────────────────────────────────────────────────────────
df = load_data()

if df.empty:
    st.info("No data yet. Go to **Upload Data** to load your first Google Ads or Meta Ads report.")
    st.stop()

earliest, latest = get_date_range()
periods = build_period_ranges(latest)

# ── Period selector ───────────────────────────────────────────────────────────
col_period, col_platform, _ = st.columns([2, 2, 6])
with col_period:
    period_key = st.selectbox("Period", ["daily", "weekly", "monthly"],
                               format_func=period_label, key="ov_period")
with col_platform:
    platform_filter = st.selectbox("Platform", ["All", "Google Ads", "Meta Ads"],
                                    key="ov_platform")

platform_map = {"All": None, "Google Ads": "google", "Meta Ads": "meta"}
selected_platform = platform_map[platform_filter]

cur_range, prev_range = periods[period_key]
comparison = compare_periods(df, cur_range, prev_range, platform=selected_platform)

st.caption(
    f"**{period_label(period_key)}**: {format_date_range(*cur_range)}  "
    f"vs  **Previous**: {format_date_range(*prev_range)}"
)

st.divider()

# ── KPI Row 1: Volume ─────────────────────────────────────────────────────────
st.markdown('<p class="section-header">Volume</p>', unsafe_allow_html=True)
kpi_row(["spend", "impressions", "clicks", "conversions"], comparison, n_cols=4)

st.markdown("")

# ── KPI Row 2: Efficiency ─────────────────────────────────────────────────────
st.markdown('<p class="section-header">Efficiency</p>', unsafe_allow_html=True)
kpi_row(["ctr", "cpc", "cpa", "roas"], comparison, n_cols=4)

st.markdown("")

# ── KPI Row 3: Revenue + reach ────────────────────────────────────────────────
st.markdown('<p class="section-header">Revenue & Reach</p>', unsafe_allow_html=True)
kpi_row(["conversion_value", "cpm", "cvr", "reach"], comparison, n_cols=4)

st.divider()

# ── Charts ────────────────────────────────────────────────────────────────────
chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    # Daily spend trend for full data range
    trend_df = daily_platform_trend(df, date_range=(earliest, latest),
                                    platform=selected_platform)
    if not trend_df.empty and "platform" not in trend_df.columns:
        trend_df["platform"] = selected_platform or "all"
    # Re-aggregate by date + platform for split view
    if selected_platform is None:
        trend_split = aggregate(df, group_by=["date", "platform"],
                                date_range=(earliest, latest))
    else:
        trend_split = aggregate(df, group_by=["date"], platform=selected_platform,
                                date_range=(earliest, latest))
        trend_split["platform"] = selected_platform

    st.plotly_chart(
        spend_trend(trend_split, split_platform=(selected_platform is None)),
        use_container_width=True
    )

with chart_col2:
    if selected_platform is None:
        conv_split = aggregate(df, group_by=["date", "platform"],
                               date_range=(earliest, latest))
    else:
        conv_split = aggregate(df, group_by=["date"], platform=selected_platform,
                               date_range=(earliest, latest))
        conv_split["platform"] = selected_platform

    st.plotly_chart(
        conversions_trend(conv_split, split_platform=(selected_platform is None)),
        use_container_width=True
    )

chart_col3, chart_col4 = st.columns(2)

with chart_col3:
    if selected_platform is None:
        pie_df = aggregate(df, group_by=["platform"], date_range=cur_range)
    else:
        pie_df = aggregate(df, group_by=["campaign_name"], platform=selected_platform,
                           date_range=cur_range)
        pie_df["platform"] = selected_platform
    group_by_label = "platform" if selected_platform is None else "campaign_name"
    st.plotly_chart(spend_distribution_pie(pie_df, group_by=group_by_label), use_container_width=True)

with chart_col4:
    scatter_df = aggregate(df, group_by=["platform", "campaign_name"],
                           platform=selected_platform, date_range=cur_range)
    st.plotly_chart(scatter_spend_vs_conversions(scatter_df), use_container_width=True)

st.divider()

# ── Google vs Meta comparison ─────────────────────────────────────────────────
if selected_platform is None:
    from src.kpi.calculator import get_period_totals
    google_totals = get_period_totals(df, cur_range, platform="google")
    meta_totals = get_period_totals(df, cur_range, platform="meta")

    st.subheader("Google vs Meta — Side by Side")
    comparison_metrics = ["spend", "impressions", "clicks", "ctr", "cpc",
                          "conversions", "cpa", "conversion_value", "roas", "cpm"]
    platform_comparison_cards(google_totals, meta_totals, comparison_metrics)
    st.divider()

# ── Top campaigns table ───────────────────────────────────────────────────────
st.subheader("Top Campaigns by Spend")
top_df = top_campaigns(df, cur_range, platform=selected_platform, sort_by="spend", n=10)
if not top_df.empty:
    display_cols = ["platform", "campaign_name", "spend", "impressions", "clicks",
                    "ctr", "conversions", "cpa", "conversion_value", "roas"]
    display_cols = [c for c in display_cols if c in top_df.columns]

    def _style_row(row):
        styles = [""] * len(row)
        if "roas" in row.index:
            roas_idx = row.index.get_loc("roas")
            if row["roas"] >= 4:
                styles[roas_idx] = "color: #3FB950; font-weight: bold"
            elif row["roas"] < 1:
                styles[roas_idx] = "color: #F85149"
        return styles

    st.dataframe(
        top_df[display_cols].style
            .format({
                "spend": "${:.2f}", "impressions": "{:,.0f}", "clicks": "{:,.0f}",
                "ctr": "{:.2f}%", "conversions": "{:.0f}", "cpa": "${:.2f}",
                "conversion_value": "${:.2f}", "roas": "{:.2f}x",
            })
            .apply(_style_row, axis=1),
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("No campaign data for this period.")
