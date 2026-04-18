"""Reusable Plotly chart components."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from config import COLORS
from src.utils.formatters import METRIC_LABELS, fmt_kpi


_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#E6EDF3", size=12),
    margin=dict(l=0, r=0, t=40, b=0),
    legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor="rgba(0,0,0,0)"),
    xaxis=dict(gridcolor="#30363D", linecolor="#30363D"),
    yaxis=dict(gridcolor="#30363D", linecolor="#30363D"),
)


def spend_trend(df: pd.DataFrame, date_col: str = "date", split_platform: bool = True) -> go.Figure:
    """Line chart: daily spend over time, optionally split by platform."""
    if df.empty:
        return _empty_fig("No spend data available")

    if split_platform and "platform" in df.columns:
        color_map = {"google": COLORS["google"], "meta": COLORS["meta"]}
        fig = px.line(
            df, x=date_col, y="spend", color="platform",
            color_discrete_map=color_map,
            labels={"spend": "Spend ($)", date_col: "Date", "platform": "Platform"},
            title="Daily Spend by Platform",
        )
    else:
        fig = px.line(df, x=date_col, y="spend",
                      labels={"spend": "Spend ($)", date_col: "Date"},
                      title="Daily Spend",
                      color_discrete_sequence=[COLORS["neutral"]])

    fig.update_traces(line_width=2)
    fig.update_layout(**_LAYOUT)
    return fig


def conversions_trend(df: pd.DataFrame, date_col: str = "date", split_platform: bool = True) -> go.Figure:
    if df.empty:
        return _empty_fig("No conversion data")

    if split_platform and "platform" in df.columns:
        color_map = {"google": COLORS["google"], "meta": COLORS["meta"]}
        fig = px.line(
            df, x=date_col, y="conversions", color="platform",
            color_discrete_map=color_map,
            labels={"conversions": "Conversions", date_col: "Date"},
            title="Daily Conversions by Platform",
        )
    else:
        fig = px.line(df, x=date_col, y="conversions",
                      labels={"conversions": "Conversions", date_col: "Date"},
                      title="Daily Conversions",
                      color_discrete_sequence=[COLORS["positive"]])

    fig.update_traces(line_width=2)
    fig.update_layout(**_LAYOUT)
    return fig


def kpi_trend(df: pd.DataFrame, metric: str, date_col: str = "date",
              split_platform: bool = False) -> go.Figure:
    """Generic line chart for any KPI."""
    if df.empty or metric not in df.columns:
        return _empty_fig(f"No {metric} data")

    label = METRIC_LABELS.get(metric, metric)

    if split_platform and "platform" in df.columns:
        color_map = {"google": COLORS["google"], "meta": COLORS["meta"]}
        fig = px.line(df, x=date_col, y=metric, color="platform",
                      color_discrete_map=color_map,
                      labels={metric: label, date_col: "Date"},
                      title=f"{label} Over Time")
    else:
        fig = px.line(df, x=date_col, y=metric,
                      labels={metric: label, date_col: "Date"},
                      title=f"{label} Over Time",
                      color_discrete_sequence=[COLORS["neutral"]])

    fig.update_traces(line_width=2)
    fig.update_layout(**_LAYOUT)
    return fig


def campaign_bar(df: pd.DataFrame, metric: str, title: str = "",
                 orientation: str = "h", n: int = 10) -> go.Figure:
    """Horizontal/vertical bar chart for campaign comparisons."""
    if df.empty or metric not in df.columns or "campaign_name" not in df.columns:
        return _empty_fig("No campaign data")

    df_plot = df.nlargest(n, metric) if orientation == "v" else df.nlargest(n, metric)

    color_col = None
    color_map = None
    if "platform" in df_plot.columns:
        color_col = "platform"
        color_map = {"google": COLORS["google"], "meta": COLORS["meta"]}

    label = METRIC_LABELS.get(metric, metric)
    t = title or f"Top Campaigns by {label}"

    if orientation == "h":
        df_plot = df_plot.sort_values(metric, ascending=True)
        fig = px.bar(
            df_plot, x=metric, y="campaign_name", orientation="h",
            color=color_col, color_discrete_map=color_map,
            labels={metric: label, "campaign_name": "Campaign"},
            title=t,
        )
    else:
        fig = px.bar(
            df_plot, x="campaign_name", y=metric,
            color=color_col, color_discrete_map=color_map,
            labels={metric: label, "campaign_name": "Campaign"},
            title=t,
        )
        fig.update_layout(xaxis_tickangle=-30)

    fig.update_layout(**_LAYOUT)
    return fig


def spend_distribution_pie(df: pd.DataFrame, group_by: str = "platform") -> go.Figure:
    """Donut chart: spend distribution by platform or campaign."""
    if df.empty or "spend" not in df.columns:
        return _empty_fig("No spend data")

    agg = df.groupby(group_by)["spend"].sum().reset_index()
    colors = [COLORS["google"], COLORS["meta"], COLORS["neutral"],
              COLORS["warning"], COLORS["positive"]]

    fig = go.Figure(go.Pie(
        labels=agg[group_by],
        values=agg["spend"],
        hole=0.45,
        marker=dict(colors=colors[:len(agg)]),
        textinfo="label+percent",
        textfont=dict(color="#E6EDF3"),
    ))
    fig.update_layout(
        title=f"Spend Distribution by {group_by.replace('_', ' ').title()}",
        **_LAYOUT
    )
    return fig


def scatter_spend_vs_conversions(df: pd.DataFrame) -> go.Figure:
    """Scatter: spend vs conversions per campaign — bubble size = ROAS."""
    if df.empty:
        return _empty_fig("No data")

    required = {"spend", "conversions", "campaign_name"}
    if not required.issubset(df.columns):
        return _empty_fig("Missing required columns")

    df_plot = df[df["spend"] > 0].copy()
    if "roas" not in df_plot.columns:
        df_plot["roas"] = (df_plot["conversion_value"] / df_plot["spend"]).fillna(0)

    color_col = "platform" if "platform" in df_plot.columns else None
    color_map = {"google": COLORS["google"], "meta": COLORS["meta"]} if color_col else None

    fig = px.scatter(
        df_plot, x="spend", y="conversions",
        size="roas", size_max=40,
        color=color_col, color_discrete_map=color_map,
        hover_name="campaign_name",
        hover_data={"spend": ":.2f", "conversions": ":.0f", "roas": ":.2f"},
        labels={"spend": "Spend ($)", "conversions": "Conversions", "roas": "ROAS"},
        title="Spend vs Conversions (bubble size = ROAS)",
    )
    fig.update_layout(**_LAYOUT)
    return fig


def frequency_trend(df: pd.DataFrame, date_col: str = "date") -> go.Figure:
    """Meta-specific: frequency over time with a fatigue threshold line."""
    if df.empty or "frequency" not in df.columns:
        return _empty_fig("No frequency data (Meta only)")

    df_plot = df[df["frequency"].notna() & (df["frequency"] > 0)].copy()
    if df_plot.empty:
        return _empty_fig("No frequency data")

    color_col = "campaign_name" if "campaign_name" in df_plot.columns else None

    fig = px.line(
        df_plot, x=date_col, y="frequency", color=color_col,
        labels={"frequency": "Frequency", date_col: "Date"},
        title="Ad Frequency Over Time",
    )
    # Fatigue threshold line
    fig.add_hline(
        y=3.5, line_dash="dash", line_color=COLORS["warning"],
        annotation_text="Fatigue Threshold (3.5x)",
        annotation_position="top right",
        annotation_font_color=COLORS["warning"],
    )
    fig.update_traces(line_width=2)
    fig.update_layout(**_LAYOUT)
    return fig


def platform_comparison_bar(google_totals: dict, meta_totals: dict,
                             metrics: list[str]) -> go.Figure:
    """Grouped bar: Google vs Meta side-by-side for selected metrics."""
    labels = [METRIC_LABELS.get(m, m) for m in metrics]

    # Normalize values to percentages of max for comparability
    g_vals = [google_totals.get(m, 0) for m in metrics]
    m_vals = [meta_totals.get(m, 0) for m in metrics]

    fig = go.Figure(data=[
        go.Bar(name="Google Ads", x=labels, y=g_vals,
               marker_color=COLORS["google"]),
        go.Bar(name="Meta Ads", x=labels, y=m_vals,
               marker_color=COLORS["meta"]),
    ])
    fig.update_layout(
        barmode="group",
        title="Google vs Meta Performance",
        **_LAYOUT
    )
    return fig


def _empty_fig(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message, xref="paper", yref="paper",
        x=0.5, y=0.5, showarrow=False,
        font=dict(size=14, color="#8B949E"),
    )
    fig.update_layout(
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        **_LAYOUT
    )
    return fig
