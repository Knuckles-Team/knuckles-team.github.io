# ORG-CATALOGUE — Use-case explorer

Owner: pipelines. The explorer is one directory, `use-cases/`, that moves with its rows to the organization's front-site repository without edits.

## Delivery mapping

Component: catalogue
Part: pipelines.catalogue — Use-case explorer

## User Scenarios & Testing

### User Story 1 - A stranger understands a use case in ten seconds and can trust it (Priority: P1)

A visitor with no context opens a use case and sees the question, an example answer marked as an example, the systems that answer it drawn as a true dependency graph (independent sources side by side, starting together), which agents take part and what they are told, what needs approval and from whom, and whether it works today. Everything named was checked against the real connectors, agents and released versions when the page was built.

**Acceptance Scenarios**:

1. **Given** a use case names a tool that its connector does not have, **When** the page is built, **Then** the build fails and nothing is published.
2. **Given** a use case whose parts are all in released versions, **When** the page renders, **Then** it reads "Works today"; if a part exists only on main it reads "Needs the next release"; it reads "Planned" only where a spec row for the missing part exists.
3. **Given** an old `#uc-q<N>` address, **When** it is opened, **Then** the matching use case opens, or the index opens with a short note that the use case was retired.

### Edge Cases

- Two steps that do not depend on each other are drawn side by side and start together, never as a chain.
- On a phone the graph becomes grouped stages; with reduced motion nothing moves.
- A topic that cannot be verified is not on the page.

## Requirements

- **FR-001**: Every claim on the page is verified at build time against the fetched repositories. Rows: `ORG-CATALOGUE-R001`, `ORG-CATALOGUE-R002`, `ORG-CATALOGUE-R003`, `ORG-CATALOGUE-R004`, `ORG-CATALOGUE-R005`.
- **FR-002**: The page is one self-contained file that explains itself and draws the true flow. Rows: `ORG-CATALOGUE-R006`, `ORG-CATALOGUE-R007`, `ORG-CATALOGUE-R008`, `ORG-CATALOGUE-R009`, `ORG-CATALOGUE-R010`, `ORG-CATALOGUE-R011`, `ORG-CATALOGUE-R012`, `ORG-CATALOGUE-R013`, `ORG-CATALOGUE-R014`, `ORG-CATALOGUE-R015`, `ORG-CATALOGUE-R016`, `ORG-CATALOGUE-R019`, `ORG-CATALOGUE-R020`.

## Success Criteria

- **SC-001**: The verifier reports zero violations for every published use case and the browser test passes at 360, 768, 1440 and 2560 pixels. Rows: `ORG-CATALOGUE-R001`, `ORG-CATALOGUE-R008`.

## Assumptions

- The public repositories at main and at their newest release tag are the source of truth for what exists and what is released.
- "Works today" means released, not that a given deployment has been set up.
