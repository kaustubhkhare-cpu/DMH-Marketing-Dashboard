"""AI Recommendations page — rule-based + optional Claude AI insights."""

import os
import streamlit as st

from src.storage.store import load_data, get_date_range
from src.recommendations.engine import generate_recommendations, generate_ai_recommendations
from src.utils.date_utils import build_period_ranges, format_date_range

st.set_page_config(page_title="AI Recommendations | DMH Dashboard", layout="wide", page_icon="🤖")

st.markdown("""
<style>
.rec-card {
    border-radius: 8px;
    padding: 1rem 1.25rem;
    margin-bottom: 0.75rem;
    background: #161B22;
    border: 1px solid #30363D;
    border-left: 4px solid;
}
.rec-p1 { border-color: #F85149; }
.rec-p2 { border-color: #D29922; }
.rec-p3 { border-color: #58A6FF; }
.rec-p4 { border-color: #3FB950; }
.rec-p5 { border-color: #8B949E; }
.rec-title { font-weight: 700; font-size: 1rem; margin-bottom: 0.3rem; }
.rec-desc  { color: #C9D1D9; font-size: 0.9rem; white-space: pre-wrap; margin-bottom: 0.5rem; }
.rec-impact { font-size: 0.82rem; color: #3FB950; }
.rec-meta   { font-size: 0.75rem; color: #8B949E; margin-top: 0.4rem; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 12px;
         font-size: 0.7rem; font-weight: 700; margin-right: 4px; }
.badge-google { background: #4285F4; color: white; }
.badge-meta   { background: #0866FF; color: white; }
.badge-both   { background: #6E40C9; color: white; }
.effort-low    { color: #3FB950; }
.effort-medium { color: #D29922; }
.effort-high   { color: #F85149; }
</style>
""", unsafe_allow_html=True)

st.title("🤖 AI Recommendations")

# ── Load data ─────────────────────────────────────────────────────────────────
df = load_data()

if df.empty:
    st.info("No data yet. Upload your ad reports first.")
    st.stop()

_, latest = get_date_range()
periods = build_period_ranges(latest)

col1, _ = st.columns([3, 7])
with col1:
    period_options = {
        "Daily": "daily",
        "Last 7 Days": "weekly",
        "Month-to-Date": "monthly",
    }
    period_sel = st.selectbox("Analysis Period", list(period_options.keys()), key="ai_period")
    period_key = period_options[period_sel]

cur_range, prev_range = periods[period_key]
st.caption(f"Analyzing: **{format_date_range(*cur_range)}** vs **{format_date_range(*prev_range)}**")

st.divider()

# ── Rule-based recommendations ────────────────────────────────────────────────
st.subheader("📋 Smart Recommendations")

recs = generate_recommendations(df, cur_range, prev_range)

if not recs:
    st.success("No specific recommendations at this time. All metrics look healthy.")
else:
    # Filter controls
    filter_col1, filter_col2, filter_col3 = st.columns([2, 2, 2])
    with filter_col1:
        category_options = list({r.category for r in recs})
        cat_filter = st.multiselect("Category", category_options, default=category_options, key="ai_cat")
    with filter_col2:
        platform_options = list({r.platform for r in recs})
        plat_filter = st.multiselect("Platform", platform_options, default=platform_options, key="ai_plat")
    with filter_col3:
        effort_options = list({r.effort for r in recs})
        effort_filter = st.multiselect("Effort", effort_options, default=effort_options, key="ai_effort")

    filtered_recs = [
        r for r in recs
        if r.category in cat_filter and r.platform in plat_filter and r.effort in effort_filter
    ]

    for rec in filtered_recs:
        p_class = f"rec-p{min(rec.priority, 5)}"
        platform_badge = f'<span class="badge badge-{rec.platform}">{rec.platform.upper()}</span>'
        effort_class = f"effort-{rec.effort}"
        effort_label = {"low": "🟢 Low effort", "medium": "🟡 Medium effort", "high": "🔴 High effort"}.get(rec.effort, rec.effort)
        category_label = rec.category.replace("_", " ").title()

        desc_html = rec.description.replace("\n", "<br>")

        st.markdown(f"""
<div class="rec-card {p_class}">
  <div class="rec-title">#{rec.priority} — {rec.title}</div>
  <div style="margin-bottom:0.5rem">{platform_badge}</div>
  <div class="rec-desc">{desc_html}</div>
  <div class="rec-impact">💡 Expected impact: {rec.expected_impact}</div>
  <div class="rec-meta">
    Category: <strong>{category_label}</strong> &nbsp;|&nbsp;
    <span class="{effort_class}">{effort_label}</span>
  </div>
</div>
""", unsafe_allow_html=True)

