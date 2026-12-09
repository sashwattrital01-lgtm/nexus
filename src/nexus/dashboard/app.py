"""Nexus Streamlit cockpit.

Run from the project root:
    $env:PYTHONPATH='src'
    python -m streamlit run src/nexus/dashboard/app.py
"""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from nexus import __version__
from nexus.config import load_config
from nexus.dashboard.insights import (
    company_brief,
    company_trend,
    filter_scores,
    latest_filing_excerpts,
    peer_frame,
    quality_notes,
    scenario_scores,
    score_contributions,
    sec_filing_url,
    weight_frame,
)
from nexus.dashboard.research import page_research
from nexus.dashboard.ui import (
    AMBER,
    BLUE,
    GRID,
    INK,
    ROSE,
    SECTOR_COLORS,
    SIGNAL_COLORS,
    SLATE,
    TEAL,
    esc,
    hero,
    inject_css,
    page_header,
    pills,
    section,
    style_fig,
)
from nexus.scoring.capital import capital_summary

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports"
GITHUB = "https://github.com/sashwattrital01-lgtm/nexus"
DOCS = f"{GITHUB}/blob/main"

st.set_page_config(
    page_title="Nexus · Global AI Strategy Intelligence",
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()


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


@st.cache_data(show_spinner=False)
def load_summary() -> dict[str, Any]:
    path = REPORTS / "summary.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def load_bundle() -> dict[str, Any] | None:
    path = REPORTS / "research_bundle.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def _rank_of(scores: pd.DataFrame, ticker: str) -> int:
    row = scores[scores["ticker"] == ticker]
    if row.empty:
        return 0
    score = row.iloc[0]["ai_strategy_score"]
    return int((scores["ai_strategy_score"] > score).sum() + 1)


def _latest_filing(scores: pd.DataFrame) -> str:
    if scores.empty or "filing_date" not in scores.columns:
        return "n/a"
    dates = pd.to_datetime(scores["filing_date"], errors="coerce").dropna()
    if dates.empty:
        return "n/a"
    return dates.max().strftime("%b %Y")


def _download(
    frame: pd.DataFrame,
    label: str,
    file_name: str,
    key: str | None = None,
) -> None:
    st.download_button(
        label,
        frame.to_csv(index=False),
        file_name=file_name,
        mime="text/csv",
        key=key,
    )


def _country_options(scores: pd.DataFrame) -> list[str]:
    return sorted(scores["country"].dropna().unique().tolist())


def _sector_options(scores: pd.DataFrame) -> list[str]:
    return sorted(scores["sector"].dropna().unique().tolist())


def _source_url(row: pd.Series) -> str | None:
    return sec_filing_url(row.get("cik"), row.get("accession_number"))


def page_overview(
    scores: pd.DataFrame,
    summary: dict[str, Any],
    trajectories: pd.DataFrame,
) -> None:
    if scores.empty:
        st.warning("No scorecard found. Run the pipeline first.")
        return

    latest = _latest_filing(scores)
    hero(
        "Global AI strategy intelligence",
        "Which companies actually describe an AI strategy?",
        "Nexus reads annual SEC filings, scores disclosed AI strategy, and links "
        "each result to the filing behind it. The newest release adds a company "
        "deep-dive, peer context, score decomposition and a reweighting lab.",
        pills=(
            f"{summary.get('companies_scored', len(scores))} companies",
            f"{summary.get('filings', '—')} annual filings",
            "SEC EDGAR only",
            f"v{__version__}",
        ),
    )

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Companies",
        summary.get("companies_scored", len(scores)),
        help="Companies with at least one annual filing in the sample.",
    )
    col2.metric(
        "Filings",
        summary.get("filings", "—"),
        help="10-K, 20-F and 40-F reports filed 2022–2026.",
    )
    col3.metric(
        "Median",
        f"{scores['ai_strategy_score'].median():.1f}",
        help="Median sample-relative composite score, 0–100.",
    )
    capital = summary.get("capital", {})
    linked = capital.get("companies_with_capital")
    eligible = capital.get("companies_eligible")
    coverage = capital.get("coverage")
    col4.metric(
        "Capital cover",
        f"{coverage * 100:.0f}%" if coverage is not None else "n/a",
        help=(
            f"{linked} of {eligible} eligible companies have usable SEC XBRL "
            "revenue and intensity facts."
        ),
    )

    left, right = st.columns([1.35, 1])
    with left:
        section("Leaders", "Top 10 by the composite AI Strategy Score.")
        top = scores.nlargest(10, "ai_strategy_score").sort_values("ai_strategy_score")
        fig = px.bar(
            top,
            x="ai_strategy_score",
            y="ticker",
            orientation="h",
            color="ai_strategy_score",
            color_continuous_scale=["#CCFBF1", TEAL],
            hover_name="name",
            hover_data={
                "sector": True,
                "country": True,
                "ai_strategy_score": ":.1f",
                "total_ai_mentions": True,
            },
            labels={"ai_strategy_score": "AI Strategy Score", "ticker": ""},
        )
        fig.update_traces(
            texttemplate="%{x:.1f}",
            textposition="outside",
            cliponaxis=False,
            marker_line_width=0,
        )
        fig.update_xaxes(
            range=[0, max(10, top["ai_strategy_score"].max() * 1.14)],
            showgrid=True,
            gridcolor=GRID,
        )
        style_fig(fig, height=390, margin_left=4)
        fig.update_layout(coloraxis_showscale=False)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption(
            f"Latest filing in the sample: {latest}. Scores are relative to these "
            f"{len(scores)} companies."
        )

    with right:
        section("Distribution", "The median is 27; the top decile starts above 40.")
        median = scores["ai_strategy_score"].median()
        top_decile = scores["ai_strategy_score"].quantile(0.90)
        fig = px.histogram(
            scores,
            x="ai_strategy_score",
            nbins=24,
            color_discrete_sequence=[TEAL],
            labels={"ai_strategy_score": "AI Strategy Score"},
        )
        fig.update_traces(marker_line_width=0)
        fig.add_vline(
            x=median,
            line_width=1.4,
            line_dash="dash",
            line_color=SLATE,
            annotation_text=f"Median {median:.1f}",
            annotation_position="top",
        )
        fig.add_vline(
            x=top_decile,
            line_width=1.2,
            line_dash="dot",
            line_color=AMBER,
            annotation_text=f"P90 {top_decile:.1f}",
            annotation_position="top right",
        )
        fig.update_yaxes(title="Companies")
        style_fig(fig, height=390)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption(
            "A high score means more disclosed strategic language, not a better "
            "AI product or a stronger financial return."
        )

    section(
        "What drives the leaders",
        "Each bar decomposes the score into weighted signal points.",
    )
    leader = scores.nlargest(8, "ai_strategy_score")
    rows: list[dict[str, Any]] = []
    for _, row in leader.iterrows():
        contributions = score_contributions(row)
        for _, signal in contributions.iterrows():
            rows.append(
                {
                    "ticker": row["ticker"],
                    "signal": signal["short"],
                    "points": signal["points"],
                }
            )
    stacked = pd.DataFrame(rows)
    order = leader.sort_values("ai_strategy_score")["ticker"].tolist()
    fig = px.bar(
        stacked,
        x="points",
        y="ticker",
        color="signal",
        orientation="h",
        category_orders={
            "ticker": order,
            "signal": [key for key in SIGNAL_COLORS],
        },
        color_discrete_map=SIGNAL_COLORS,
        labels={"points": "Weighted points", "ticker": "", "signal": ""},
    )
    fig.update_traces(marker_line_width=0)
    style_fig(fig, height=330, legend=True)
    fig.update_xaxes(showgrid=True, gridcolor=GRID)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.caption(
        "Disclosure depth carries 44.4% of the active weight, investment 27.8%, "
        "MD&A 16.7% and governance 11.1%. Patent output is excluded."
    )

    left, right = st.columns([1, 1])
    with left:
        section("Sector averages", "Mean composite score by GICS sector.")
        sector = (
            scores.groupby("sector", as_index=False)
            .agg(score=("ai_strategy_score", "mean"), companies=("ticker", "nunique"))
            .sort_values("score")
        )
        fig = px.bar(
            sector,
            x="score",
            y="sector",
            orientation="h",
            color="score",
            color_continuous_scale=["#F1F5F9", TEAL],
            hover_data={"companies": True, "score": ":.1f"},
            labels={"score": "Mean score", "sector": ""},
        )
        fig.update_traces(marker_line_width=0)
        style_fig(fig, height=340)
        fig.update_layout(coloraxis_showscale=False)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    with right:
        section("Fastest movers", "Change in AI mentions per 100k characters.")
        if trajectories.empty:
            st.info("No trajectory table found.")
        else:
            movers = trajectories.nlargest(8, "delta").copy()
            movers["Change"] = movers["delta"].map(lambda value: f"+{value:.1f}")
            movers["Years"] = (
                movers["first_year"].astype(str) + "–" + movers["last_year"].astype(str)
            )
            table = movers[["ticker", "name", "Change", "Years"]]
            table.columns = ["Ticker", "Company", "Δ per 100k", "Years"]
            st.dataframe(table, hide_index=True, width="stretch", height=340)
            st.caption(
                "Length-adjusted disclosure momentum, not AI performance. "
                "Open Disclosure momentum for the full distribution."
            )

    st.markdown(
        '<div class="nx-note">Read the score as <b>disclosed strategic '
        "commitment</b>. It cannot establish deployment, capability or return. "
        "The capital view adds total-company R&D and capex as capacity proxies, "
        "never as AI-specific spend.</div>",
        unsafe_allow_html=True,
    )


