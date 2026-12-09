# Business case

## The problem

Every large company now claims to be an AI company. Strategy teams, investors,
and consultants need a defensible way to separate **disclosed strategic
commitment** from **marketing language** across hundreds of public companies —
without buying a data terminal or reading thousands of pages by hand.

Existing options are incomplete:

- **Analyst reports** are expensive, periodic, and opaque about method.
- **Patent analytics** measure invention, not strategy or governance.
- **Job-posting trackers** measure hiring, not executive commitment.
- **News sentiment** is noisy and rewards press releases.

Annual regulatory filings are the one place where a company must describe its
business, risks, and management priorities under legal accountability. They are
imperfect, but they are comparable, timestamped, and free.

## The product

Nexus converts annual filings into a **company-level AI strategy scorecard** and
a view of **disclosure change between the first and last observed filing years**.
It also joins SEC XBRL facts to show whether disclosure tracks **R&D and capex
capacity**, without pretending those figures are AI-specific budgets.

### Primary users

1. **Corporate strategy / competitive intelligence** — benchmark a company
   against sector peers before a board review or planning cycle.
2. **Consulting and advisory** — a fast, cited first pass before client
   interviews; every score traces to a public accession number.
3. **Investors and analysts** — screen for companies whose AI disclosure is
   accelerating, then investigate the winners manually.
4. **Academic and policy researchers** — a reproducible measure of corporate AI
   discourse across countries and sectors.

### Jobs to be done

- "Which competitors are actually building an AI narrative, and which are just
  mentioning it in risk factors?"
- "Is our AI disclosure ahead of or behind the sector median?"
- "Which companies increased AI disclosure the most since their first observed filing?"
- "How does a Chinese ADR's disclosure compare with a US peer?"

## Value proposition

| Alternative | Cost | Coverage | Method transparency | Traceable to source |
| --- | --- | --- | --- | --- |
| Analyst report | High | Narrow | Low | Partial |
| Patent analytics | Medium | Global | Medium | Yes |
| Job postings | Medium | Patchy | Medium | Yes |
| Manual reading | Analyst time | Very narrow | High | Yes |
| **Nexus** | **Compute only** | **170 companies scored** | **Fully documented** | **Yes (accession number)** |

Nexus is not a replacement for diligence. It is a **screening and triage layer**
that tells an analyst where to read first.

## How it would be used

1. Run the pipeline before an annual planning cycle.
2. Filter the scorecard to a sector or country.
3. Inspect the top movers on the momentum view.
4. Open the underlying filing at the cited accession number.
5. Compare disclosure with the capital view to see whether the company has the
   R&D and capex base to fund a program.
6. Combine with interviews, product research, and financial data.

A typical engagement would use Nexus for the first two hours of a two-week
project — not the final answer.

## Cost structure

- **Data:** $0. SEC EDGAR is public; no API key is required.
- **Compute:** one laptop; the full pipeline runs in minutes after download.
- **Maintenance:** annual keyword review and a re-run when new filings appear.
- **Marginal cost per company:** effectively zero.

This is why the project is reproducible by a reviewer: there is no vendor
contract behind the numbers.

## Pricing hypothesis (not validated)

If productized, three tiers are plausible:

- **Open / academic:** free, self-hosted, MIT license.
- **Team:** hosted dashboard, saved screens, export to CSV/PDF.
- **Enterprise:** private universe, custom keyword dictionaries, audit trail.

No willingness-to-pay research has been conducted. Treat these as hypotheses,
not forecasts.

## Risks

1. **Interpretation risk.** Users may read the score as a measure of AI
   capability. Mitigation: explicit disclosure-only framing in every view.
2. **Coverage risk.** The universe is large US listed companies plus selected
   ADRs; private firms and smaller innovators are absent.
3. **Commoditization.** Large data vendors can add similar filing analytics.
   Differentiation is transparency, not proprietary data.
4. **Language drift.** "AI" language changes yearly; a static dictionary decays.
5. **Liability.** A low score could be read as a negative judgment. The tool must
   remain a disclosure index, not a rating.

## What would make it commercially viable

- A validated link between disclosure momentum and subsequent product launches
  or revenue mix (requires external data).
- A workflow integration: alerts when a tracked company's disclosure changes.
- A private-company or non-English extension.
- A human-in-the-loop audit layer with analyst notes and corrections.

Until then, Nexus is best positioned as an **open research instrument** and a
demonstration of end-to-end data product thinking: ingestion, NLP, scoring,
validation, and a decision cockpit.
