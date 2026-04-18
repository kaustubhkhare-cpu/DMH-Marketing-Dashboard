"""Meta Ads deep-dive page."""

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
    spend_trend, conversions_trend, campaign_bar, kpi_trend,
    frequency_trend, scatter_spend_vs_conversions,
)

st.set_page_config(page_title="Meta Ads | DMH Dashboard", layout="wide", page_icon="🟣")

st.markdown("""
<style>
[data-testid="stMetricValue"] { font-size: 1.6rem !important; font-weight: 700; }
[data-testid="stMetricLabel"] { font-size: 0.8rem !important; color: #8B949E; }
.section-header { color: #8B949E; font-size: 0.75rem; text-transform: uppercase;
                  letter-spacing: 0.08em; margin-bottom: 0.5rem; }
</style>
""", unsafe_allow_html=True)

st.markdown("# 🟣 Meta Ads Performance")

# ── Load data ─────────────────────────────────────────────────────────────────
df_all = load_data()
df = df_all[df_all["platform"] == "meta"].copy()

if df.empty:
    st.info("No Meta Ads data uploaded yet. Go to **Upload Data** and upload your Meta Ads Manager report.")
    st.stop()

earliest, latest = df["date"].min(), df["date"].max()
periods = build_period_ranges(latest)

# ── Controls ──────────────────────────────────────────────────────────────────
col1, col2, _ = st.columns([2, 3, 5])
with col1:
    period_key = st.selectbox("Period", ["daily", "weekly", "monthly"],
                               format_func=period_label, key="m_period")
with col2:
    campaigns = ["All"] + sorted(df["campaign_name"].dropna().unique().tolist())
    selected_campaign = st.selectbox("Campaign", campaigns, key="m_campaign")

cur_range, prev_range = periods[period_key]
df_filtered = df if selected_campaign == "All" else df[df["campaign_name"] == selected_campaign].copy()
comparison = compare_periods(df_filtered, cur_range, prev_range, platform="meta")

st.caption(
    f"**{period_label(period_key)}**: {format_date_range(*cur_range)}  "
    f"vs  **Previous**: {format_date_range(*prev_range)}"
)
st.divider()

# ── KPI rows ──────────────────────────────────────────────────────────────────
st.markdown('<p class="section-header">Volume</p>', unsafe_allow_html=True)
kpi_row(["spend", "impressions", "clicks", "reach"], comparison, n_cols=4)
st.markdown("")
st.markdown('<p class="section-header">Efficiency</p>', unsafe_allow_html=True)
kpi_row(["ctr", "cpc", "cpa", "roas"], comparison, n_cols=4)
st.markdown("")
st.markdown('<p class="section-header">Revenue & Audience</p>', unsafe_allow_html=True)
kpi_row(["conversion_value", "cpm", "cvr", "frequency"], comparison, n_cols=4)

st.divider()

# ── Frequency fatigue banner ──────────────────────────────────────────────────
from config import THRESHOLDS
campaign_agg = aggregate(df, group_by=["campaign_name"], platform="meta", date_range=cur_range)
if not campaign_agg.empty:
    fatigued = campaign_agg[campaign_agg["frequency"] >= THRESHOLDS["meta_frequency_fatigue"]]
    if not fatigued.empty:
        campaign_list = ", ".join(fatigued["campaign_name"].tolist())
        st.warning(
            f"⚠️ **Ad Fatigue Detected** — Frequency ≥ {THRESHOLDS['meta_frequency_fatigue']}x in: "
            f"**{campaign_list}**. Refresh creatives."
        )

# ── Trend charts ──────────────────────────────────────────────────────────────
trend_col1, trend_col2 = st.columns(2)

with trend_col1:
    spend_df = aggregate(df_filtered, group_by=["date"], platform="meta",
                         date_range=(earliest, latest))
    st.plotly_chart(spend_trend(spend_df, split_platform=False), use_container_width=True)

with trend_col2:
    conv_df = aggregate(df_filtered, group_by=["date"], platform="meta",
                        date_range=(earliest, latest))
    st.plotly_chart(conversions_trend(conv_df, split_platform=False), use_container_width=True)

