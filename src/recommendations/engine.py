"""
Recommendation engine.

Generates prioritized, actionable recommendations for the performance marketer.
Two modes:
  1. Rule-based (default, always available) — deterministic rules on KPI data.
  2. AI-powered (optional) — sends a structured prompt to Claude and returns
     narrative recommendations. Requires ANTHROPIC_API_KEY in environment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

import pandas as pd

from src.alerts.rules import Alert, run_all_alerts
from src.kpi.calculator import aggregate, build_period_ranges, get_period_totals
from config import THRESHOLDS


@dataclass
class Recommendation:
    priority: int           # 1 (highest) to 5 (lowest)
    category: str           # "immediate_action" | "budget" | "creative" | "audience" | "bidding"
    platform: str
    campaign_name: str
    title: str
    description: str
    expected_impact: str
    effort: str             # "low" | "medium" | "high"
    tags: list[str]


# ── Rule-based recommendations ────────────────────────────────────────────────

def _recs_from_alerts(alerts: list[Alert]) -> list[Recommendation]:
    """Convert each alert into a structured recommendation."""
    recs = []
    priority_map = {"critical": 1, "warning": 2, "info": 4}

    category_map = {
        "CPA_SPIKE": "immediate_action",
        "SPEND_SPIKE": "budget",
        "CTR_DROP": "creative",
        "META_FATIGUE": "creative",
        "HIGH_SPEND_LOW_LEADS": "immediate_action",
        "LOW_EFFICIENCY": "bidding",
        "SCALING_OPPORTUNITY": "budget",
    }

    for alert in alerts:
        recs.append(Recommendation(
            priority=priority_map.get(alert.severity, 3),
            category=category_map.get(alert.category, "immediate_action"),
            platform=alert.platform,
            campaign_name=alert.campaign_name,
            title=alert.title,
            description=alert.message + "\n\n**Action:** " + alert.suggested_action,
            expected_impact=_infer_impact(alert),
            effort=_infer_effort(alert),
            tags=[alert.category, alert.platform],
        ))
    return recs


def _infer_impact(alert: Alert) -> str:
    if alert.category == "CPA_SPIKE":
        return f"Reducing CPA from ${alert.metric_value:.2f} back toward ${alert.benchmark_value:.2f} could recover margin."
    if alert.category == "SPEND_SPIKE":
        excess = alert.metric_value - alert.benchmark_value
        return f"Capping spend to baseline saves ~${excess:.2f} in this period."
    if alert.category == "CTR_DROP":
        return "Refreshing creatives typically recovers 30-50% of lost CTR within 3-5 days."
    if alert.category == "META_FATIGUE":
        return "New creatives on fatigued audiences can reduce CPA by 20-40%."
    if alert.category == "HIGH_SPEND_LOW_LEADS":
        return "Pausing or restructuring can redirect budget to better-converting campaigns."
    if alert.category == "LOW_EFFICIENCY":
        return f"Fixing ROAS from {alert.metric_value:.2f}x to 1.0x+ stops loss on every dollar spent."
    if alert.category == "SCALING_OPPORTUNITY":
        return f"A 25% budget increase on {alert.metric_value:.2f}x ROAS campaign could yield proportional revenue gain."
    return "Performance improvement expected."


def _infer_effort(alert: Alert) -> str:
    low_effort = {"SPEND_SPIKE", "SCALING_OPPORTUNITY", "LOW_EFFICIENCY"}
    high_effort = {"META_FATIGUE", "CTR_DROP"}
    if alert.category in low_effort:
        return "low"
    if alert.category in high_effort:
        return "medium"
    return "medium"


def _generate_structural_recs(df: pd.DataFrame, current_range: tuple) -> list[Recommendation]:
    """Structural recommendations not tied to specific alerts."""
    recs = []

    if df.empty:
        return recs

    # Check if both platforms are active
    platforms = df["platform"].unique()
    if "google" not in platforms:
        recs.append(Recommendation(
            priority=3,
            category="audience",
            platform="google",
            campaign_name="All",
            title="Google Ads: No Data Uploaded",
            description=(
                "No Google Ads data is available. If you are running Google Ads, "
                "upload a report to see cross-channel comparison."
            ),
            expected_impact="Enables full-funnel attribution across both channels.",
            effort="low",
            tags=["data_gap", "google"],
        ))

    if "meta" not in platforms:
        recs.append(Recommendation(
            priority=3,
            category="audience",
            platform="meta",
            campaign_name="All",
            title="Meta Ads: No Data Uploaded",
            description=(
                "No Meta Ads data is available. If you are running Meta campaigns, "
                "upload a report to enable retargeting analysis."
            ),
            expected_impact="Enables cross-channel comparison and frequency monitoring.",
            effort="low",
            tags=["data_gap", "meta"],
        ))

    # Check for missing conversion value (ROAS unavailable)
    agged = aggregate(df, group_by=["platform"], date_range=current_range)
    if not agged.empty:
        for _, row in agged.iterrows():
            if row["conversion_value"] == 0 and row["conversions"] > 0:
                recs.append(Recommendation(
                    priority=2,
                    category="immediate_action",
                    platform=row["platform"],
                    campaign_name="All",
                    title=f"{row['platform'].title()} Ads: Revenue/Conversion Value Not Tracked",
                    description=(
                        "Conversion value is zero, so ROAS cannot be calculated. "
                        "Export your report with 'Conv. value' (Google) or "
                        "'Purchase conversion value' (Meta) column included."
                    ),
                    expected_impact="Enables ROAS reporting and budget allocation decisions.",
                    effort="low",
                    tags=["tracking", row["platform"]],
                ))

    # Google: check for Performance Max alongside Search — suggest reviewing asset groups
    if "google" in platforms:
        google_data = df[df["platform"] == "google"]
        campaigns = google_data["campaign_name"].str.lower()
        has_pmax = campaigns.str.contains("pmax|performance max|p.max").any()
        has_search = campaigns.str.contains("search|brand|keyword").any()
        if has_pmax and has_search:
            recs.append(Recommendation(
                priority=4,
                category="bidding",
                platform="google",
                campaign_name="Performance Max",
                title="PMax + Search: Check Brand Keyword Cannibalization",
                description=(
                    "You are running both Performance Max and Search campaigns. "
                    "PMax can cannibalize branded search traffic. "
                    "Add brand terms as negative keywords in PMax or use brand campaign exclusion lists."
                ),
                expected_impact="Prevents inflated CPC on branded searches and gives Search campaigns priority.",
                effort="medium",
                tags=["google", "pmax", "brand_protection"],
            ))

    return recs


def generate_recommendations(
    df: pd.DataFrame,
    current_range: tuple,
    baseline_range: tuple,
) -> list[Recommendation]:
    """
    Generate all rule-based recommendations, sorted by priority.
    """
    alerts = run_all_alerts(df, current_range, baseline_range)
    alert_recs = _recs_from_alerts(alerts)
    structural_recs = _generate_structural_recs(df, current_range)

    all_recs = alert_recs + structural_recs
    all_recs.sort(key=lambda r: (r.priority, r.campaign_name))
    return all_recs


# ── AI-powered recommendations (optional) ────────────────────────────────────

def generate_ai_recommendations(
    df: pd.DataFrame,
    current_range: tuple,
    baseline_range: tuple,
    api_key: str | None = None,
) -> str:
    """
    Use Claude to generate narrative AI recommendations.
    Returns a Markdown string. Falls back to rule-based summary on error.

    Requires anthropic package and ANTHROPIC_API_KEY.
    """
    key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
    if not key:
        return "_AI recommendations require an Anthropic API key. Add it in the Settings section._"

    try:
        import anthropic
    except ImportError:
        return "_anthropic package not installed. Run: pip install anthropic_"

    # Build a compact performance summary to send as context
    from src.kpi.calculator import get_period_totals
    cur_totals = get_period_totals(df, current_range)
    prev_totals = get_period_totals(df, baseline_range)

    alerts = run_all_alerts(df, current_range, baseline_range)
    alert_summary = "\n".join(
        f"- [{a.severity.upper()}] {a.title}: {a.message}" for a in alerts[:10]
    )

    platforms = ", ".join(df["platform"].unique().tolist())
    campaigns = ", ".join(df["campaign_name"].unique()[:10].tolist())

    prompt = f"""You are a senior performance marketing analyst. Analyze the following ad performance data and give 5 specific, actionable recommendations.

