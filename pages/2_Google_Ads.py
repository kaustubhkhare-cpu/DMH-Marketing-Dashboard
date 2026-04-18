"""Google Ads deep-dive page."""

import streamlit as st
import pandas as pd

from src.storage.store import load_data, get_date_range
from src.kpi.calculator import (
    compare_periods, aggregate, top_campaigns, bottom_campaigns,
)
from src.utils.date_utils import build_period_ranges, format_date_range, period_label
from src.utils.formatters import METRIC_LABELS
from components.kpi_cards import kpi_row
from components.charts import (
    spend_trend, conversions_trend, campaign_bar, kpi_trend, scatter_spend_vs_conversions
)

st.set_page_config(page_title="Google Ads | DMH Dashboard", layout="wide", page_icon="🔵")

st.markdown("""
<style>
[data-testid="stMetricValue"] { font-size: 1.6rem !important; font-weight: 700; }
[data-testid="stMetricLabel"] { font-size: 0.8rem !important; color: #8B949E; }
.section-header { color: #8B949E; font-size: 0.75rem; text-transform: uppercase;
                  letter-spacing: 0.08em; margin-bottom: 0.5rem; }
</style>
""", unsafe_allow_html=True)

st.markdown("# 🔵 Google Ads Performance")

# ── Load data ─────────────────────────────────────────────────────────────────
df_all = load_data()
df = df_all[df_all["platform"] == "google"].copy()

if df.empty:
    st.info("No Google Ads data uploaded yet. Go to **Upload Data** and upload your Google Ads report.")
    st.stop()

earliest, latest = df["date"].min(), df["date"].max()
periods = build_period_ranges(latest)

# ── Controls ──────────────────────────────────────────────────────────────────
col1, col2, _ = st.columns([2, 3, 5])
with col1:
    period_key = st.selectbox("Period", ["daily", "weekly", "monthly"],
                               format_func=period_label, key="g_period")
with col2:
    campaigns = ["All"] + sorted(df["campaign_name"].dropna().unique().tolist())
    selected_campaign = st.selectbox("Campaign", campaigns, key="g_campaign")

cur_range, prev_range = periods[period_key]

df_filtered = df.copy()
if selected_campaign != "All":
    df_filtered = df_filtered[df_filtered["campaign_name"] == selected_campaign]

comparison = compare_periods(df_filtered, cur_range, prev_range, platform="google")

st.caption(
    f"**{period_label(period_key)}**: {format_date_range(*cur_range)}  "
    f"vs  **Previous**: {format_date_range(*prev_range)}"
)
st.divider()

# ── KPI rows ──────────────────────────────────────────────────────────────────
st.markdown('<p class="section-header">Volume</p>', unsafe_allow_html=True)
kpi_row(["spend", "impressions", "clicks", "conversions"], comparison, n_cols=4)
st.markdown("")
st.markdown('<p class="section-header">Efficiency</p>', unsafe_allow_html=True)
kpi_row(["ctr", "cpc", "cpa", "roas"], comparison, n_cols=4)
st.markdown("")
st.markdown('<p class="section-header">Revenue</p>', unsafe_allow_html=True)
kpi_row(["conversion_value", "cpm", "cvr"], comparison, n_cols=4)

st.divider()

# ── Trend charts ──────────────────────────────────────────────────────────────
trend_col1, trend_col2 = st.columns(2)

with trend_col1:
    if selected_campaign == "All":
        trend_df = aggregate(df, group_by=["date", "campaign_name"],
                             platform="google", date_range=(earliest, latest))
        fig = spend_trend(
            aggregate(df, group_by=["date"], platform="google",
                      date_range=(earliest, latest)),
            split_platform=False
        )
    else:
        trend_df = aggregate(df_filtered, group_by=["date"],
                             platform="google", date_range=(earliest, latest))
        fig = spend_trend(trend_df, split_platform=False)
    st.plotly_chart(fig, use_container_width=True)

with trend_col2:
    if selected_campaign == "All":
        conv_df = aggregate(df, group_by=["date"], platform="google",
                            date_range=(earliest, latest))
    else:
        conv_df = aggregate(df_filtered, group_by=["date"],
                            platform="google", date_range=(earliest, latest))
    st.plotly_chart(conversions_trend(conv_df, split_platform=False), use_container_width=True)

# CPA trend
cpa_trend_df = aggregate(df if selected_campaign == "All" else df_filtered,
                         group_by=["date"], platform="google",
                         date_range=(earliest, latest))
if not cpa_trend_df.empty and "cpa" in cpa_trend_df.columns:
    st.plotly_chart(kpi_trend(cpa_trend_df, "cpa"), use_container_width=True)

st.divider()

# ── Campaign ranking tables ───────────────────────────────────────────────────
tab_top, tab_bottom, tab_adgroup = st.tabs(["Top Campaigns", "Underperformers", "Ad Group Breakdown"])

with tab_top:
    top_df = top_campaigns(df, cur_range, platform="google", sort_by="spend", n=10)
    if not top_df.empty:
        display = ["campaign_name", "spend", "impressions", "clicks", "ctr",
                   "conversions", "cpa", "conversion_value", "roas"]
        display = [c for c in display if c in top_df.columns]
        st.dataframe(
            top_df[display].style.format({
                "spend": "${:.2f}", "impressions": "{:,.0f}", "clicks": "{:,.0f}",
                "ctr": "{:.2f}%", "conversions": "{:.0f}", "cpa": "${:.2f}",
                "conversion_value": "${:.2f}", "roas": "{:.2f}x",
            }),
            use_container_width=True, hide_index=True,
        )
    else:
        st.info("No data for this period.")

with tab_bottom:
    st.caption("Campaigns with significant spend but lowest ROAS")
    bottom_df = bottom_campaigns(df, cur_range, platform="google", sort_by="roas",
                                  min_spend=10.0, n=10)
    if not bottom_df.empty:
        display = ["campaign_name", "spend", "conversions", "cpa", "roas", "ctr"]
        display = [c for c in display if c in bottom_df.columns]
        st.dataframe(
            bottom_df[display].style.format({
                "spend": "${:.2f}", "conversions": "{:.0f}",
                "cpa": "${:.2f}", "roas": "{:.2f}x", "ctr": "{:.2f}%",
            }),
            use_container_width=True, hide_index=True,
        )
    else:
        st.info("No underperforming campaigns in this period.")

with tab_adgroup:
    adgroup_df = aggregate(df, group_by=["campaign_name", "ad_set_name"],
                           platform="google", date_range=cur_range)
    if not adgroup_df.empty:
        display = ["campaign_name", "ad_set_name", "spend", "clicks", "ctr",
                   "conversions", "cpa", "roas"]
        display = [c for c in display if c in adgroup_df.columns]
        st.dataframe(
            adgroup_df[display].sort_values("spend", ascending=False).style.format({
                "spend": "${:.2f}", "clicks": "{:,.0f}", "ctr": "{:.2f}%",
                "conversions": "{:.0f}", "cpa": "${:.2f}", "roas": "{:.2f}x",
            }),
            use_container_width=True, hide_index=True,
        )

st.divider()

# ── Campaign bar charts ───────────────────────────────────────────────────────
bar_col1, bar_col2 = st.columns(2)
with bar_col1:
    bar_df = aggregate(df, group_by=["campaign_name"], platform="google", date_range=cur_range)
    st.plotly_chart(campaign_bar(bar_df, "spend", orientation="h"), use_container_width=True)
with bar_col2:
    st.plotly_chart(scatter_spend_vs_conversions(bar_df), use_container_width=True)
