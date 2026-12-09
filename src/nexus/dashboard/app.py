"""Nexus Streamlit cockpit.

Run from the project root:
    $env:PYTHONPATH='src'
    python -m streamlit run src/nexus/dashboard/app.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from nexus.config import load_config
from nexus.dashboard.research import page_research
from nexus.scoring.capital import capital_summary

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports"

TEAL = "#0F766E"
INK = "#0F172A"
SLATE = "#64748B"
AMBER = "#D97706"
ROSE = "#BE123C"
GRID = "#E2E8F0"

st.set_page_config(
    page_title="Nexus · Global AI Strategy Intelligence",
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
    .block-container { padding-top: 4rem; padding-bottom: 2rem; }
    .nx-kicker { color: #0F766E; font-size: 0.78rem; font-weight: 700;
                 letter-spacing: 0.14em; text-transform: uppercase; }
    .nx-title { color: #0F172A; font-size: 2.0rem; font-weight: 800; line-height: 1.15; }
    .nx-sub { color: #64748B; font-size: 1.0rem; margin-top: 0.3rem; }
    .nx-section { color: #0F172A; font-size: 1.15rem; font-weight: 700; margin-top: 1.4rem; }
    .nx-note { background: #F0FDFA; border-left: 4px solid #0F766E;
               padding: 0.8rem 1rem; color: #134E4A; font-size: 0.9rem; }
    .nx-warn { background: #FFFBEB; border-left: 4px solid #D97706;
               padding: 0.8rem 1rem; color: #78350F; font-size: 0.9rem; }
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_scores() -> pd.DataFrame:
    path = REPORTS / "company_scores.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, dtype={"cik": str, "accession_number": str})


@st.cache_data(show_spinner=False)
def load_signals() -> pd.DataFrame:
    path = ROOT / "data" / "processed" / "nlp_signals.parquet"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_parquet(path)


@st.cache_data(show_spinner=False)
def load_trajectories() -> pd.DataFrame:
    path = REPORTS / "company_trajectories.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


@st.cache_data(show_spinner=False)
def load_capital() -> pd.DataFrame:
    path = REPORTS / "capital_view.csv"
    if path.exists():
        return pd.read_csv(path)
    financials = REPORTS / "company_financials.csv"
    scores = load_scores()
    if not financials.exists() or scores.empty:
        return pd.DataFrame()
    from nexus.scoring.capital import build_capital_view

    return build_capital_view(scores, pd.read_csv(financials))


def fmt_score(value: float) -> str:
    return f"{value:.1f}"


def page_overview(scores: pd.DataFrame) -> None:
    st.markdown(
        '<div class="nx-title">Which companies disclose the most about AI?</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="nx-sub">A global scorecard built from SEC filings, AI mentions, '
        "investment language, and governance disclosure. "
        "Each score uses the company’s latest available annual report.</div>",
        unsafe_allow_html=True,
    )

    if scores.empty:
        st.warning("No scorecard found. Run the pipeline first.")
        return

    top = scores.head(10)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Companies scored", len(scores))
    col2.metric("Median score", fmt_score(scores["ai_strategy_score"].median()))
    col3.metric("Top score", fmt_score(scores["ai_strategy_score"].max()))
    col4.metric("Countries", scores["country"].nunique())

    st.markdown(
        '<div class="nx-section">Top 10 by AI Strategy Score</div>',
        unsafe_allow_html=True,
    )
    fig = px.bar(
        top.sort_values("ai_strategy_score"),
        x="ai_strategy_score",
        y="ticker",
        orientation="h",
        color="ai_strategy_score",
        color_continuous_scale=["#CCFBF1", TEAL],
        labels={"ai_strategy_score": "AI Strategy Score", "ticker": ""},
    )
    fig.update_layout(
        height=420,
        margin={"l": 10, "r": 20, "t": 10, "b": 10},
        coloraxis_showscale=False,
        plot_bgcolor="white",
        paper_bgcolor="white",
        font={"color": INK},
    )
    st.plotly_chart(fig, width="stretch")

    st.markdown('<div class="nx-section">Full scorecard</div>', unsafe_allow_html=True)
    display = scores[
        [
            "ticker",
            "name",
            "country",
            "sector",
            "ai_strategy_score",
            "score_percentile_global",
            "total_ai_mentions",
            "investment_mentions",
            "governance_mentions",
        ]
    ].copy()
    display.columns = [
        "Ticker",
        "Company",
        "Country",
        "Sector",
        "Score",
        "Global percentile",
        "AI mentions",
        "Investment mentions",
        "Governance mentions",
    ]
    display["Score"] = display["Score"].map(lambda x: f"{x:.1f}")
    display["Global percentile"] = display["Global percentile"].map(
        lambda x: f"{x:.0f}%"
    )
    st.dataframe(display, hide_index=True, width="stretch")


def page_company(scores: pd.DataFrame) -> None:
    st.markdown('<div class="nx-kicker">Company detail</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="nx-title">What does one company disclose?</div>',
        unsafe_allow_html=True,
    )

    if scores.empty:
        st.warning("No scorecard found.")
        return

    ticker = st.selectbox("Company", scores["ticker"].tolist())
    row = scores[scores["ticker"] == ticker].iloc[0]

    st.markdown(f"### {row['name']} ({ticker})")
    accession = row.get("accession_number")
    if pd.notna(accession) and pd.notna(row.get("cik")):
        dashed = f"{accession[:10]}-{accession[10:12]}-{accession[12:]}"
        url = f"https://www.sec.gov/Archives/edgar/data/{int(row['cik'])}/{accession}/{dashed}-index.htm"
        st.caption(f"[Form {row['form']} filed {row['filing_date']}]({url})")
    else:
        st.caption(f"Latest filing: {row['filing_date']}")
    c1, c2, c3 = st.columns(3)
    c1.metric("AI Strategy Score", fmt_score(row["ai_strategy_score"]))
    c2.metric("Global percentile", f"{row['score_percentile_global']:.0f}%")
    c3.metric("Sector percentile", f"{row['score_percentile_sector']:.0f}%")

    st.markdown(
        '<div class="nx-section">Signal breakdown</div>', unsafe_allow_html=True
    )
    patent_score = row.get("patent_score")
    patent_display = "n/a" if pd.isna(patent_score) else f"{patent_score:.2f}"
    signal_data = pd.DataFrame(
        {
            "Signal": [
                "Disclosure depth",
                "Investment intensity",
                "MD&A emphasis",
                "Governance mention",
            ],
            "Score (0-1)": [
                row["disclosure_score"],
                row["investment_score"],
                row["mdna_score"],
                row["governance_score"],
            ],
        }
    )
    fig = px.bar(
        signal_data,
        x="Score (0-1)",
        y="Signal",
        orientation="h",
        color="Score (0-1)",
        color_continuous_scale=["#CCFBF1", TEAL],
    )
    fig.update_layout(
        height=300,
        margin={"l": 10, "r": 20, "t": 10, "b": 10},
        coloraxis_showscale=False,
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(
        f"Patent output: {patent_display}. Not integrated yet, so it is excluded "
        "from the composite rather than scored as a neutral placeholder."
    )

    st.markdown('<div class="nx-section">Raw counts</div>', unsafe_allow_html=True)
    st.write(
        f"Total AI mentions: **{int(row['total_ai_mentions'])}** · "
        f"Investment mentions: **{int(row['investment_mentions'])}** · "
        f"Governance mentions: **{int(row['governance_mentions'])}**"
    )


def page_landscape(scores: pd.DataFrame) -> None:
    st.markdown(
        '<div class="nx-kicker">Competitive landscape</div>', unsafe_allow_html=True
    )
    st.markdown(
        '<div class="nx-title">Who leads, by sector and country?</div>',
        unsafe_allow_html=True,
    )

    if scores.empty:
        st.warning("No scorecard found.")
        return

    c1, c2 = st.columns(2)
    with c1:
        sector = scores.groupby("sector", as_index=False)["ai_strategy_score"].mean()
        sector = sector.sort_values("ai_strategy_score", ascending=True)
        fig = px.bar(
            sector,
            x="ai_strategy_score",
            y="sector",
            orientation="h",
            color="ai_strategy_score",
            color_continuous_scale=["#CCFBF1", TEAL],
            labels={"ai_strategy_score": "Mean score", "sector": ""},
        )
        fig.update_layout(
            height=340,
            margin={"l": 10, "r": 10, "t": 10, "b": 10},
            coloraxis_showscale=False,
            plot_bgcolor="white",
            paper_bgcolor="white",
            title="Mean score by sector",
        )
        st.plotly_chart(fig, width="stretch")
    with c2:
        country = scores.groupby("country", as_index=False)["ai_strategy_score"].mean()
        country = country.sort_values("ai_strategy_score", ascending=True)
        fig = px.bar(
            country,
            x="ai_strategy_score",
            y="country",
            orientation="h",
            color="ai_strategy_score",
            color_continuous_scale=["#CCFBF1", TEAL],
            labels={"ai_strategy_score": "Mean score", "country": ""},
        )
        fig.update_layout(
            height=340,
            margin={"l": 10, "r": 10, "t": 10, "b": 10},
            coloraxis_showscale=False,
            plot_bgcolor="white",
            paper_bgcolor="white",
            title="Mean score by country",
        )
        st.plotly_chart(fig, width="stretch")

    st.markdown('<div class="nx-section">US vs China</div>', unsafe_allow_html=True)
    us_cn = scores[scores["country"].isin(["US", "CN"])]
    if not us_cn.empty:
        fig = px.strip(
            us_cn,
            x="country",
            y="ai_strategy_score",
            color="country",
            hover_data=["ticker", "name"],
            labels={"country": "", "ai_strategy_score": "AI Strategy Score"},
        )
        fig.update_layout(
            height=320,
            margin={"l": 10, "r": 10, "t": 10, "b": 10},
            showlegend=False,
            plot_bgcolor="white",
            paper_bgcolor="white",
        )
        st.plotly_chart(fig, width="stretch")


def page_momentum(trajectories: pd.DataFrame) -> None:
    st.markdown(
        '<div class="nx-kicker">Disclosure momentum</div>', unsafe_allow_html=True
    )
    st.markdown(
        '<div class="nx-title">Who is accelerating on AI?</div>', unsafe_allow_html=True
    )
    st.markdown(
        '<div class="nx-sub">Change in AI mentions per 100,000 characters between '
        "each company's first and last observed filing years. This is disclosure "
        "momentum, not AI performance.</div>",
        unsafe_allow_html=True,
    )

    if trajectories.empty:
        st.warning("No trajectory data found. Run the training step first.")
        return

    top_n = st.slider("Companies to show", 5, 30, 15, step=5)
    movers = pd.concat(
        [
            trajectories.nlargest(top_n, "delta"),
            trajectories.nsmallest(top_n, "delta"),
        ]
    ).drop_duplicates(subset=["ticker"])
    movers = movers.sort_values("delta")

    fig = px.bar(
        movers,
        x="delta",
        y="ticker",
        orientation="h",
        color="delta",
        color_continuous_scale=["#FECDD3", "#F8FAFC", TEAL],
        color_continuous_midpoint=0,
        labels={"delta": "Change in AI mentions per 100k characters", "ticker": ""},
        hover_data=["name", "first_year", "last_year"],
    )
    fig.update_layout(
        height=max(360, 24 * len(movers)),
        margin={"l": 10, "r": 20, "t": 10, "b": 10},
        coloraxis_showscale=False,
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    st.plotly_chart(fig, width="stretch")

    st.markdown(
        '<div class="nx-section">Largest increases</div>', unsafe_allow_html=True
    )
    gainers = trajectories.nlargest(10, "delta")[
        [
            "ticker",
            "name",
            "country",
            "first_year",
            "last_year",
            "first_mentions_per_100k",
            "last_mentions_per_100k",
            "delta",
        ]
    ].copy()
    gainers.columns = [
        "Ticker",
        "Company",
        "Country",
        "First year",
        "Last year",
        "First (per 100k chars)",
        "Last (per 100k chars)",
        "Change",
    ]
    st.dataframe(gainers, hide_index=True, width="stretch")

    st.markdown(
        '<div class="nx-section">Largest decreases</div>', unsafe_allow_html=True
    )
    losers = trajectories.nsmallest(10, "delta")[
        [
            "ticker",
            "name",
            "country",
            "first_year",
            "last_year",
            "first_mentions_per_100k",
            "last_mentions_per_100k",
            "delta",
        ]
    ].copy()
    losers.columns = gainers.columns
    st.dataframe(losers, hide_index=True, width="stretch")


def page_capital(scores: pd.DataFrame) -> None:
    st.markdown(
        '<div class="nx-kicker">Capital vs. rhetoric</div>', unsafe_allow_html=True
    )
    st.markdown(
        '<div class="nx-title">Does AI disclosure track what companies spend?</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="nx-sub">Total R&amp;D and capex from SEC XBRL, set against the '
        "filing-based AI score. These are capacity proxies, not disclosed AI budgets."
        "</div>",
        unsafe_allow_html=True,
    )

    view = load_capital()
    if view.empty:
        st.warning(
            "No capital view found. Run `python scripts/build_financials.py` and "
            "`python scripts/build_capital.py`."
        )
        return

    summary = capital_summary(view)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Linked / eligible",
        summary["companies_with_capital"],
        help=(
            f"{summary['companies_with_capital']} of "
            f"{summary['companies_eligible']} eligible companies have usable XBRL facts."
        ),
    )
    col2.metric(
        "Score vs capital",
        f"{summary['spearman_score_vs_capital']:.2f}",
        help="Spearman rank correlation across linked companies.",
    )
    col3.metric(
        "Funded leaders",
        summary["quadrants"]["Funded leaders"]["count"],
        help="Above median AI score and above median capital rank.",
    )
    col4.metric(
        "Disclosure-led",
        summary["quadrants"]["Disclosure-led"]["count"],
        help="Above median AI score, below median capital rank.",
    )

    st.markdown(
        '<div class="nx-warn">The near-zero rank correlation is the finding: what '
        "a company says about AI and what it spends on R&amp;D or capex are different "
        "axes. R&amp;D and capex are total company figures, never AI-specific.</div>",
        unsafe_allow_html=True,
    )

    plotted = view[view["has_capital_data"]].copy()
    colors = {
        "Funded leaders": TEAL,
        "Disclosure-led": AMBER,
        "Capital-led, quiet": "#0284C7",
        "Lagging": SLATE,
    }

    controls = st.columns([2, 2, 3])
    quadrant = controls[0].selectbox(
        "Quadrant",
        options=["All quadrants", *colors],
    )
    sectors = controls[1].multiselect(
        "Sector",
        options=sorted(plotted["sector"].unique()),
        default=[],
        placeholder="All sectors",
    )
    search = controls[2].text_input("Ticker or company", placeholder="e.g. BABA")

    filtered = plotted
    if quadrant != "All quadrants":
        filtered = filtered[filtered["quadrant"] == quadrant]
    if sectors:
        filtered = filtered[filtered["sector"].isin(sectors)]
    if search:
        needle = search.strip().lower()
        filtered = filtered[
            filtered["ticker"].str.lower().str.contains(needle, regex=False)
            | filtered["name"].str.lower().str.contains(needle, regex=False)
        ]

    fig = px.scatter(
        filtered,
        x="ai_strategy_score",
        y="capital_rank",
        color="quadrant",
        color_discrete_map=colors,
        hover_name="ticker",
        hover_data={
            "name": True,
            "sector": True,
            "ai_strategy_score": ":.1f",
            "capital_rank": ":.2f",
            "fin_rnd_intensity": ":.1%",
            "fin_capex_intensity": ":.1%",
            "quadrant": False,
        },
        labels={
            "ai_strategy_score": "AI Strategy Score",
            "capital_rank": "Capital rank (0–1)",
            "quadrant": "Quadrant",
            "fin_rnd_intensity": "R&D / revenue",
            "fin_capex_intensity": "Capex / revenue",
        },
    )
    fig.add_vline(
        x=summary["score_cut"], line_width=1, line_dash="dash", line_color=GRID
    )
    fig.add_hline(y=0.5, line_width=1, line_dash="dash", line_color=GRID)
    fig.update_traces(marker={"size": 11, "opacity": 0.85, "line_width": 0})
    fig.update_layout(
        height=430,
        margin={"l": 80, "r": 10, "t": 10, "b": 10},
        plot_bgcolor="white",
        paper_bgcolor="white",
        font={"color": INK},
        legend_title_text="",
        legend={"orientation": "h", "y": -0.14},
    )
    fig.update_yaxes(range=[-0.02, 1.02], gridcolor=GRID)
    fig.update_xaxes(gridcolor=GRID)
    st.plotly_chart(fig, width="stretch")

    st.markdown('<div class="nx-section">Company detail</div>', unsafe_allow_html=True)
    table = filtered.sort_values("ai_strategy_score", ascending=False).copy()
    table["R&D / revenue"] = table["fin_rnd_intensity"] * 100
    table["Capex / revenue"] = table["fin_capex_intensity"] * 100
    table["Capital rank"] = table["capital_rank"].round(2)
    table = table[
        [
            "ticker",
            "name",
            "ai_strategy_score",
            "Capital rank",
            "R&D / revenue",
            "Capex / revenue",
        ]
    ]
    table.columns = [
        "Ticker",
        "Company",
        "AI score",
        "Capital rank",
        "R&D %",
        "Capex %",
    ]
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "Ticker": st.column_config.TextColumn(width=65),
            "Company": st.column_config.TextColumn(width=150),
            "AI score": st.column_config.NumberColumn(format="%.1f", width=70),
            "Capital rank": st.column_config.NumberColumn(format="%.2f", width=75),
            "R&D %": st.column_config.NumberColumn(format="%.1f", width=75),
            "Capex %": st.column_config.NumberColumn(format="%.1f", width=75),
        },
    )
    st.caption(
        "R&D % and Capex % are ratios to revenue. `None` means the issuer did "
        "not tag that concept; it is not zero."
    )

    with st.expander("How capital rank is built"):
        st.markdown(
            """