def page_leaderboard(scores: pd.DataFrame, capital_view: pd.DataFrame) -> None:
    page_header(
        "Full universe",
        "Leaderboard",
        "Search, filter and export the complete 170-company scorecard. Every "
        "row links back to the SEC filing used for the latest score.",
    )
    if scores.empty:
        st.warning("No scorecard found.")
        return

    with st.container(border=True):
        query = st.text_input(
            "Search",
            placeholder="Search 170 companies by ticker or name",
            label_visibility="collapsed",
        )
        col1, col2, col3 = st.columns([1.15, 1.15, 0.85])
        countries = col1.multiselect(
            "Country",
            _country_options(scores),
            placeholder="All countries",
        )
        sectors = col2.multiselect(
            "Sector",
            _sector_options(scores),
            placeholder="All sectors",
        )
        eligible_only = col3.toggle(
            "Eligible only",
            value=False,
            help="Companies with at least three AI mentions in the latest filing.",
        )

    filtered = filter_scores(
        scores,
        countries=countries,
        sectors=sectors,
        query=query,
        eligible_only=eligible_only,
    )
    if filtered.empty:
        st.info("No companies match these filters. Clear one of them to continue.")
        return

    table = filtered.sort_values("ai_strategy_score", ascending=False).copy()
    table["Global rank"] = table["ai_strategy_score"].rank(
        ascending=False, method="min"
    )
    table["Filing"] = [_source_url(row) for _, row in table.iterrows()]
    capital = capital_view[["ticker", "capital_rank", "quadrant"]]
    table = table.merge(capital, on="ticker", how="left")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Matches", len(table), help="Companies after the active filters.")
    col2.metric("Median", f"{table['ai_strategy_score'].median():.1f}")
    leader = table.iloc[0]
    col3.metric(
        "Top score",
        f"{leader['ai_strategy_score']:.1f}",
        help=f"{leader['name']} ({leader['ticker']})",
    )
    col4.metric("Countries", table["country"].nunique())

    display = table[
        [
            "Global rank",
            "ticker",
            "name",
            "country",
            "sector",
            "ai_strategy_score",
            "capital_rank",
            "Filing",
        ]
    ].copy()
    display.columns = [
        "Rank",
        "Ticker",
        "Company",
        "Country",
        "Sector",
        "Score",
        "Capital rank",
        "Filing",
    ]
    st.dataframe(
        display,
        hide_index=True,
        width="stretch",
        height=620,
        column_config={
            "Rank": st.column_config.NumberColumn(format="%d", width=40),
            "Ticker": st.column_config.TextColumn(width=52),
            "Company": st.column_config.TextColumn(width=155),
            "Country": st.column_config.TextColumn(width=75),
            "Sector": st.column_config.TextColumn(width=145),
            "Score": st.column_config.ProgressColumn(
                "Score", min_value=0, max_value=100, format="%.1f", width=88
            ),
            "Capital rank": st.column_config.NumberColumn(format="%.2f", width=82),
            "Filing": st.column_config.LinkColumn(display_text="SEC", width=50),
        },
    )
    st.caption(
        "Percentiles and mention counts are included in the download and in "
        "Company 360. Capital rank is blank when usable XBRL facts are missing, "
        "not zero."
    )
    download = table[
        [
            "Global rank",
            "ticker",
            "name",
            "country",
            "sector",
            "ai_strategy_score",
            "score_percentile_global",
            "score_percentile_sector",
            "total_ai_mentions",
            "capital_rank",
            "quadrant",
            "Filing",
        ]
    ].rename(columns={"Filing": "filing_url"})
    _download(download, "Download filtered scorecard", "nexus-scorecard.csv")


