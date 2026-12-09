"""Shared visual language for the Nexus cockpit."""

from __future__ import annotations

import html
from collections.abc import Iterable, Sequence
from typing import Any

import streamlit as st

TEAL = "#0F766E"
TEAL_LIGHT = "#CCFBF1"
INK = "#0F172A"
SLATE = "#64748B"
AMBER = "#B45309"
ROSE = "#BE123C"
BLUE = "#0369A1"
VIOLET = "#6D28D9"
GRID = "#E2E8F0"
CANVAS = "#F6F8FB"

SIGNAL_COLORS = {
    "Disclosure": TEAL,
    "Investment": BLUE,
    "MD&A": AMBER,
    "Governance": VIOLET,
}

SECTOR_COLORS = {
    "Communication Services": BLUE,
    "Consumer Discretionary": AMBER,
    "Consumer Staples": "#059669",
    "Energy": "#B45309",
    "Financials": VIOLET,
    "Health Care": "#DB2777",
    "Industrials": "#475569",
    "Information Technology": TEAL,
    "Materials": "#78716C",
    "Real Estate": "#0891B2",
    "Utilities": "#65A30D",
}

FONT_STACK = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', "
    "Arial, sans-serif"
)

CSS = """
<style>
    :root {
        --nx-teal: #0F766E;
        --nx-ink: #0F172A;
        --nx-muted: #64748B;
        --nx-line: #E2E8F0;
        --nx-soft: #F8FAFC;
    }
    .block-container { padding-top: 2.4rem; padding-bottom: 3rem; max-width: 1500px; }
    [data-testid="stSidebar"] { background: #F8FAFC; border-right: 1px solid #E2E8F0; }
    [data-testid="stSidebar"] .block-container { padding-top: 1.3rem; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #475569; }

    .nx-brand { color: #0F172A; font-size: 1.08rem; font-weight: 850;
                letter-spacing: 0.24em; line-height: 1; }
    .nx-brand span { color: #0F766E; }
    .nx-brand-sub { color: #64748B; font-size: 0.68rem; letter-spacing: 0.13em;
                    text-transform: uppercase; margin-top: 0.38rem; }
    [data-testid="stSidebarNav"]::before {
        content: "NEXUS.";
        display: block;
        margin: 0.1rem 0 0.9rem 0.55rem;
        color: #0F172A;
        font-size: 1.08rem;
        font-weight: 850;
        letter-spacing: 0.24em;
        line-height: 1;
    }
    .nx-kicker { color: #0F766E; font-size: 0.72rem; font-weight: 800;
                 letter-spacing: 0.16em; text-transform: uppercase; }
    .nx-title { color: #0F172A; font-size: 2.15rem; font-weight: 800;
                line-height: 1.12; letter-spacing: -0.025em; margin-top: 0.15rem; }
    .nx-sub { color: #475569; font-size: 1.0rem; margin-top: 0.45rem;
              max-width: 88ch; line-height: 1.55; }
    .nx-section { color: #0F172A; font-size: 1.06rem; font-weight: 750;
                  margin: 1.55rem 0 0.15rem; letter-spacing: -0.012em; }
    .nx-section-note { color: #64748B; font-size: 0.85rem; margin-bottom: 0.5rem; }
    .nx-hero { background: linear-gradient(135deg, #F0FDFA 0%, #FFFFFF 52%, #F8FAFC 100%);
               border: 1px solid #CCFBF1; border-radius: 20px;
               padding: 1.9rem 2.1rem 1.6rem; margin-bottom: 1.1rem; }
    .nx-hero .nx-title { font-size: 2.45rem; }
    .nx-hero .nx-sub { font-size: 1.04rem; }
    .nx-pill { display: inline-flex; align-items: center; gap: 0.35rem;
               border: 1px solid #E2E8F0; background: #FFFFFF; color: #334155;
               border-radius: 999px; padding: 0.2rem 0.62rem; font-size: 0.73rem;
               font-weight: 650; margin: 0.16rem 0.3rem 0 0; white-space: nowrap; }
    .nx-pill-teal { background: #F0FDFA; border-color: #99F6E4; color: #115E59; }
    .nx-pill-amber { background: #FFFBEB; border-color: #FDE68A; color: #92400E; }
    .nx-pill-rose { background: #FFF1F2; border-color: #FECDD3; color: #9F1239; }
    .nx-pill-blue { background: #EFF6FF; border-color: #BFDBFE; color: #1E40AF; }
    .nx-note { background: #F0FDFA; border-left: 3px solid #0F766E;
               padding: 0.85rem 1rem; color: #134E4A; font-size: 0.9rem;
               border-radius: 0 12px 12px 0; line-height: 1.55; }
    .nx-warn { background: #FFFBEB; border-left: 3px solid #D97706;
               padding: 0.85rem 1rem; color: #78350F; font-size: 0.9rem;
               border-radius: 0 12px 12px 0; line-height: 1.55; }
    .nx-quote { background: #FFFFFF; border: 1px solid #E2E8F0;
                border-left: 3px solid #0F766E; border-radius: 0 12px 12px 0;
                padding: 0.9rem 1rem; color: #1E293B; font-size: 0.9rem;
                line-height: 1.55; }
    .nx-score { font-size: 3.2rem; font-weight: 850; line-height: 0.95;
                letter-spacing: -0.05em; color: #0F172A; }
    .nx-score-label { color: #64748B; font-size: 0.7rem; letter-spacing: 0.14em;
                      text-transform: uppercase; font-weight: 800; }
    .nx-meta { color: #64748B; font-size: 0.86rem; }
    .nx-rank { font-size: 1.55rem; font-weight: 800; color: #0F172A;
               letter-spacing: -0.03em; }
    .nx-rank small { color: #64748B; font-size: 0.8rem; font-weight: 500;
                     letter-spacing: 0; }
    .nx-divider { height: 1px; background: #E2E8F0; margin: 1.3rem 0 0.4rem; }

    [data-testid="stMetric"] { background: #FFFFFF; border: 1px solid #E2E8F0;
        border-radius: 14px; padding: 0.85rem 1rem; min-height: 96px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04); }
    [data-testid="stMetricLabel"] p { font-size: 0.7rem !important;
        letter-spacing: 0.08em; text-transform: uppercase; color: #64748B;
        font-weight: 750; white-space: normal !important;
        overflow: visible !important; text-overflow: clip !important;
        line-height: 1.25; }
    [data-testid="stMetricValue"] { font-size: 1.65rem; font-weight: 800;
        color: #0F172A; letter-spacing: -0.025em; }
    [data-testid="stMetricLabel"] { white-space: normal !important; }
    [data-testid="stDataFrame"] { border: 1px solid #E2E8F0;
        border-radius: 12px; overflow: hidden; }
    div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 16px; }
    .stButton button, .stDownloadButton button, .stLinkButton a {
        border-radius: 10px; font-weight: 650; }
    h1, h2, h3 { letter-spacing: -0.02em; }
    hr { border-color: #E2E8F0; }
    .stTabs [data-baseweb="tab-list"] { gap: 1.2rem; }
    .stTabs [data-baseweb="tab"] { font-weight: 650; }
    [data-testid="stAppDeployButton"], [data-testid="stStatusWidget"] {
        display: none !important; }
    a { color: #0F766E; }
</style>
"""