st.divider()

# ── AI-powered recommendations (optional Claude) ───────────────────────────────
st.subheader("🧠 Claude AI Analysis")
st.caption(
    "Get deeper narrative insights powered by Claude. "
    "Requires an Anthropic API key."
)

with st.expander("Configure AI Analysis", expanded=False):
    api_key_input = st.text_input(
        "Anthropic API Key",
        type="password",
        value=os.getenv("ANTHROPIC_API_KEY", ""),
        placeholder="sk-ant-...",
        help="Your key is used only for this request and is not stored.",
    )
    run_ai = st.button("Generate AI Recommendations", type="primary")

if "ai_run" not in st.session_state:
    st.session_state["ai_run"] = False
if "ai_result" not in st.session_state:
    st.session_state["ai_result"] = None

if "run_ai" in dir() and run_ai:
    st.session_state["ai_run"] = True
    with st.spinner("Asking Claude to analyze your campaign data..."):
        result = generate_ai_recommendations(
            df, cur_range, prev_range,
            api_key=api_key_input or None,
        )
    st.session_state["ai_result"] = result

if st.session_state.get("ai_result"):
    st.markdown("---")
    st.markdown(st.session_state["ai_result"])

st.divider()

# ── New campaign ideas ────────────────────────────────────────────────────────
st.subheader("💡 New Campaign / Optimization Ideas")

from src.kpi.calculator import get_period_totals, aggregate

google_totals = get_period_totals(df, cur_range, platform="google")
meta_totals = get_period_totals(df, cur_range, platform="meta")
all_totals = get_period_totals(df, cur_range)

ideas = []

# Idea: if Google ROAS > Meta ROAS, suggest shifting budget
if google_totals["roas"] > 0 and meta_totals["roas"] > 0:
    if google_totals["roas"] > meta_totals["roas"] * 1.3:
        ideas.append({
            "title": "Shift Budget from Meta → Google",
            "detail": (
                f"Google ROAS ({google_totals['roas']:.2f}x) is significantly higher than "
                f"Meta ROAS ({meta_totals['roas']:.2f}x). "
                "Consider reallocating 15-20% of Meta budget to Google for better efficiency."
            ),
        })
    elif meta_totals["roas"] > google_totals["roas"] * 1.3:
        ideas.append({
            "title": "Shift Budget from Google → Meta",
            "detail": (
                f"Meta ROAS ({meta_totals['roas']:.2f}x) is significantly higher than "
                f"Google ROAS ({google_totals['roas']:.2f}x). "
                "Consider reallocating 15-20% of Google budget to Meta for better efficiency."
            ),
        })

# Idea: if CVR is low, suggest landing page test
if all_totals["cvr"] < 2.0 and all_totals["clicks"] > 100:
    ideas.append({
        "title": "Run a Landing Page A/B Test",
        "detail": (
            f"Overall conversion rate is {all_totals['cvr']:.2f}% — below 2% industry benchmark. "
            "A landing page test (headline, CTA, form length) could double conversion rate "
            "without increasing spend."
        ),
    })

# Idea: retargeting if not already running
meta_campaigns = df[df["platform"] == "meta"]["campaign_name"].str.lower()
has_retargeting = meta_campaigns.str.contains("retarget|remarketing|website visitor").any()
if not has_retargeting and not meta_totals["spend"] == 0:
    ideas.append({
        "title": "Launch Meta Retargeting Campaign",
        "detail": (
            "No retargeting campaign detected in Meta Ads. "
            "Website visitor retargeting typically achieves 3-5x ROAS vs prospecting. "
            "Set up a 30/60/90 day website custom audience and launch a retargeting ad set."
        ),
    })

# Idea: if CPC is high, suggest broad match + smart bidding test
if all_totals["cpc"] > 5.0 and google_totals["spend"] > 0:
    ideas.append({
        "title": "Test Broad Match + Smart Bidding on Google",
        "detail": (
            f"Average CPC is ${all_totals['cpc']:.2f}. "
            "Google's broad match + Target CPA bidding often finds lower-cost converting queries "
            "that exact/phrase match misses. Test with 20% of budget in a separate campaign."
        ),
    })

if ideas:
    for idea in ideas:
        with st.container():
            st.markdown(f"**💡 {idea['title']}**")
            st.caption(idea["detail"])
            st.markdown("")
else:
    st.info("Upload more data or expand the date range for campaign ideas to appear.")