def page_company(
    scores: pd.DataFrame,
    trajectories: pd.DataFrame,
    signals: pd.DataFrame,
    capital_view: pd.DataFrame,
    bundle: dict[str, Any] | None,
) -> None:
    if scores.empty:
        st.warning("No scorecard found.")
        return

    ordered = scores.sort_values("ai_strategy_score", ascending=False)
    tickers = ordered["ticker"].tolist()
    names = ordered.set_index("ticker")["name"].to_dict()
    requested = str(st.query_params.get("ticker", "")).upper()
    index = tickers.index(requested) if requested in tickers else 0
    ticker = st.selectbox(
        "Company",
        tickers,
        index=index,
        format_func=lambda value: f"{value} · {names.get(value, value)}",
        key="company-select",
    )
    if st.query_params.get("ticker") != ticker:
        st.query_params["ticker"] = ticker

    row = scores[scores["ticker"] == ticker].iloc[0]
    capital_row = None
    if not capital_view.empty:
        match = capital_view[capital_view["ticker"] == ticker]
        if not match.empty:
            capital_row = match.iloc[0]
    trajectory_row = None
    if not trajectories.empty:
        match = trajectories[trajectories["ticker"] == ticker]
        if not match.empty:
            trajectory_row = match.iloc[0]

    source = _source_url(row)
    form = str(row["form"])
    meta = pills(
        [
            (f"{row['sector']}", "teal"),
            (f"{row['country']}", "blue"),
            (f"Form {form}", "slate"),
            (f"Filed {row['filing_date']}", "slate"),
            (
                "Eligible" if bool(row["eligible"]) else "Below threshold",
                "teal" if bool(row["eligible"]) else "amber",
            ),
        ]
    )
    st.markdown(
        f'<div class="nx-kicker">Company 360</div>'
        f'<div class="nx-title">{esc(row["name"])}</div>'
        f'<div class="nx-meta" style="margin-top:.25rem">'
        f"{esc(ticker)} · latest annual report in the sample</div>"
        f'<div style="margin-top:.65rem">{meta}</div>',
        unsafe_allow_html=True,
    )

    global_rank = _rank_of(scores, ticker)
    sector_scores = scores[scores["sector"] == row["sector"]]
    sector_rank = int(
        (sector_scores["ai_strategy_score"] > row["ai_strategy_score"]).sum() + 1
    )
    capital_rank = (
        f"{capital_row['capital_rank']:.2f}"
        if capital_row is not None and bool(capital_row.get("has_capital_data"))
        else "n/a"
    )
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("AI Strategy Score", f"{row['ai_strategy_score']:.1f}")
    col2.metric("Global position", f"#{global_rank}", help=f"of {len(scores)}")
    col3.metric(
        "Sector position",
        f"#{sector_rank}",
        help=f"of {len(sector_scores)} in {row['sector']}",
    )
    col4.metric(
        "Capital rank",
        capital_rank,
        help="Sector-relative R&D and capex intensity. Not AI-specific spend.",
    )

    notes = quality_notes(row, capital_row)
    if notes:
        with st.expander(f"Data quality notes ({len(notes)})", expanded=False):
            for note in notes:
                st.markdown(f"- {note}")

    left, right = st.columns([1.25, 1])
    with left:
        section(
            "Disclosure momentum",
            "AI mentions per 100,000 characters in each annual filing.",
        )
        trend = company_trend(signals, ticker)
        if trend.empty:
            st.info("No filing-level signal history is available for this company.")
        else:
            fig = px.line(
                trend,
                x="year",
                y="density",
                markers=True,
                color_discrete_sequence=[TEAL],
                labels={
                    "year": "Filing year",
                    "density": "Mentions per 100k characters",
                },
                hover_data={
                    "mentions": True,
                    "filings": True,
                    "investment_mentions": True,
                },
            )
            fig.update_traces(line_width=3, marker_size=9)
            first = trend.iloc[0]
            last = trend.iloc[-1]
            fig.add_annotation(
                x=last["year"],
                y=last["density"],
                text=f"{last['density']:.1f}",
                showarrow=True,
                arrowhead=0,
                ax=18,
                ay=-20,
                font={"size": 11, "color": TEAL},
                bgcolor="#F0FDFA",
                bordercolor="#99F6E4",
            )
            style_fig(fig, height=330)
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            st.caption(
                f"{int(first['year'])}: {first['density']:.1f} → "
                f"{int(last['year'])}: {last['density']:.1f} per 100k characters. "
                "This is disclosure momentum, not deployed capability."
            )

    with right:
        section(
            "Score decomposition",
            "Weighted points from the four active signals.",
        )
        contributions = score_contributions(row)
        labels = contributions["short"].tolist() + ["Score"]
        values = contributions["points"].tolist() + [0.0]
        text = [f"{value:.1f}" for value in contributions["points"]] + [
            f"{contributions['points'].sum():.1f}"
        ]
        fig = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=["relative"] * 4 + ["total"],
                x=labels,
                y=values,
                text=text,
                textposition="outside",
                connector={"line": {"color": GRID}},
                increasing={"marker": {"color": TEAL}},
                totals={"marker": {"color": INK}},
                hovertemplate="%{x}: %{y:.1f} points<extra></extra>",
            )
        )
        style_fig(fig, height=330)
        fig.update_yaxes(
            range=[0, max(10, contributions["points"].sum() * 1.22)],
            title="Points",
        )
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption(
            "Each bar is weight × normalized signal × 100. Weights renormalize "
            "to 44.4 / 27.8 / 16.7 / 11.1 after patents are excluded."
        )

    left, right = st.columns([1.15, 1])
    with left:
        section("Sector position", f"Top {min(9, len(sector_scores))} peers by score.")
        peers = peer_frame(scores, row, limit=9)
        fig = px.bar(
            peers,
            x="ai_strategy_score",
            y="ticker",
            orientation="h",
            color="is_selected",
            color_discrete_map={True: TEAL, False: "#CBD5E1"},
            hover_name="name",
            hover_data={"country": True, "ai_strategy_score": ":.1f"},
            labels={"ai_strategy_score": "AI Strategy Score", "ticker": ""},
        )
        fig.update_traces(marker_line_width=0)
        fig.update_xaxes(showgrid=True, gridcolor=GRID)
        style_fig(fig, height=330)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption(
            f"Sector median: {sector_scores['ai_strategy_score'].median():.1f}. "
            f"{ticker} is highlighted."
        )

    with right:
        section(
            "Capital capacity", "Total-company XBRL facts from the same SEC source."
        )
        has_capital = capital_row is not None and bool(
            capital_row.get("has_capital_data")
        )
        if not has_capital:
            st.info(
                "No usable XBRL revenue and intensity facts. This company is "
                "excluded from the capital view, not scored as zero."
            )
        else:
            c1, c2 = st.columns(2)
            c1.metric(
                "R&D / revenue",
                f"{capital_row['fin_rnd_intensity'] * 100:.1f}%"
                if pd.notna(capital_row["fin_rnd_intensity"])
                else "n/a",
            )
            c2.metric(
                "Capex / revenue",
                f"{capital_row['fin_capex_intensity'] * 100:.1f}%"
                if pd.notna(capital_row["fin_capex_intensity"])
                else "n/a",
            )
            quad = str(capital_row.get("quadrant", "n/a"))
            revenue = capital_row.get("fin_revenue_billions")
            currency = capital_row.get("fin_currency", "")
            revenue_text = f"{revenue:.1f}B {currency}" if pd.notna(revenue) else "n/a"
            st.markdown(
                f'<div class="nx-meta" style="margin-top:.45rem">'
                f"Revenue {esc(revenue_text)} · Capital rank "
                f"{capital_row['capital_rank']:.2f} · {esc(quad)}</div>",
                unsafe_allow_html=True,
            )
            st.caption(
                "R&D and capex are total-company capacity proxies, never "
                "AI-specific budgets. Ratios stay inside the reporting currency."
            )

        if trajectory_row is not None:
            st.markdown(
                f'<div class="nx-meta" style="margin-top:.7rem">'
                f"Disclosure change: <b>{trajectory_row['delta']:+.1f}</b> per "
                f"100k characters between {int(trajectory_row['first_year'])} and "
                f"{int(trajectory_row['last_year'])}.</div>",
                unsafe_allow_html=True,
            )

    section("Filing evidence", "Excerpts from the latest annual report in the sample.")
    latest, excerpts = latest_filing_excerpts(bundle, ticker) if bundle else (None, [])
    if latest is None:
        st.info("No research bundle is available for this company.")
    else:
        tool1, tool2 = st.columns([1, 3])
        if source:
            tool1.link_button("Open the SEC filing", source)
        tool2.caption(
            f"Form {latest['form']} filed {latest['filing_date']} · "
            f"{latest['total_ai_mentions']} AI mentions · "
            f"{latest['word_count']:,} extracted words"
        )
        if not excerpts:
            st.info("The dictionary found no AI mentions in this extracted filing.")
        for excerpt in excerpts:
            st.markdown(
                f'<div class="nx-quote">{esc(" ".join(excerpt["text"].split()))}</div>',
                unsafe_allow_html=True,
            )
            st.caption(
                f"Extracted-text characters {excerpt['start']}–{excerpt['end']} · "
                "read the surrounding statement in the original filing."
            )

    brief = company_brief(
        row,
        scores,
        capital_row=capital_row,
        trajectory_row=trajectory_row,
        excerpts=excerpts,
    )
    st.download_button(
        "Download company brief",
        brief,
        file_name=f"nexus-{ticker.lower()}-brief.md",
        mime="text/markdown",
    )
    st.caption(
        "The brief contains the score decomposition, peer context, capital "
        "proxies and source-linked excerpts. It is generated locally from "
        "committed artifacts."
    )


