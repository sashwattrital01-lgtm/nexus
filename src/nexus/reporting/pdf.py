"""Build a six-page executive PDF brief from the Nexus scorecard."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle

from nexus.scoring.capital import (
    QUADRANT_ORDER,
    build_capital_view,
    capital_summary,
)

TEAL = "#0F766E"
INK = "#0F172A"
SLATE = "#64748B"
AMBER = "#D97706"
GRID = "#E2E8F0"
LIGHT = "#F0FDFA"

SIGNALS = [
    ("disclosure_score", "Disclosure depth"),
    ("investment_score", "Investment intensity"),
    ("mdna_score", "MD&A emphasis"),
    ("governance_score", "Governance mention"),
]


def _style(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=SLATE, labelsize=8)
    ax.grid(axis="x", color=GRID, linewidth=0.6, alpha=0.7)
    ax.set_axisbelow(True)


def _title(fig: plt.Figure, kicker: str, title: str) -> None:
    fig.text(0.06, 0.93, kicker.upper(), color=TEAL, fontsize=8, weight="bold")
    fig.text(0.06, 0.885, title, color=INK, fontsize=18, weight="bold")


def _footer(fig: plt.Figure, page: int, note: str = "") -> None:
    fig.text(0.06, 0.035, note, color=SLATE, fontsize=7)
    fig.text(0.94, 0.035, f"{page} / 6", color=SLATE, fontsize=7, ha="right")


def _page_cover(
    pdf: PdfPages,
    scores: pd.DataFrame,
    filings: pd.DataFrame,
    config: dict[str, Any],
) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.patch.set_facecolor("white")

    fig.add_artist(
        Rectangle((0, 0.80), 1, 0.20, transform=fig.transFigure, color=INK, zorder=0)
    )
    fig.text(0.06, 0.925, "NEXUS", color="white", fontsize=30, weight="bold")
    fig.text(
        0.06,
        0.887,
        "Global AI Strategy & Competitive Intelligence",
        color="#99F6E4",
        fontsize=12,
    )
    fig.text(
        0.06,
        0.858,
        "What companies tell regulators about AI — scored, ranked, and traced.",
        color="#CBD5E1",
        fontsize=9,
    )

    stats = [
        (f"{len(scores)}", "companies scored"),
        (f"{len(filings)}", "annual filings"),
        (f"{scores['country'].nunique()}", "countries"),
        (f"{scores['sector'].nunique()}", "GICS sectors"),
    ]
    for i, (value, label) in enumerate(stats):
        x = 0.06 + i * 0.23
        fig.text(x, 0.70, value, color=TEAL, fontsize=26, weight="bold")
        fig.text(x, 0.678, label, color=SLATE, fontsize=8)

    top = scores.head(8)
    fig.text(
        0.06, 0.60, "Top disclosed AI strategies", color=INK, fontsize=12, weight="bold"
    )
    y = 0.555
    for _, row in top.iterrows():
        fig.text(0.06, y, row["ticker"], color=INK, fontsize=10, weight="bold")
        fig.text(0.16, y, str(row["name"])[:34], color=SLATE, fontsize=9)
        fig.text(
            0.77,
            y,
            f"{row['ai_strategy_score']:.1f}",
            color=TEAL,
            fontsize=10,
            ha="right",
        )
        y -= 0.028

    fig.text(0.06, 0.30, "What this is", color=INK, fontsize=11, weight="bold")
    fig.text(
        0.06,
        0.275,
        "A reproducible disclosure index built from SEC 10-K, 20-F, and 40-F\n"
        "annual filings (filed 2022–2026). It measures how deeply a company\n"
        "describes AI strategy, investment, management emphasis, and governance\n"
        "— not AI capability, profitability, or intent.",
        color=SLATE,
        fontsize=9,
        linespacing=1.6,
        va="top",
    )
    fig.text(0.06, 0.17, "Universe", color=INK, fontsize=11, weight="bold")
    fig.text(
        0.06,
        0.145,
        f"{len(scores)} large listed companies across the US, China, Europe, and\n"
        "Asia, stratified across 11 sectors, including Chinese ADRs, global\n"
        "comparators such as SAP, ASML, and TSMC, and the largest AI spenders.",
        color=SLATE,
        fontsize=9,
        linespacing=1.6,
        va="top",
    )

    fig.text(
        0.06,
        0.06,
        f"Generated {date.today().isoformat()} · Data: SEC EDGAR · Code: MIT · "
        "Not investment advice.",
        color=SLATE,
        fontsize=7.5,
    )
    _footer(fig, 1, "Nexus v0.4.0")
    pdf.savefig(fig)
    plt.close(fig)


def _page_leaderboard(pdf: PdfPages, scores: pd.DataFrame) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    _title(fig, "Leaderboard", "The top 25 by AI Strategy Score")

    top = scores.head(25).sort_values("ai_strategy_score")
    ax = fig.add_axes((0.25, 0.19, 0.68, 0.65))
    colors = [
        TEAL if v >= top["ai_strategy_score"].median() else "#5EEAD4"
        for v in top["ai_strategy_score"]
    ]
    ax.barh(top["ticker"], top["ai_strategy_score"], color=colors, height=0.7)
    for y, (_, row) in enumerate(top.iterrows()):
        ax.text(
            row["ai_strategy_score"] + 0.8,
            y,
            f"{row['ai_strategy_score']:.1f}",
            va="center",
            fontsize=7.5,
            color=INK,
        )
    ax.set_xlim(0, max(100, top["ai_strategy_score"].max() * 1.08))
    ax.set_xlabel("AI Strategy Score (0–100)", color=SLATE, fontsize=8)
    _style(ax)

    fig.text(
        0.06,
        0.10,
        "Score = 44% disclosure + 28% investment + 17% MD&A + 11% governance.\n"
        "Configured 40/25/15/10, renormalized after patent output is excluded.",
        color=SLATE,
        fontsize=7.5,
        linespacing=1.5,
        va="top",
    )
    _footer(fig, 2, f"Scores are relative to the {len(scores)}-company sample.")
    pdf.savefig(fig)
    plt.close(fig)


def _page_signals(pdf: PdfPages, scores: pd.DataFrame) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    _title(fig, "Signal anatomy", "Where the score comes from")

    top = scores.head(20).set_index("ticker")
    matrix = top[[key for key, _ in SIGNALS]].astype(float)

    ax = fig.add_axes((0.18, 0.33, 0.76, 0.52))
    image = ax.imshow(matrix.values, aspect="auto", cmap="BuGn", vmin=0, vmax=1)
    ax.set_xticks(range(len(SIGNALS)))
    ax.set_xticklabels(
        [label for _, label in SIGNALS], rotation=20, ha="right", fontsize=8
    )
    ax.set_yticks(range(len(matrix)))
    ax.set_yticklabels(matrix.index, fontsize=8)
    ax.tick_params(colors=SLATE)
    for spine in ax.spines.values():
        spine.set_visible(False)

    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = matrix.values[i, j]
            color = "white" if value > 0.55 else INK
            ax.text(
                j,
                i,
                f"{value:.2f}",
                ha="center",
                va="center",
                fontsize=6.5,
                color=color,
            )

    cbar = fig.colorbar(image, ax=ax, fraction=0.025, pad=0.02)
    cbar.ax.tick_params(labelsize=7, colors=SLATE)
    cbar.outline.set_visible(False)

    fig.text(
        0.06,
        0.24,
        "Reading the heatmap",
        color=INK,
        fontsize=11,
        weight="bold",
    )
    fig.text(
        0.06,
        0.215,
        "Each column is min-max normalized across the sample, so 1.0 is the\n"
        "strongest disclosure in the group and 0.0 the weakest. A high total\n"
        "score can come from different profiles: some companies lead on volume,\n"
        "others on investment language or governance detail.",
        color=SLATE,
        fontsize=8.5,
        linespacing=1.6,
        va="top",
    )
    _footer(fig, 3, "Patent output is not shown: no patent feed is integrated.")
    pdf.savefig(fig)
    plt.close(fig)


def _page_landscape(
    pdf: PdfPages, scores: pd.DataFrame, trajectories: pd.DataFrame
) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    _title(fig, "Landscape", "Sector averages and disclosure momentum")

    ax1 = fig.add_axes((0.22, 0.56, 0.27, 0.28))
    sector = (
        scores.groupby("sector", as_index=False)["ai_strategy_score"]
        .mean()
        .sort_values("ai_strategy_score")
    )
    ax1.barh(sector["sector"], sector["ai_strategy_score"], color=TEAL, height=0.65)
    ax1.set_xlabel("Mean score", color=SLATE, fontsize=7)
    ax1.set_title("By sector", color=INK, fontsize=10, weight="bold", loc="left")
    _style(ax1)
    ax1.tick_params(labelsize=7)

    ax2 = fig.add_axes((0.60, 0.56, 0.34, 0.28))
    country = (
        scores.groupby("country", as_index=False)["ai_strategy_score"]
        .mean()
        .sort_values("ai_strategy_score")
    )
    ax2.barh(
        country["country"], country["ai_strategy_score"], color="#0D9488", height=0.6
    )
    ax2.set_xlabel("Mean score", color=SLATE, fontsize=7)
    ax2.set_title("By country", color=INK, fontsize=10, weight="bold", loc="left")
    _style(ax2)
    ax2.tick_params(labelsize=7)

    ax3 = fig.add_axes((0.06, 0.13, 0.88, 0.31))
    if not trajectories.empty:
        movers = (
            pd.concat(
                [
                    trajectories.nlargest(10, "delta"),
                    trajectories[trajectories["delta"] < 0].nsmallest(5, "delta"),
                ]
            )
            .drop_duplicates("ticker")
            .sort_values("delta")
        )
        colors = [AMBER if v >= 0 else "#BE123C" for v in movers["delta"]]
        ax3.barh(movers["ticker"], movers["delta"], color=colors, height=0.6)
        ax3.axvline(0, color=SLATE, linewidth=0.8)
        ax3.set_xlabel(
            "Change in AI mentions per 100k characters, first vs last year",
            color=SLATE,
            fontsize=7,
        )
        ax3.set_title(
            "Largest disclosure gains (and actual declines)",
            color=INK,
            fontsize=10,
            weight="bold",
            loc="left",
        )
        _style(ax3)
        ax3.tick_params(labelsize=7)
    else:
        ax3.text(0.5, 0.5, "No trajectory data", ha="center", color=SLATE)

    _footer(fig, 4, "Momentum measures disclosure change, not AI performance.")
    pdf.savefig(fig)
    plt.close(fig)


QUADRANT_COLORS = {
    "Funded leaders": TEAL,
    "Disclosure-led": AMBER,
    "Capital-led, quiet": "#0284C7",
    "Lagging": SLATE,
}


def _page_capital(
    pdf: PdfPages, scores: pd.DataFrame, financials: pd.DataFrame
) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    _title(
        fig, "Capital vs. rhetoric", "Does AI disclosure track what companies spend?"
    )

    view = build_capital_view(scores, financials)
    summary = capital_summary(view)
    plotted = view[view["has_capital_data"]]

    ax = fig.add_axes((0.10, 0.49, 0.50, 0.31))
    for label in QUADRANT_ORDER:
        group = plotted[plotted["quadrant"] == label]
        ax.scatter(
            group["ai_strategy_score"],
            group["capital_rank"],
            s=16,
            alpha=0.8,
            color=QUADRANT_COLORS[label],
            label=f"{label} ({len(group)})",
            edgecolors="none",
        )

    ax.axvline(summary["score_cut"], color=GRID, linewidth=1.0, linestyle="--")
    ax.axhline(0.5, color=GRID, linewidth=1.0, linestyle="--")
    ax.set_xlabel(
        "AI Strategy Score (dots colored by quadrant)", color=SLATE, fontsize=7.5
    )
    ax.set_ylabel("Capital rank (sector-relative)", color=SLATE, fontsize=7.5)
    ax.set_ylim(-0.02, 1.02)
    ax.tick_params(labelsize=7)
    _style(ax)

    label_offsets = {
        "META": (4, 4),
        "GDDY": (4, -8),
        "SRE": (4, 4),
        "AMZN": (4, -9),
        "BABA": (-28, 8),
    }
    for ticker, offset in label_offsets.items():
        match = plotted[plotted["ticker"] == ticker]
        if match.empty:
            continue
        row = match.iloc[0]
        ax.annotate(
            ticker,
            (row["ai_strategy_score"], row["capital_rank"]),
            xytext=offset,
            textcoords="offset points",
            fontsize=6.5,
            color=INK,
        )

    ax2 = fig.add_axes((0.66, 0.49, 0.29, 0.31))
    labels = QUADRANT_ORDER
    positions = list(range(len(labels)))
    rnd = [
        (summary["quadrants"][label].get("median_rnd_intensity") or 0) * 100
        for label in labels
    ]
    capex = [
        (summary["quadrants"][label].get("median_capex_intensity") or 0) * 100
        for label in labels
    ]
    ax2.barh(
        [p + 0.18 for p in positions],
        rnd,
        height=0.36,
        color=TEAL,
        label="R&D / revenue",
    )
    ax2.barh(
        [p - 0.18 for p in positions],
        capex,
        height=0.36,
        color="#5EEAD4",
        label="Capex / revenue",
    )
    for position, value in zip(positions, rnd):
        ax2.text(
            value + 0.4, position + 0.18, f"{value:.0f}%", va="center", fontsize=5.5
        )
    for position, value in zip(positions, capex):
        ax2.text(
            value + 0.4, position - 0.18, f"{value:.0f}%", va="center", fontsize=5.5
        )
    ax2.set_yticks(positions)
    ax2.set_yticklabels(
        ["Funded leaders", "Disclosure-led", "Capital-led, quiet", "Lagging"],
        fontsize=5.6,
    )
    ax2.invert_yaxis()
    ax2.set_xlim(0, max(rnd + capex) * 1.25)
    ax2.set_xlabel("Median intensity (%)", color=SLATE, fontsize=6.5)
    ax2.set_title(
        "Median capital by quadrant", color=INK, fontsize=8.5, weight="bold", loc="left"
    )
    ax2.legend(fontsize=5.2, frameon=False, loc="lower right")
    ax2.tick_params(labelsize=6)
    _style(ax2)

    fig.text(
        0.06,
        0.40,
        "What the join shows",
        color=INK,
        fontsize=11,
        weight="bold",
    )
    fig.text(
        0.06,
        0.385,
        (
            f"{summary['companies_with_capital']} of {summary['companies_eligible']} "
            "eligible companies link cleanly to SEC XBRL facts. Across them, the\n"
            "AI score and capital rank are essentially uncorrelated "
            f"(Spearman rho = {summary['spearman_score_vs_capital']:.2f}, "
            f"p = {summary['spearman_p_value']:.2f}). Disclosure and\n"
            "spending are different axes. Within sectors the link is stronger in\n"
            "Communication Services (0.41) and Industrials (0.34), and slightly\n"
            "negative in Financials (-0.14)."
        ),
        color=SLATE,
        fontsize=8.5,
        linespacing=1.55,
        va="top",
    )

    y = 0.27
    for label in QUADRANT_ORDER:
        examples = ", ".join(summary["quadrants"][label].get("examples", [])[:5])
        fig.text(
            0.06, y, label, color=QUADRANT_COLORS[label], fontsize=8, weight="bold"
        )
        fig.text(0.24, y, examples, color=SLATE, fontsize=8)
        y -= 0.022

    fig.text(
        0.06,
        0.175,
        "Reading the outliers",
        color=INK,
        fontsize=9,
        weight="bold",
    )
    fig.text(
        0.06,
        0.150,
        "GoDaddy sits in the top decile on AI disclosure but the bottom decile on capital\n"
        "rank. Sempra is the mirror image: top percentile on capital, bottom fifth on\n"
        "disclosure. A high score is not a spend detector, and a low score is not proof\n"
        "of underinvestment. Capital rank averages sector percentiles on R&D and capex\n"
        "intensity; companies with no usable fact are excluded, not scored zero.",
        color=SLATE,
        fontsize=7.5,
        linespacing=1.5,
        va="top",
    )
    _footer(fig, 5, "R&D and capex are total company figures, not AI-specific spend.")
    pdf.savefig(fig)
    plt.close(fig)


def _page_method(pdf: PdfPages, scores: pd.DataFrame, filings: pd.DataFrame) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    _title(fig, "Method & limits", "How to read this responsibly")

    fig.text(0.06, 0.82, "Pipeline", color=INK, fontsize=11, weight="bold")
    fig.text(
        0.06,
        0.795,
        "1. Resolve ticker → CIK via SEC.\n"
        "2. Download up to five recent annual filings (filed 2022–2026).\n"
        "3. Strip HTML, remove tables, collapse whitespace.\n"
        "4. Count AI, investment, and governance patterns per section.\n"
        "5. Min-max normalize, weight, and rank within the sample.",
        color=SLATE,
        fontsize=9,
        linespacing=1.7,
        va="top",
    )

    fig.text(0.06, 0.64, "Coverage", color=INK, fontsize=11, weight="bold")
    fig.text(
        0.06,
        0.615,
        f"{len(scores)} companies · {len(filings)} filings · "
        f"{scores['country'].nunique()} countries · {scores['sector'].nunique()} sectors\n"
        f"{int(filings['text_length'].sum()):,} characters of regulatory text processed.",
        color=SLATE,
        fontsize=9,
        linespacing=1.7,
        va="top",
    )

    fig.text(0.06, 0.50, "What the score is not", color=INK, fontsize=11, weight="bold")
    fig.text(
        0.06,
        0.475,
        "• Not a measure of AI capability, revenue, or profitability.\n"
        "• Not a prediction of stock returns or a credit signal.\n"
        "• Not a judgment about whether a company is 'honest'.\n"
        "• Not comparable across different universe versions: percentiles move.",
        color=SLATE,
        fontsize=9,
        linespacing=1.7,
        va="top",
    )

    fig.text(0.06, 0.34, "Known limitations", color=INK, fontsize=11, weight="bold")
    fig.text(
        0.06,
        0.315,
        "• Keyword matching misses paraphrases and counts boilerplate.\n"
        "• 20-F / 40-F structure differs from 10-K, so section signals are sparse.\n"
        "• Current index membership creates survivorship bias.\n"
        "• Patent and hiring signals are excluded, not approximated.\n"
        "• English-language filings only.",
        color=SLATE,
        fontsize=9,
        linespacing=1.7,
        va="top",
    )

    fig.text(
        0.06,
        0.08,
        "Full method: docs/MODEL_CARD.md · Validation: docs/VALIDATION_PROTOCOL.md",
        color=TEAL,
        fontsize=8,
    )
    _footer(fig, 6, "Nexus is a research instrument, not investment advice.")
    pdf.savefig(fig)
    plt.close(fig)


def build_pdf(root: Path, config: dict[str, Any]) -> Path:
    reports = root / "reports"
    scores = pd.read_csv(reports / "company_scores.csv")
    filings = pd.read_csv(reports / "filings_manifest.csv")
    traj_path = reports / "company_trajectories.csv"
    trajectories = pd.read_csv(traj_path) if traj_path.exists() else pd.DataFrame()
    fin_path = reports / "company_financials.csv"
    financials = pd.read_csv(fin_path) if fin_path.exists() else pd.DataFrame()

    out_path = reports / "Nexus_Executive_Brief.pdf"
    with PdfPages(out_path) as pdf:
        _page_cover(pdf, scores, filings, config)
        _page_leaderboard(pdf, scores)
        _page_signals(pdf, scores)
        _page_landscape(pdf, scores, trajectories)
        _page_capital(pdf, scores, financials)
        _page_method(pdf, scores, filings)
    return out_path
