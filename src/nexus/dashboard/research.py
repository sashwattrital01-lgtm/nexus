"""Peer selection, evidence inspection and research exports."""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from nexus.dashboard.ui import page_header
from nexus.research import load_research, peer_table, quote_excerpt, research_brief


def evidence_panel(history: pd.DataFrame, ticker: str, citations: dict) -> None:
    company = history[history["ticker"] == ticker].sort_values(
        "filing_date", ascending=False
    )
    dates = company["accession_number"].tolist()
    labels = (
        company.set_index("accession_number")
        .apply(lambda row: f"{row['filing_date']} · {row['form']}", axis=1)
        .to_dict()
    )
    accession = st.selectbox(
        "Annual filing", dates, format_func=labels.get, key=f"filing-{ticker}"
    )
    row = company[company["accession_number"] == accession].iloc[0]
    st.link_button("Read the original SEC filing", row["source_url"])
    c1, c2, c3 = st.columns(3)
    c1.metric("AI mentions", int(row["total_ai_mentions"]))
    c2.metric("Mentions / 10k words", f"{row['mentions_per_10k_words']:.2f}")
    c3.metric("Extracted words", f"{row['word_count']:,}")
    if not row["has_mdna_section"]:
        st.warning(
            "MD&A boundaries were undetected. Its contribution to the score is zero."
        )
    st.caption(
        "Excerpts sample the first, middle and last matching locations in extracted text. "
        "They require interpretation in the original filing."
    )
    if not row["excerpts"]:
        st.info("The dictionary found no AI mentions in this extracted filing.")
    for excerpt in row["excerpts"]:
        with st.container(border=True):
            st.markdown(quote_excerpt(excerpt["text"]))
            st.caption(f"Extracted-text characters {excerpt['start']}–{excerpt['end']}")
            identifier = (accession, excerpt["start"])
            cited = identifier in citations
            if st.button(
                "Remove from brief" if cited else "Save to brief",
                key=f"cite-{accession}-{excerpt['start']}",
            ):
                if cited:
                    citations.pop(identifier)
                else:
                    citations[identifier] = {
                        column: row[column]
                        for column in [
                            "ticker",
                            "form",
                            "filing_date",
                            "accession_number",
                            "source_url",
                        ]
                    } | excerpt
                st.rerun()
    with st.expander("Source provenance"):
        st.text(f"Accession {accession}\nText SHA-256 {row['source_sha256']}")