def page_landscape(scores: pd.DataFrame) -> None:
    page_header(
        "Competitive landscape",
        "Who leads, by sector and country?",
        "Aggregate the scorecard across the 11 GICS sectors and eight countries, "
        "then inspect where the sample is thin.",
    )
    if scores.empty:
        st.warning("No scorecard found.")
        return

    col1, col2 = st.columns([1, 3])
    metric = col1.segmented_control(
        "Aggregate",
        ["Mean", "Median"],
        default="Mean",
        label_visibility="collapsed",
    )
    eligible_only = col2.toggle(
        "Eligible companies only",
        value=False,
        help="Exclude companies below the minimum AI-mention threshold.",
    )
    frame = filter_scores(scores, eligible_only=eligible_only)
    if frame.empty:
        st.info("No companies remain after the filter.")
        return
    aggregate = "mean" if metric == "Mean" else "median"

    section("Score heatmap", "Blank cells mean no scored company in that pairing.")
    pivot = frame.pivot_table(
        index="sector",
        columns="country",
        values="ai_strategy_score",
        aggfunc=aggregate,
    )
    pivot = pivot.reindex(index=sorted(pivot.index), columns=sorted(pivot.columns))
    text = pivot.map(lambda value: "" if pd.isna(value) else f"{value:.0f}")
    fig = go.Figure(
        go.Heatmap(
            z=pivot.values,
            x=pivot.columns.tolist(),
            y=pivot.index.tolist(),
            colorscale=[[0, "#F0FDFA"], [0.55, "#5EEAD4"], [1, TEAL]],
            text=text.values,
            texttemplate="%{text}",
            hovertemplate="%{y} · %{x}<br>%{z:.1f}<extra></extra>",
            colorbar={"title": "Score", "thickness": 12},
            xgap=3,
            ygap=3,
        )
    )
    style_fig(fig, height=470)
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(showgrid=False)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    left, right = st.columns(2)
    with left:
        section(
            "Sector averages", "Companies are not equally distributed across sectors."
        )
        sector = (
            frame.groupby("sector", as_index=False)
            .agg(
                score=("ai_strategy_score", aggregate),
                companies=("ticker", "nunique"),
            )
            .sort_values("score")
        )
        fig = px.bar(
            sector,
            x="score",
            y="sector",
            orientation="h",
            color="score",
            color_continuous_scale=["#F1F5F9", TEAL],
            hover_data={"companies": True, "score": ":.1f"},
            labels={"score": f"{metric} score", "sector": ""},
        )
        fig.update_traces(marker_line_width=0)
        style_fig(fig, height=360)
        fig.update_layout(coloraxis_showscale=False)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    with right:
        section(
            "Country averages", "Country means mix sector composition and sample size."
        )
        country = (
            frame.groupby("country", as_index=False)
            .agg(
                score=("ai_strategy_score", aggregate), companies=("ticker", "nunique")
            )
            .sort_values("score")
        )
        fig = px.bar(
            country,
            x="score",
            y="country",
            orientation="h",
            color="score",
            color_continuous_scale=["#F1F5F9", BLUE],
            hover_data={"companies": True, "score": ":.1f"},
            labels={"score": f"{metric} score", "country": ""},
        )
        fig.update_traces(marker_line_width=0)
        style_fig(fig, height=360)
        fig.update_layout(coloraxis_showscale=False)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    section("United States and China", "The two largest country groups in the sample.")
    us_cn = frame[frame["country"].isin(["US", "CN"])]
    if us_cn.empty:
        st.info("No US or Chinese companies remain after the filter.")
    else:
        fig = px.strip(
            us_cn,
            x="country",
            y="ai_strategy_score",
            color="country",
            color_discrete_map={"US": BLUE, "CN": ROSE},
            hover_name="name",
            hover_data={"ticker": True, "sector": True},
            labels={"country": "", "ai_strategy_score": "AI Strategy Score"},
        )
        fig.update_traces(marker={"size": 9, "opacity": 0.7})
        style_fig(fig, height=330)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        us_mean = us_cn.loc[us_cn["country"] == "US", "ai_strategy_score"].mean()
        cn_mean = us_cn.loc[us_cn["country"] == "CN", "ai_strategy_score"].mean()
        st.caption(
            f"US mean {us_mean:.1f} across "
            f"{(us_cn['country'] == 'US').sum()} companies; China mean "
            f"{cn_mean:.1f} across {(us_cn['country'] == 'CN').sum()}. "
            "Country means mix sector composition and filing structure; they are "
            "not national estimates of AI investment."
        )


