"""Action Center — alerts, anomalies, and what needs attention today."""

import streamlit as st
import pandas as pd

from src.storage.store import load_data, get_date_range
from src.alerts.rules import run_all_alerts, Alert
from src.utils.date_utils import build_period_ranges, format_date_range
from config import COLORS

st.set_page_config(page_title="Action Center | DMH Dashboard", layout="wide", page_icon="⚡")

st.markdown("""
<style>
.alert-card {
    border-radius: 8px;
    padding: 1rem 1.25rem;
    margin-bottom: 0.75rem;
    border-left: 4px solid;
}
.alert-critical { background: rgba(248,81,73,0.08); border-color: #F85149; }
.alert-warning  { background: rgba(210,153,34,0.08); border-color: #D29922; }
.alert-info     { background: rgba(88,166,255,0.08); border-color: #58A6FF; }
.alert-title    { font-weight: 700; font-size: 1rem; margin-bottom: 0.3rem; }
.alert-message  { color: #8B949E; font-size: 0.9rem; margin-bottom: 0.5rem; }
.alert-action   { font-size: 0.85rem; color: #E6EDF3; }
.badge          { display: inline-block; padding: 2px 8px; border-radius: 12px;
                  font-size: 0.7rem; font-weight: 700; margin-right: 6px; }
.badge-critical { background: #F85149; color: white; }
.badge-warning  { background: #D29922; color: white; }
.badge-info     { background: #58A6FF; color: white; }
.badge-google   { background: #4285F4; color: white; }
.badge-meta     { background: #0866FF; color: white; }
</style>
""", unsafe_allow_html=True)

st.title("⚡ Action Center")
st.caption("Rule-based anomaly detection — updated every time you load this page.")

# ── Load data ─────────────────────────────────────────────────────────────────
df = load_data()

if df.empty:
    st.info("No data yet. Upload your ad reports first.")
    st.stop()

_, latest = get_date_range()
periods = build_period_ranges(latest)

# ── Period selector ───────────────────────────────────────────────────────────
col1, col2 = st.columns([2, 8])
with col1:
    period_options = {
        "Daily (today vs yesterday)": "daily",
        "Last 7 days vs prior 7": "weekly",
        "Month-to-date vs prior month": "monthly",
    }
    period_label_sel = st.selectbox("Alert Period", list(period_options.keys()), key="ac_period")
    period_key = period_options[period_label_sel]

cur_range, prev_range = periods[period_key]
st.caption(f"Current: **{format_date_range(*cur_range)}** | Baseline: **{format_date_range(*prev_range)}**")

st.divider()

# ── Run alerts ────────────────────────────────────────────────────────────────
alerts = run_all_alerts(df, cur_range, prev_range)

if not alerts:
    st.success("✅ No alerts triggered for this period. All campaigns look healthy.")
else:
    # Summary counts
    n_critical = sum(1 for a in alerts if a.severity == "critical")
    n_warning  = sum(1 for a in alerts if a.severity == "warning")
    n_info     = sum(1 for a in alerts if a.severity == "info")

    count_cols = st.columns(4)
    with count_cols[0]:
        st.metric("Total Alerts", len(alerts))
    with count_cols[1]:
        st.metric("🔴 Critical", n_critical)
    with count_cols[2]:
        st.metric("🟡 Warning", n_warning)
    with count_cols[3]:
        st.metric("🔵 Info", n_info)

    st.divider()

    # ── Filter controls ───────────────────────────────────────────────────────
    filter_col1, filter_col2 = st.columns([2, 2])
    with filter_col1:
        severity_filter = st.multiselect(
            "Filter by severity",
            ["critical", "warning", "info"],
            default=["critical", "warning", "info"],
            key="ac_severity",
        )
    with filter_col2:
        platform_filter = st.multiselect(
            "Filter by platform",
            ["google", "meta", "both"],
            default=["google", "meta", "both"],
            key="ac_platform",
        )

    filtered_alerts = [
        a for a in alerts
        if a.severity in severity_filter and a.platform in platform_filter
    ]

    if not filtered_alerts:
        st.info("No alerts match the selected filters.")
    else:
        for alert in filtered_alerts:
            severity_class = f"alert-{alert.severity}"
            platform_badge = f'<span class="badge badge-{alert.platform}">{alert.platform.upper()}</span>'
            severity_badge = f'<span class="badge badge-{alert.severity}">{alert.severity.upper()}</span>'

            st.markdown(f"""
<div class="alert-card {severity_class}">
  <div class="alert-title">{severity_badge}{platform_badge}{alert.title}</div>
  <div class="alert-message">{alert.message}</div>
  <div class="alert-action">
    <strong>📌 Action:</strong> {alert.suggested_action}
  </div>
  <div style="margin-top:0.5rem; font-size:0.78rem; color:#8B949E;">
    <strong>{alert.metric_name}:</strong> {alert.metric_value:,.2f}
    &nbsp;|&nbsp; <strong>Benchmark:</strong> {alert.benchmark_value:,.2f}
  </div>
</div>
""", unsafe_allow_html=True)