# ── Frequency trend ───────────────────────────────────────────────────────────
if selected_campaign == "All":
    freq_df = aggregate(df, group_by=["date", "campaign_name"], platform="meta",
                        date_range=(earliest, latest))
else:
    freq_df = aggregate(df_filtered, group_by=["date"], platform="meta",
                        date_range=(earliest, latest))
    freq_df["campaign_name"] = selected_campaign

freq_col1, freq_col2 = st.columns(2)
with freq_col1:
    st.plotly_chart(frequency_trend(freq_df), use_container_width=True)
with freq_col2:
    cpa_df = aggregate(df_filtered, group_by=["date"], platform="meta",
                       date_range=(earliest, latest))
    st.plotly_chart(kpi_trend(cpa_df, "cpa"), use_container_width=True)

st.divider()

# ── Campaign + Ad Set breakdown ───────────────────────────────────────────────
tab_campaign, tab_adset, tab_bottom = st.tabs(["Campaigns", "Ad Sets", "Underperformers"])

with tab_campaign:
    camp_df = aggregate(df, group_by=["campaign_name"], platform="meta", date_range=cur_range)
    if not camp_df.empty:
        display = ["campaign_name", "spend", "impressions", "reach", "frequency",
                   "clicks", "ctr", "conversions", "cpa", "roas"]
        display = [c for c in display if c in camp_df.columns]
        st.dataframe(
            camp_df[display].sort_values("spend", ascending=False).style.format({
                "spend": "${:.2f}", "impressions": "{:,.0f}", "reach": "{:,.0f}",
                "frequency": "{:.2f}", "clicks": "{:,.0f}", "ctr": "{:.2f}%",
                "conversions": "{:.0f}", "cpa": "${:.2f}", "roas": "{:.2f}x",
            }),
            use_container_width=True, hide_index=True,
        )

with tab_adset:
    adset_df = aggregate(df, group_by=["campaign_name", "ad_set_name"],
                         platform="meta", date_range=cur_range)
    if not adset_df.empty:
        display = ["campaign_name", "ad_set_name", "spend", "reach", "frequency",
                   "impressions", "clicks", "ctr", "conversions", "cpa"]
        display = [c for c in display if c in adset_df.columns]
        st.dataframe(
            adset_df[display].sort_values("spend", ascending=False).style.format({
                "spend": "${:.2f}", "reach": "{:,.0f}", "frequency": "{:.2f}",
                "impressions": "{:,.0f}", "clicks": "{:,.0f}", "ctr": "{:.2f}%",
                "conversions": "{:.0f}", "cpa": "${:.2f}",
            }),
            use_container_width=True, hide_index=True,
        )

with tab_bottom:
    st.caption("Campaigns with significant spend and lowest ROAS")
    bottom_df = bottom_campaigns(df, cur_range, platform="meta", sort_by="roas",
                                  min_spend=10.0, n=10)
    if not bottom_df.empty:
        display = ["campaign_name", "spend", "frequency", "ctr", "conversions", "cpa", "roas"]
        display = [c for c in display if c in bottom_df.columns]
        st.dataframe(
            bottom_df[display].style.format({
                "spend": "${:.2f}", "frequency": "{:.2f}", "ctr": "{:.2f}%",
                "conversions": "{:.0f}", "cpa": "${:.2f}", "roas": "{:.2f}x",
            }),
            use_container_width=True, hide_index=True,
        )
    else:
        st.info("No underperformers to show.")

st.divider()

# ── Bar charts ────────────────────────────────────────────────────────────────
bar_col1, bar_col2 = st.columns(2)
bar_df = aggregate(df, group_by=["campaign_name"], platform="meta", date_range=cur_range)
with bar_col1:
    st.plotly_chart(campaign_bar(bar_df, "spend", title="Spend by Campaign"), use_container_width=True)
with bar_col2:
    st.plotly_chart(scatter_spend_vs_conversions(bar_df), use_container_width=True)