def page_momentum(scores: pd.DataFrame, trajectories: pd.DataFrame) -> None:
    page_header(
        "Disclosure momentum",
        "Who is accelerating on AI?",
        "Change in AI mentions per 100,000 characters between each company's "
        "first and last observed filing years. This measures disclosure, not "
        "AI performance.",
    )
    if trajectories.empty:
        st.warning("No trajectory data found. Run the training step first.")
        return

    frame = trajectories.merge(
        scores[["ticker", "eligible", "ai_strategy_score"]],
        on="ticker",
        how="left",
    )
    with st.container(border=True):
        col1, col2, col3 = st.columns([2, 2, 1])
        top_n = col1.slider("Companies to show on each side", 5, 30, 12, step=1)
        sectors = col2.multiselect(
            "Sector",
            sorted(frame["sector"].dropna().unique()),
            placeholder="All sectors",
        )
        eligible_only = col3.toggle("Eligible only", value=True)

    if eligible_only:
        frame = frame[frame["eligible"].fillna(False).astype(bool)]
    if sectors:
        frame = frame[frame["sector"].isin(sectors)]
    if frame.empty:
        st.info("No companies match these filters.")
        return

    rho = frame["delta"].corr(frame["ai_strategy_score"], method="spearman")
    gainers = frame.nlargest(top_n, "delta")
    losers = frame.nsmallest(top_n, "delta")
    movers = pd.concat([gainers, losers]).drop_duplicates(subset=["ticker"])
    movers = movers.sort_values("delta")
    rising = float((frame["delta"] > 0).mean() * 100)
    declined = int((frame["delta"] < 0).sum())

    col1, col2, col3, col4 = st.columns(4)
    leader = frame.loc[frame["delta"].idxmax()]
    col1.metric(
        "Largest increase",
        f"{leader['delta']:+.1f}",
        help=f"{leader['ticker']} · per 100k characters",
    )
    col2.metric("Median change", f"{frame['delta'].median():+.1f}")
    col3.metric("Companies rising", f"{rising:.0f}%")
    col4.metric(
        "Momentum vs level",
        f"{rho:+.2f}",
        help="Spearman correlation between disclosure momentum and current score.",
    )

    section(
        "Largest moves",
        "Diverging bars show increases and decreases in length-adjusted mentions.",
    )
    fig = px.bar(
        movers,
        x="delta",
        y="ticker",
        orientation="h",
        color="delta",
        color_continuous_scale=["#FECDD3", "#F8FAFC", TEAL],
        color_continuous_midpoint=0,
        hover_name="name",
        hover_data={
            "first_year": True,
            "last_year": True,
            "first_mentions_per_100k": ":.1f",
            "last_mentions_per_100k": ":.1f",
        },
        labels={"delta": "Change per 100k characters", "ticker": ""},
    )
    fig.update_traces(marker_line_width=0)
    style_fig(fig, height=max(380, 22 * len(movers)))
    fig.update_layout(coloraxis_showscale=False)
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor=SLATE)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    section(
        "Momentum versus level",
        "Does a company that is accelerating already score highly?",
    )
    fig = px.scatter(
        frame,
        x="ai_strategy_score",
        y="delta",
        color="sector",
        color_discrete_map=SECTOR_COLORS,
        hover_name="name",
        hover_data={
            "ticker": True,
            "first_year": True,
            "last_year": True,
            "delta": ":.1f",
        },
        labels={
            "ai_strategy_score": "Current AI Strategy Score",
            "delta": "Change per 100k characters",
            "sector": "",
        },
    )
    fig.add_hline(y=0, line_width=1, line_color=SLATE, line_dash="dot")
    fig.add_vline(
        x=frame["ai_strategy_score"].median(),
        line_width=1,
        line_color=GRID,
        line_dash="dash",
    )
    fig.update_traces(marker={"size": 9, "opacity": 0.75, "line_width": 0})
    style_fig(fig, height=420, legend=True)
    fig.update_xaxes(showgrid=True, gridcolor=GRID)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.caption(
        f"Spearman ρ = {rho:+.2f}. A weak relationship means momentum and current "
        "disclosure level are different questions; neither implies capability."
    )

    left, right = st.columns(2)

    def _mover_table(rows: pd.DataFrame) -> pd.DataFrame:
        table = rows[
            [
                "ticker",
                "name",
                "first_year",
                "last_year",
                "delta",
                "last_mentions_per_100k",
            ]
        ].copy()
        table["Years"] = (
            table["first_year"].astype(str) + "–" + table["last_year"].astype(str)
        )
        table = table[["ticker", "name", "Years", "delta", "last_mentions_per_100k"]]
        table.columns = ["Ticker", "Company", "Years", "Change", "Last / 100k"]
        return table.round(1)

    with left:
        section("Largest increases")
        st.dataframe(
            _mover_table(gainers.nlargest(8, "delta")),
            hide_index=True,
            width="stretch",
            height=345,
            column_config={
                "Ticker": st.column_config.TextColumn(width=55),
                "Company": st.column_config.TextColumn(width=175),
                "Years": st.column_config.TextColumn(width=80),
                "Change": st.column_config.NumberColumn(format="%+.1f", width=70),
                "Last / 100k": st.column_config.NumberColumn(format="%.1f", width=80),
            },
        )
    with right:
        section(
            "Laggards",
            f"Smallest changes; {declined} of {len(frame)} companies declined.",
        )
        st.dataframe(
            _mover_table(losers.nsmallest(8, "delta")),
            hide_index=True,
            width="stretch",
            height=345,
            column_config={
                "Ticker": st.column_config.TextColumn(width=55),
                "Company": st.column_config.TextColumn(width=175),
                "Years": st.column_config.TextColumn(width=80),
                "Change": st.column_config.NumberColumn(format="%+.1f", width=70),
                "Last / 100k": st.column_config.NumberColumn(format="%.1f", width=80),
            },
        )

    _download(
        frame.sort_values("delta", ascending=False),
        "Download momentum table",
        "nexus-momentum.csv",
    )