st.divider()

# ── What is working / not working ─────────────────────────────────────────────
from src.kpi.calculator import aggregate, top_campaigns, bottom_campaigns, get_period_totals

st.subheader("What Is Working")
top_df = top_campaigns(df, cur_range, sort_by="roas", n=5)
if not top_df.empty:
    for _, row in top_df[top_df["roas"] >= 2].iterrows():
        platform = row.get("platform", "")
        icon = "🔵" if platform == "google" else "🟣"
        roas = row.get("roas", 0)
        cpa = row.get("cpa", 0)
        spend = row.get("spend", 0)
        st.markdown(
            f"**{icon} {row['campaign_name']}** — "
            f"ROAS: `{roas:.2f}x` | CPA: `${cpa:.2f}` | Spend: `${spend:.2f}`"
        )
else:
    st.write("No high-performing campaigns identified.")

st.markdown("")
st.subheader("What Is Not Working")
bottom_df = bottom_campaigns(df, cur_range, sort_by="roas", min_spend=20.0, n=5)
if not bottom_df.empty:
    for _, row in bottom_df[bottom_df["roas"] < 2].iterrows():
        platform = row.get("platform", "")
        icon = "🔵" if platform == "google" else "🟣"
        roas = row.get("roas", 0)
        cpa = row.get("cpa", 0)
        spend = row.get("spend", 0)
        st.markdown(
            f"**{icon} {row['campaign_name']}** — "
            f"ROAS: `{roas:.2f}x` | CPA: `${cpa:.2f}` | Spend: `${spend:.2f}`"
        )
else:
    st.write("No clearly underperforming campaigns identified.")

st.divider()

# ── Immediate changes required ────────────────────────────────────────────────
st.subheader("Immediate Changes Required")
immediate = [a for a in alerts if a.severity == "critical"]
if immediate:
    for i, a in enumerate(immediate, 1):
        st.markdown(f"**{i}. {a.title}**")
        st.caption(a.suggested_action)
else:
    st.success("No critical immediate actions required.")

# ── Budget suggestions ────────────────────────────────────────────────────────
st.divider()
st.subheader("Budget Recommendations")

budget_alerts = [a for a in alerts if a.category in ("SCALING_OPPORTUNITY", "LOW_EFFICIENCY", "SPEND_SPIKE")]
if budget_alerts:
    for a in budget_alerts:
        if a.category == "SCALING_OPPORTUNITY":
            st.markdown(f"🟢 **Increase budget**: {a.campaign_name} — {a.suggested_action}")
        elif a.category == "LOW_EFFICIENCY":
            st.markdown(f"🔴 **Reduce budget**: {a.campaign_name} — {a.suggested_action}")
        elif a.category == "SPEND_SPIKE":
            st.markdown(f"🟡 **Cap budget**: {a.campaign_name} — {a.suggested_action}")
else:
    st.write("No specific budget changes recommended based on current data.")
