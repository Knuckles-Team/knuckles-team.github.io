# ORG-CATALOGUE — Research: Use-case explorer

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Grounding

- An earlier hand-written catalogue was sampled against the repositories: 28 of 30 sampled questions contained a false claim (joins on non-endpoint hops, invented engine labels, planned prompts that do not exist). The data is therefore checked at build time (ORG-CATALOGUE-R001, R002).
- A join counts only when it is proven by a shared core class, a published link contract with emission and tests in both connectors, or a person-approved link (ORG-CATALOGUE-R003).
- Availability follows the spec standard: status is computed, never written (ORG-CATALOGUE-R004).
- Three detail layouts were drafted and judged by a first-time visitor; stage columns with wires won because only they draw which step waits for which, and they collapse to grouped stages on a phone (ORG-CATALOGUE-R008).

## Assumptions

- A-1: The public repositories at main and at their newest release tag are the truth. Status: resolved-by-fact `use-cases/tools/fetch_sources.py:1`. Decision: the verifier reads only those trees.
- A-2: Arbora's registry is the one authority for served operations. Status: decided D-1. Decision: the build reads a dump of it, never a source scan.

## Gap sweep

- crud: ORG-CATALOGUE-R001
- consumers: ORG-CATALOGUE-R015
- config: n/a: the build takes its sources and output directory as arguments and has no other setting
- docs: ORG-CATALOGUE-R007
- observability: ORG-CATALOGUE-R004
- security-privacy: ORG-CATALOGUE-R013
- performance: ORG-CATALOGUE-R012
- deploy: ORG-CATALOGUE-R009
- non-goals: n/a: the page serves no data of its own and holds no account

## Contradictions

- same-repo: none found against the rows of this repository
- cross-repo-index: none found with `pipelines-hook spec-id-index`
- constitution: none found
- ecosystem-boundaries: none found; the page shows data and reads it only through the published catalogue

## Alternatives

- A hand-written catalogue. Rejected: 28 of 30 sampled questions held a false claim.
- Scanning arbora's source for operations. Rejected: scopes bound at start-up are missed, so the registry is dumped.

## Review

- Author: the authoring agent
- Reviewer: the independent auditor, a different agent
- R-1: the first audit found false and misleading rows. Closed by: ORG-CATALOGUE-R001