def page_capital(scores: pd.DataFrame) -> None:
    page_header(
        "Capital vs. rhetoric",
        "Does AI disclosure track what companies spend?",
        "Total R&D and capex from SEC XBRL, set against the filing-based AI "
        "score. These are capacity proxies, not disclosed AI budgets.",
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
        "a company says about AI and what it spends on R&amp;D or capex are "
        "different axes. R&amp;D and capex are total company figures, never "
        "AI-specific.</div>",
        unsafe_allow_html=True,
    )

    plotted = view[view["has_capital_data"]].copy()
    colors = {
        "Funded leaders": TEAL,
        "Disclosure-led": AMBER,
        "Capital-led, quiet": BLUE,
        "Lagging": SLATE,
    }

    with st.container(border=True):
        controls = st.columns([2, 2, 2, 1])
        quadrant = controls[0].selectbox("Quadrant", options=["All quadrants", *colors])
        sectors = controls[1].multiselect(
            "Sector",
            options=sorted(plotted["sector"].unique()),
            default=[],
            placeholder="All sectors",
        )
        search = controls[2].text_input("Ticker or company", placeholder="e.g. BABA")
        label_gaps = controls[3].toggle(
            "Label gaps",
            value=False,
            help="Annotate the largest positive and negative disclosure gaps.",
        )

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
    style_fig(fig, height=440, legend=True)
    fig.update_yaxes(range=[-0.02, 1.02], showgrid=True, gridcolor=GRID)
    fig.update_xaxes(showgrid=True, gridcolor=GRID)
    if label_gaps and not filtered.empty:
        extremes = pd.concat(
            [
                filtered.nlargest(3, "disclosure_gap"),
                filtered.nsmallest(3, "disclosure_gap"),
            ]
        ).drop_duplicates(subset=["ticker"])
        for _, point in extremes.iterrows():
            fig.add_annotation(
                x=point["ai_strategy_score"],
                y=point["capital_rank"],
                text=point["ticker"],
                showarrow=True,
                arrowhead=0,
                arrowwidth=1,
                arrowcolor=SLATE,
                ax=0,
                ay=-22,
                font={"size": 10, "color": SLATE},
            )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.caption(
        f"{len(filtered)} companies shown. The dashed lines mark the score median "
        "and the 0.5 capital-rank cut. Quadrants describe the sample, not a verdict."
    )

    section("Company detail", "Missing ratios are blank, not zero.")
    table = filtered.sort_values("ai_strategy_score", ascending=False).copy()
    table["R&D / revenue"] = table["fin_rnd_intensity"] * 100
    table["Capex / revenue"] = table["fin_capex_intensity"] * 100
    table["Capital rank"] = table["capital_rank"].round(2)
    display = table[
        [
            "ticker",
            "name",
            "ai_strategy_score",
            "Capital rank",
            "R&D / revenue",
            "Capex / revenue",
            "quadrant",
        ]
    ]
    display.columns = [
        "Ticker",
        "Company",
        "AI score",
        "Capital rank",
        "R&D %",
        "Capex %",
        "Quadrant",
    ]
    st.dataframe(
        display,
        hide_index=True,
        width="stretch",
        column_config={
            "Ticker": st.column_config.TextColumn(width=65),
            "Company": st.column_config.TextColumn(width=170),
            "AI score": st.column_config.NumberColumn(format="%.1f", width=75),
            "Capital rank": st.column_config.NumberColumn(format="%.2f", width=80),
            "R&D %": st.column_config.NumberColumn(format="%.1f", width=70),
            "Capex %": st.column_config.NumberColumn(format="%.1f", width=70),
            "Quadrant": st.column_config.TextColumn(width=160),
        },
    )
    st.caption(
        "R&D % and Capex % are ratios to revenue. `None` means the issuer did not "
        "tag that concept; it is not zero."
    )

    _download(
        table,
        "Download capital view",
        "nexus-capital-view.csv",
    )

    section("Two kinds of gap", "The extremes identify where a manual read adds value.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Most disclosure-heavy**")
        heavy = view.nlargest(5, "disclosure_gap")[
            ["ticker", "name", "ai_strategy_score", "capital_rank", "disclosure_gap"]
        ].copy()
        heavy.columns = ["Ticker", "Company", "Score", "Capital rank", "Gap"]
        st.dataframe(heavy.round(2), hide_index=True, width="stretch")
    with right:
        st.markdown("**Most capital-heavy**")
        quiet = view.nsmallest(5, "disclosure_gap")[
            ["ticker", "name", "ai_strategy_score", "capital_rank", "disclosure_gap"]
        ].copy()
        quiet.columns = ["Ticker", "Company", "Score", "Capital rank", "Gap"]
        st.dataframe(quiet.round(2), hide_index=True, width="stretch")
    st.caption(
        "A positive gap means more disclosed AI strategy than capital intensity "
        "would predict; a negative gap is the reverse. Neither proves "
        "underinvestment or overclaiming."
    )

    with st.expander("Quadrant summary and within-sector correlations"):
        quadrants = pd.DataFrame.from_dict(summary["quadrants"], orient="index")
        quadrants = quadrants.reset_index().rename(columns={"index": "Quadrant"})
        quadrants = quadrants[
            [
                "Quadrant",
                "count",
                "median_score",
                "median_rnd_intensity",
                "median_capex_intensity",
            ]
        ]
        quadrants.columns = [
            "Quadrant",
            "Companies",
            "Median score",
            "Median R&D",
            "Median capex",
        ]
        quadrants["Median R&D"] = quadrants["Median R&D"] * 100
        quadrants["Median capex"] = quadrants["Median capex"] * 100
        st.dataframe(
            quadrants,
            hide_index=True,
            width="stretch",
            column_config={
                "Median R&D": st.column_config.NumberColumn(format="%.1f%%"),
                "Median capex": st.column_config.NumberColumn(format="%.1f%%"),
                "Median score": st.column_config.NumberColumn(format="%.1f"),
            },
        )
        st.markdown("**Within-sector Spearman correlation**")
        correlations = pd.Series(
            summary["within_sector_spearman"], name="rho"
        ).sort_values()
        st.dataframe(
            correlations.to_frame().rename_axis("Sector").reset_index(),
            hide_index=True,
            width="stretch",
            column_config={"rho": st.column_config.NumberColumn(format="%.2f")},
        )
        st.caption(
            "Sectors with fewer than five peers fall back to global percentiles. "
            "Financials, utilities and insurers often lack R&D or capex tags."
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


def _reset_weights() -> None:
    st.session_state["w_disclosure"] = 40
    st.session_state["w_investment"] = 25
    st.session_state["w_mdna"] = 15
    st.session_state["w_governance"] = 10


def page_scenario(scores: pd.DataFrame) -> None:
    page_header(
        "Scenario lab",
        "What if the score weighted signals differently?",
        "Change the four active weights and watch the ranking move. This is an "
        "analytical scenario, not a replacement for the published scorecard.",
    )
    if scores.empty:
        st.warning("No scorecard found.")
        return

    st.markdown(
        '<div class="nx-note">The default weights reproduce the published score '
        "(44.4 / 27.8 / 16.7 / 11.1 after patents are excluded). Moving them "
        "shows how much of a rank depends on the weighting choice.</div>",
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        col1, col2, col3, col4 = st.columns(4)
        col1.slider("Disclosure depth", 0, 100, 40, key="w_disclosure")
        col2.slider("Investment intensity", 0, 100, 25, key="w_investment")
        col3.slider("MD&A emphasis", 0, 100, 15, key="w_mdna")
        col4.slider("Governance mention", 0, 100, 10, key="w_governance")
        reset, note = st.columns([1, 4])
        reset.button("Reset to baseline", on_click=_reset_weights)
        note.caption(
            "Sliders are relative; Nexus normalizes them to 100%. Zero values "
            "remove a signal."
        )

    weights = {
        "disclosure": st.session_state["w_disclosure"],
        "investment": st.session_state["w_investment"],
        "mdna": st.session_state["w_mdna"],
        "governance": st.session_state["w_governance"],
    }
    try:
        active = weight_frame(weights)
        scenario = scenario_scores(scores, weights)
    except ValueError as error:
        st.error(str(error))
        return

    chips = "".join(
        f'<span class="nx-pill nx-pill-teal">{esc(row["signal"])} '
        f"{row['weight'] * 100:.1f}%</span>"
        for _, row in active.iterrows()
    )
    st.markdown(chips, unsafe_allow_html=True)

    eligible_only = st.toggle(
        "Eligible companies only",
        value=True,
        help="Ranks are always computed across all companies; this only filters the table.",
    )
    shown = (
        scenario[scenario["eligible"].fillna(False).astype(bool)]
        if eligible_only
        else scenario
    )
    if shown.empty:
        st.info("No companies remain after the filter.")
        return

    rho = scenario["scenario_score"].corr(
        scenario["ai_strategy_score"], method="spearman"
    )
    changed = int((scenario["rank_change"].abs() >= 10).sum())
    riser = scenario.loc[scenario["rank_change"].idxmax()]
    faller = scenario.loc[scenario["rank_change"].idxmin()]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Rank correlation",
        f"{rho:.3f}",
        help="Spearman correlation with the published score across all companies.",
    )
    col2.metric(
        "Biggest riser",
        f"{riser['ticker']} {riser['rank_change']:+d}",
        help="Places gained versus the published ranking.",
    )
    col3.metric(
        "Biggest faller",
        f"{faller['ticker']} {faller['rank_change']:+d}",
        help="Places lost versus the published ranking.",
    )
    col4.metric(
        "Moved 10+ places",
        changed,
        help="Companies whose rank changes by at least ten places.",
    )

    section(
        "Rank change",
        "Points below the diagonal moved up under this weighting.",
    )
    rank_max = int(max(scenario["base_rank"].max(), scenario["scenario_rank"].max()))
    fig = px.scatter(
        shown,
        x="base_rank",
        y="scenario_rank",
        color="sector",
        color_discrete_map=SECTOR_COLORS,
        hover_name="name",
        hover_data={
            "ticker": True,
            "ai_strategy_score": ":.1f",
            "scenario_score": ":.1f",
            "rank_change": "+d",
        },
        labels={
            "base_rank": "Published rank",
            "scenario_rank": "Scenario rank",
            "sector": "",
        },
    )
    fig.add_shape(
        type="line",
        x0=1,
        y0=1,
        x1=rank_max,
        y1=rank_max,
        line={"color": GRID, "dash": "dash", "width": 1},
    )
    fig.update_traces(marker={"size": 9, "opacity": 0.75, "line_width": 0})
    style_fig(fig, height=470, legend=True)
    fig.update_xaxes(autorange="reversed", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(autorange="reversed", showgrid=True, gridcolor=GRID)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.caption(
        "Ranks use all 170 companies even when the table filters to eligible "
        "companies. A high correlation means the published ordering is robust to "
        "this weighting change."
    )

    section("Largest rank changes", "Published versus scenario, all companies.")
    movers = scenario.reindex(
        scenario["rank_change"].abs().sort_values(ascending=False).index
    ).head(15)
    table = movers[
        [
            "ticker",
            "name",
            "sector",
            "ai_strategy_score",
            "scenario_score",
            "base_rank",
            "scenario_rank",
            "rank_change",
        ]
    ].copy()
    table.columns = [
        "Ticker",
        "Company",
        "Sector",
        "Published score",
        "Scenario score",
        "Published rank",
        "Scenario rank",
        "Change",
    ]
    st.dataframe(
        table.round(1),
        hide_index=True,
        width="stretch",
        column_config={
            "Change": st.column_config.NumberColumn(format="%+d"),
            "Published score": st.column_config.NumberColumn(format="%.1f"),
            "Scenario score": st.column_config.NumberColumn(format="%.1f"),
        },
    )
    _download(
        scenario.sort_values("scenario_rank"),
        "Download scenario scores",
        "nexus-scenario.csv",
    )
    st.caption(
        "Scenario scores use the same normalized signals as the published score; "
        "only the weights change. They are not a new ground truth."
    )


def page_methodology(scores: pd.DataFrame, summary: dict[str, Any]) -> None:
    page_header(
        "Methodology",
        "How the score is built.",
        "A transparent, reproducible composite from public filings. The goal is "
        "traceability, not a proprietary black box.",
    )

    st.markdown(
        """
<div class="nx-note">
<b>Composite AI Strategy Score</b> = weighted sum of four active normalized
signals: disclosure depth (44.4%), investment intensity (27.8%), MD&amp;A
emphasis (16.7%), and governance mention (11.1%). These are the configured
weights (40/25/15/10) renormalized after the patent signal is excluded. Each
signal is min-max normalized across the sample and multiplied by 100.
</div>
""",
        unsafe_allow_html=True,
    )

    tabs = st.tabs(["Score", "Data", "Validation", "Limits"])
    with tabs[0]:
        section("Active weights")
        weights = weight_frame()
        weights_display = weights[["signal", "weight"]].copy()
        weights_display["weight"] = weights_display["weight"] * 100
        weights_display.columns = ["Signal", "Active weight"]
        st.dataframe(
            weights_display,
            hide_index=True,
            width="stretch",
            column_config={
                "Active weight": st.column_config.ProgressColumn(
                    "Active weight", min_value=0, max_value=50, format="%.1f%%"
                )
            },
        )
        st.markdown(
            """
The score is **sample-relative**: min-max normalization and percentiles are
computed inside each run. Adding or removing companies changes the scale. A
score of 50 does not mean "half of an absolute AI capability"; it means
half-way between the least and most disclosure-heavy company in this sample.

The published scorecard uses each company's latest available annual report.
The trend views use every available annual filing, normalized by document
length so that a 400-page 10-K does not automatically outrank a shorter 20-F.
"""
        )

    with tabs[1]:
        section("Sources")
        st.markdown(
            """
- **SEC EDGAR** 10-K, 20-F and 40-F annual filings filed 2022–2026.
- **AI keyword dictionary** covering artificial intelligence, machine learning,
  deep learning, large language models, generative AI, computer vision, NLP,
  reinforcement learning, AI ethics and AI governance.
- **Section-level parsing** of Item 1 (Business), Item 1A (Risk Factors) and
  Item 7 (MD&A) to separate strategic disclosure from generic mentions.
- **SEC XBRL `companyfacts`** for revenue, R&D, capex and other annual facts.
"""
        )
        section("Coverage")
        coverage = pd.DataFrame(
            [
                ("Companies configured", summary.get("companies_configured", "—")),
                ("Companies with filings", summary.get("companies_with_filings", "—")),
                ("Companies scored", summary.get("companies_scored", "—")),
                ("Annual filings", summary.get("filings", "—")),
                (
                    "Characters after HTML stripping",
                    f"{summary.get('characters', 0):,}",
                ),
                ("Countries", summary.get("countries", "—")),
                ("Sectors", summary.get("sectors", "—")),
            ],
            columns=["Measure", "Value"],
        )
        coverage["Value"] = coverage["Value"].astype(str)
        st.dataframe(coverage, hide_index=True, width="stretch")
        st.caption(
            "Vylor has no 10-K, 20-F or 40-F in its SEC index and is reported as "
            "unscored. Missing data is never replaced with a placeholder."
        )

    with tabs[2]:
        section("What was tested")
        validation = pd.DataFrame(
            [
                (
                    "Weight sensitivity",
                    summary.get("min_weight_sensitivity", "—"),
                    "Minimum Spearman ρ across five alternative weightings.",
                ),
                (
                    "Score vs total AI mentions",
                    summary.get("construct_checks", {}).get(
                        "spearman_score_vs_total_mentions", "—"
                    ),
                    "Construct alignment with raw mention count.",
                ),
                (
                    "Score vs investment mentions",
                    summary.get("construct_checks", {}).get(
                        "spearman_score_vs_investment_mentions", "—"
                    ),
                    "Construct alignment with investment language.",
                ),
                (
                    "Capital coverage",
                    summary.get("capital", {}).get("coverage", "—"),
                    "Eligible companies with usable XBRL facts.",
                ),
                (
                    "Score vs capital rank",
                    summary.get("capital", {}).get("spearman_score_vs_capital", "—"),
                    "Descriptive, not a pass/fail test.",
                ),
            ],
            columns=["Check", "Result", "Interpretation"],
        )
        st.dataframe(validation, hide_index=True, width="stretch")
        st.caption(
            "The score has no external ground truth. Validation tests robustness, "
            "construct alignment and traceability rather than predictive accuracy."
        )

    with tabs[3]:
        section("What this does not measure")
        st.markdown(
            """
- It measures **what companies tell regulators**, not what they deploy.
- It is **not** a stock recommendation or a measure of AI profitability.
- Patent output is **excluded** until a public dataset is integrated; it is not
  scored as a neutral 0.5 placeholder.
- Hiring intensity is not claimed: there is no live job-postings feed.
- R&D and capex are **total-company capacity proxies**, never AI-specific spend.
- The sample is large but not random: it starts from the S&P 500 plus a curated
  set of Chinese ADRs and global comparators.
"""
        )
        st.markdown(
            '<div class="nx-warn">This is a feasibility study and a portfolio '
            "project. It is not investment advice, a regulatory score, or a "
            "production diligence tool.</div>",
            unsafe_allow_html=True,
        )

    section("Read the full documentation")
    col1, col2, col3 = st.columns(3)
    col1.link_button("Model card", f"{DOCS}/docs/MODEL_CARD.md")
    col2.link_button("Validation protocol", f"{DOCS}/docs/VALIDATION_PROTOCOL.md")
    col3.link_button("Data card", f"{DOCS}/docs/DATA_CARD.md")


def main() -> None:
    config = load_config()
    scores = load_scores()
    trajectories = load_trajectories()
    signals = load_signals()
    capital_view = load_capital()
    summary = load_summary()
    bundle = load_bundle()

    latest = _latest_filing(scores)
    pages = {
        "Decide": [
            st.Page(
                partial(page_overview, scores, summary, trajectories),
                title="Overview",
                icon=":material/space_dashboard:",
                url_path="overview",
                default=True,
            ),
            st.Page(
                partial(page_leaderboard, scores, capital_view),
                title="Leaderboard",
                icon=":material/leaderboard:",
                url_path="leaderboard",
            ),
            st.Page(
                partial(
                    page_company,
                    scores,
                    trajectories,
                    signals,
                    capital_view,
                    bundle,
                ),
                title="Company 360",
                icon=":material/domain:",
                url_path="company",
            ),
        ],
        "Analyze": [
            st.Page(
                partial(page_landscape, scores),
                title="Landscape",
                icon=":material/map:",
                url_path="landscape",
            ),
            st.Page(
                partial(page_momentum, scores, trajectories),
                title="Momentum",
                icon=":material/trending_up:",
                url_path="momentum",
            ),
            st.Page(
                partial(page_capital, scores),
                title="Capital vs. rhetoric",
                icon=":material/account_balance:",
                url_path="capital",
            ),
        ],
        "Evidence & method": [
            st.Page(
                partial(page_research, scores, ROOT),
                title="Peer research",
                icon=":material/library_books:",
                url_path="research",
            ),
            st.Page(
                partial(page_scenario, scores),
                title="Scenario lab",
                icon=":material/tune:",
                url_path="scenario",
            ),
            st.Page(
                partial(page_methodology, scores, summary),
                title="Methodology",
                icon=":material/science:",
                url_path="methodology",
            ),
        ],
    }
    page = st.navigation(pages)
    with st.sidebar:
        st.divider()
        st.caption(
            f"{summary.get('companies_scored', len(scores))} companies · "
            f"{summary.get('filings', '—')} filings"
        )
        st.caption(f"Latest filing: {latest}")
        st.caption(
            f"Forms: {', '.join(config['sec']['forms'])} · "
            f"{min(config['sec']['years'])}–{max(config['sec']['years'])}"
        )
        st.markdown(f"[Repository]({GITHUB}) · [Case study]({DOCS}/docs/CASE_STUDY.md)")
        st.caption("Source: SEC EDGAR. Scores are relative, not absolute.")
    page.run()

    st.markdown('<div class="nx-divider"></div>', unsafe_allow_html=True)
    st.caption(
        f"Nexus v{__version__} · Built from committed pipeline artifacts · "
        "Not investment advice"
    )


if __name__ == "__main__":
    main()