Capital rank averages each company's **sector percentile** on R&D intensity
and capex intensity, using whichever facts are disclosed. Sectors with fewer
than five peers fall back to the global percentile. Companies with no usable
XBRL fact are excluded, not scored as zero.

- **Funded leaders**: above the score median and above 0.5 capital rank.
- **Disclosure-led**: above the score median, below 0.5 capital rank.
- **Capital-led, quiet**: below the score median, above 0.5 capital rank.
- **Lagging**: below both.

`R&D` is total research and development expense; `capex` is payments for
property, plant and equipment. Neither is an AI-specific disclosure. Ratios
are computed inside one currency and are never converted across currencies.
"""
        )


def page_methodology(scores: pd.DataFrame) -> None:
    st.markdown('<div class="nx-kicker">Methodology</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="nx-title">How the score is built.</div>', unsafe_allow_html=True
    )

    st.markdown(
        """
<div class="nx-note">
<b>Composite AI Strategy Score</b> = weighted sum of four active normalized
signals: disclosure depth (44%), investment intensity (28%), MD&amp;A emphasis
(17%), and governance mention (11%). These are the configured weights
(40/25/15/10) renormalized after the patent signal is excluded. Each signal is
min-max normalized across the sample and multiplied by 100.
</div>
""",
        unsafe_allow_html=True,
    )

    st.markdown("#### Data sources")
    st.markdown(
        """