def inject_css() -> None:
    """Install the cockpit stylesheet once per app run."""
    st.markdown(CSS, unsafe_allow_html=True)


def esc(value: Any) -> str:
    """Escape untrusted or user-visible text before inserting HTML."""
    return html.escape("" if value is None else str(value), quote=True)


def page_header(kicker: str, title: str, subtitle: str | None = None) -> None:
    """Render the standard page heading."""
    marker = (
        f'<div class="nx-kicker">{esc(kicker)}</div>'
        f'<div class="nx-title">{esc(title)}</div>'
    )
    if subtitle:
        marker += f'<div class="nx-sub">{esc(subtitle)}</div>'
    st.markdown(marker, unsafe_allow_html=True)


def hero(
    kicker: str,
    title: str,
    subtitle: str,
    pills: Sequence[str] = (),
    tone: str = "teal",
) -> None:
    """Render the large landing card used on the overview."""
    pill_html = "".join(
        f'<span class="nx-pill nx-pill-{esc(tone) if index == 0 else "teal"}">'
        f"{esc(pill)}</span>"
        for index, pill in enumerate(pills)
    )
    st.markdown(
        f'<div class="nx-hero"><div class="nx-kicker">{esc(kicker)}</div>'
        f'<div class="nx-title">{esc(title)}</div>'
        f'<div class="nx-sub">{esc(subtitle)}</div>'
        f'<div style="margin-top:1rem">{pill_html}</div></div>',
        unsafe_allow_html=True,
    )


def section(title: str, note: str | None = None) -> None:
    """Render a section label with an optional explanation."""
    st.markdown(f'<div class="nx-section">{esc(title)}</div>', unsafe_allow_html=True)
    if note:
        st.markdown(
            f'<div class="nx-section-note">{esc(note)}</div>',
            unsafe_allow_html=True,
        )


def pills(items: Iterable[tuple[str, str]]) -> str:
    """Return a row of pill badges as HTML."""
    return "".join(
        f'<span class="nx-pill nx-pill-{esc(tone)}">{esc(label)}</span>'
        for label, tone in items
    )


def style_fig(
    fig: Any,
    height: int = 380,
    legend: bool = False,
    margin_left: int = 6,
    margin_bottom: int = 6,
) -> Any:
    """Apply the cockpit's chart typography and grid."""
    fig.update_layout(
        height=height,
        margin={"l": margin_left, "r": 8, "t": 18, "b": margin_bottom},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": FONT_STACK, "size": 12, "color": INK},
        hoverlabel={
            "bgcolor": "#FFFFFF",
            "bordercolor": GRID,
            "font": {"family": FONT_STACK, "size": 12, "color": INK},
        },
        showlegend=legend,
    )
    if legend:
        fig.update_layout(
            legend={
                "orientation": "h",
                "yanchor": "bottom",
                "y": 1.02,
                "x": 0,
                "title": {"text": ""},
            }
        )
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor=GRID,
        tickfont={"size": 11, "color": SLATE},
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=GRID,
        zeroline=False,
        linecolor=GRID,
        tickfont={"size": 11, "color": SLATE},
    )
    return fig
