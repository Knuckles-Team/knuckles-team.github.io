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
- A-3: A draft file is written by the connector builder and is not trusted. Status: decided D-3. Decision: each draft passes the full verifier.
- A-4: The owners of the links L-1 to L-8 in [data-model.md](data-model.md#links-that-a-case-waits-for) serve the named capabilities. Status: decided D-4. Decision: no case is written as data before its links name rows on main.
- A-5: The strategist of the ledger has no write tool. Status: decided D-5. Decision: the bookkeeper books in each case that writes to the ledger.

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
- same-repo: C-1: the register names a case for release readiness, and `release-readiness` exists for one project in a forge. Resolution: decided D-6, both stay with their own subject.

## Alternatives

- A hand-written catalogue. Rejected: 28 of 30 sampled questions held a false claim.
- Scanning arbora's source for operations. Rejected: scopes bound at start-up are missed, so the registry is dumped.
- Copying the drafts into `use-cases/data/`. Rejected: a copy would drift from the connector's tools, and a person's text could be overwritten.
- One connector agent that acts in several connectors. Rejected: each approval rule belongs to one connector's agent. A built-in agent of arbora plans the whole and calls each connector through the door.
- One approval for several writes. Rejected: a person may accept the stock change and refuse the diary entry. One screen may show them together.
- A build that stops on every uncovered connector agent. Rejected: one new connector would block the page for all others; the connector's own gate proves its tools.

## Decisions

- D-1: The build reads a dump of arbora's registry.
- D-3: Drafts are verified and never merged with written cases.
- D-4: A missing capability is a named link, and the row of the case is complete without it.
- D-5: Only the bookkeeper writes to the ledger.
- D-6: `release-readiness` reads a forge project, and `is-this-release-ready` reads the release record.
- D-7 (2026-12-21): Every write to the training system needs one confirmation from the person or an approved plan that names it. One confirmation covers one whole meal, or all goals of one target. The connector's own row on writes sets this rule, and the cases R032.1, R032.2, R032.4 and R033.5 state it.
- D-8 (2026-12-21): The drafts, the coverage table and the derived prompts are read from the newest released wheel, because no repository commits them. A read of the Git tree was rejected: it would find nothing.
- D-9 (2026-12-21): Confirmed: the bookkeeper books, and the strategist holds no write tool. One screen may show several writes, and the person can refuse each alone. The platform never places an order. Both release cases stay.

## Review

- Author: the authoring agent
- Reviewer: the independent auditor, a different agent
- R-1: the first audit found false and misleading rows. Closed by: ORG-CATALOGUE-R001