- **SEC EDGAR** 10-K / 20-F / 40-F annual filings (filed 2022–2026) for configured companies.
- **AI keyword dictionary** covering artificial intelligence, machine learning,
  deep learning, large language models, generative AI, computer vision, NLP,
  reinforcement learning, AI ethics, and AI governance.
- **Section-level parsing** of Item 1 (Business), Item 1A (Risk Factors), and
  Item 7 (MD&A) to separate disclosure depth from generic mentions.
"""
    )

    st.markdown("#### What this measures — and what it does not")
    st.markdown(
        """
- It measures **what companies tell regulators**, not what they actually deploy.
- It is **not** a stock recommendation or a measure of AI profitability.
- Patent output is **excluded** until USPTO data is integrated; it is not
  scored as a neutral 0.5 placeholder.
- Hiring intensity is not claimed: there is no live job-postings feed.
- The score is **relative** to the sample; adding companies changes the percentiles.
"""
    )

    st.markdown(
        '<div class="nx-warn">This is a feasibility study and a portfolio project. '
        "It is not investment advice, a regulatory score, or a production diligence tool.</div>",
        unsafe_allow_html=True,
    )


def main() -> None:
    config = load_config()
    scores = load_scores()
    trajectories = load_trajectories()

    with st.sidebar:
        st.markdown("## Nexus")
        st.caption("Global AI Strategy Intelligence")
        page = st.radio(
            "View",
            [
                "Peer research",
                "Overview",
                "Company detail",
                "Competitive landscape",
                "Disclosure momentum",
                "Capital vs. rhetoric",
                "Methodology",
            ],
        )
        st.divider()
        st.caption(
            f"Universe: {len(config['companies'])} companies · "
            f"Forms: {', '.join(config['sec']['forms'])} · "
            f"Filed {min(config['sec']['years'])}–{max(config['sec']['years'])}"
        )
        st.caption("Source: SEC EDGAR. Scores are relative, not absolute.")

    if page == "Peer research":
        page_research(scores, ROOT)
    elif page == "Overview":
        page_overview(scores)
    elif page == "Company detail":
        page_company(scores)
    elif page == "Competitive landscape":
        page_landscape(scores)
    elif page == "Disclosure momentum":
        page_momentum(trajectories)
    elif page == "Capital vs. rhetoric":
        page_capital(scores)
    else:
        page_methodology(scores)


if __name__ == "__main__":
    main()