def page_research(scores: pd.DataFrame, root: Path) -> None:
    page_header(
        "Evidence workspace",
        "Build a defensible peer comparison",
        "Compare disclosed AI strategy, inspect the underlying language and "
        "prepare questions for diligence.",
    )
    try:
        bundle = load_research(root)
    except (FileNotFoundError, ValueError) as error:
        st.warning(f"Research workspace unavailable. {error}")
        return
    peers = peer_table(scores, bundle)
    history = pd.DataFrame(bundle["filings"])
    left, right = st.columns(2)
    sector = left.selectbox(
        "Sector", ["All sectors", *sorted(peers["sector"].unique())]
    )
    country = right.selectbox(
        "Country", ["All countries", *sorted(peers["country"].unique())]
    )
    candidates = peers.copy()
    if sector != "All sectors":
        candidates = candidates[candidates["sector"] == sector]
    if country != "All countries":
        candidates = candidates[candidates["country"] == country]
    if candidates.empty:
        st.info("No companies match these filters. Try another sector or country.")
        return
    tickers = candidates["ticker"].tolist()
    preferred = [ticker for ticker in ["MSFT", "GOOGL", "BABA"] if ticker in tickers]
    chosen = st.multiselect(
        "Companies to compare",
        tickers,
        default=preferred or tickers[:3],
        max_selections=5,
        key=f"peers-{sector}-{country}",
    )
    if not chosen:
        st.info("Select at least one company to begin.")
        return
    selected = peers.set_index("ticker").loc[chosen].reset_index()
    below_threshold = selected.loc[~selected["eligible"], "ticker"].tolist()
    if below_threshold:
        st.warning(
            f"Below the minimum AI-mention threshold: {', '.join(below_threshold)}. "
            "Inspect their source language before interpreting low scores."
        )
    st.caption(
        f"{len(candidates)} companies match the filters. Global ranks use all {len(peers)} companies. "
        "Sector percentiles use each company's full sector."
    )
    table = selected[
        [
            "ticker",
            "filing_date",
            "ai_strategy_score",
            "mentions_per_10k_words",
            "density_percentile_sector",
            "sector_size",
            "has_mdna_section",
            "filing_years",
            "best_rank",
            "worst_rank",
        ]
    ].rename(
        columns={
            "ticker": "Company",
            "filing_date": "Filed",
            "ai_strategy_score": "Score",
            "mentions_per_10k_words": "Mentions / 10k words",
            "density_percentile_sector": "Sector density percentile",
            "sector_size": "Sector peers",
            "has_mdna_section": "MD&A detected",
            "filing_years": "Filing years",
            "best_rank": "Best rank",
            "worst_rank": "Worst rank",
        }
    )
    st.dataframe(table.round(2), hide_index=True, width="stretch")
    st.caption(
        "Rank bounds span the baseline and five weight scenarios. They have no statistical confidence level. "
        "Length adjustment addresses document size. Keyword ambiguity and section gaps remain."
    )

    st.subheader("How disclosure changed")
    metric = st.radio(
        "Measure", ["Mentions per 10,000 words", "Total AI mentions"], horizontal=True
    )
    value = (
        "mentions_per_10k_words"
        if metric == "Mentions per 10,000 words"
        else "total_ai_mentions"
    )
    timeline = history[history["ticker"].isin(chosen)].sort_values(
        ["ticker", "filing_date"]
    )
    fig = px.line(
        timeline,
        x="filing_date",
        y=value,
        color="ticker",
        markers=True,
        hover_data=["form", "word_count", "has_mdna_section"],
        labels={"filing_date": "Filing date", value: metric, "ticker": "Company"},
        color_discrete_sequence=["#0F766E", "#2563EB", "#D97706", "#9333EA", "#BE123C"],
    )
    fig.update_layout(
        height=350, margin={"t": 10, "b": 10}, legend={"orientation": "h"}
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Each point represents an available annual filing. Fiscal year-ends differ across companies."
    )

    with st.expander("Inspect every weighting scenario"):
        ranks = pd.DataFrame(bundle["rank_scenarios"])
        ranks = ranks[ranks["ticker"].isin(chosen)]
        st.dataframe(
            ranks.pivot(index="ticker", columns="scenario", values="rank"),
            width="stretch",
        )
        st.caption(
            "Active weights are disclosure/investment/MD&A/governance. Baseline is 44.4/27.8/16.7/11.1%. "
            "Equal weights are 25% each. Heavy scenarios assign 55%, 40%, 30% or 25% respectively "
            "to the named signal and distribute the remainder proportionally."
        )
    st.subheader("Read the evidence")
    ticker = st.selectbox("Company to inspect", chosen)
    saved = st.session_state.setdefault(
        f"nexus-citations-{bundle['input_fingerprint']}", {}
    )
    evidence_panel(history, ticker, saved)
    st.subheader("Take the comparison into a review")
    citations = tuple(item for item in saved.values() if item["ticker"] in chosen)
    if citations:
        with st.expander(f"Saved excerpts ({len(citations)})"):
            for citation in citations:
                st.markdown(f"**{citation['ticker']} · {citation['filing_date']}**")
                st.markdown(quote_excerpt(citation["text"]))
                identifier = (citation["accession_number"], citation["start"])
                if st.button(
                    "Remove saved excerpt",
                    key=f"remove-{identifier[0]}-{identifier[1]}",
                ):
                    saved.pop(identifier)
                    st.rerun()
    else:
        st.caption(
            "Save excerpts from the filings above to include them in your brief."
        )
    a, b = st.columns(2)
    a.download_button(
        "Download research brief",
        research_brief(selected, bundle, citations),
        file_name="nexus-peer-brief.md",
        mime="text/markdown",
    )
    b.download_button(
        "Download comparison CSV",
        selected.to_csv(index=False),
        file_name="nexus-peer-comparison.csv",
        mime="text/csv",
    )