CURRENT PERIOD ({current_range[0]} to {current_range[1]}):
- Platforms: {platforms}
- Campaigns: {campaigns}
- Spend: ${cur_totals['spend']:.2f}
- Impressions: {cur_totals['impressions']:,.0f}
- Clicks: {cur_totals['clicks']:,.0f}
- CTR: {cur_totals['ctr']:.2f}%
- CPC: ${cur_totals['cpc']:.2f}
- Conversions: {cur_totals['conversions']:.0f}
- CPA: ${cur_totals['cpa']:.2f}
- Revenue: ${cur_totals['conversion_value']:.2f}
- ROAS: {cur_totals['roas']:.2f}x

PREVIOUS PERIOD ({baseline_range[0]} to {baseline_range[1]}):
- Spend: ${prev_totals['spend']:.2f}
- CTR: {prev_totals['ctr']:.2f}%
- CPA: ${prev_totals['cpa']:.2f}
- ROAS: {prev_totals['roas']:.2f}x

ACTIVE ALERTS:
{alert_summary if alert_summary else "No alerts triggered."}

Provide exactly 5 recommendations. Each should:
1. Name the specific campaign or platform
2. State the specific change to make (not vague advice)
3. Quantify the expected impact where possible
4. Be something a marketer can act on today

Format as a numbered list with **bold titles**. Be direct, specific, and avoid generic advice."""

    try:
        client = anthropic.Anthropic(api_key=key)
        message = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text
    except Exception as e:
        return f"_AI recommendation generation failed: {e}_"
