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

### User Story 2 - Every tool has a use case (Priority: P1)

A person who installs a connector sees what to ask it on the first day. The cases come from the connector's own tools and are verified like the written ones.

**Acceptance Scenarios**:

1. **Given** a connector that ships drafts, **When** the page is built, **Then** each draft that verifies is on the page under that connector.
2. **Given** a written case that names a draft, **When** the page is built, **Then** only the written case is shown.
3. **Given** an agent that no case names, **When** the page is built, **Then** the coverage report names it.

### User Story 3 - The owner's required use cases are all there (Priority: P1)

The owner keeps a register of 52 use cases for money, food, training, the pantry, things, outreach, hosts, comparisons, releases and improvement. Each has its row here and its links to the rows it waits for.

**Acceptance Scenarios**:

1. **Given** a register entry with no written case, **When** the page is built, **Then** the coverage line counts it and names its row.
2. **Given** a case about money, health or contact with people, **When** its guard statement is missing, **Then** the build refuses the case.

### Edge Cases

- Two steps that do not depend on each other are drawn side by side and start together, never as a chain.
- On a phone the graph becomes grouped stages; with reduced motion nothing moves.
- A topic that cannot be verified is not on the page.

## Requirements

- **FR-001**: Every claim on the page is verified at build time against the fetched repositories. Rows: `ORG-CATALOGUE-R001`, `ORG-CATALOGUE-R002`, `ORG-CATALOGUE-R003`, `ORG-CATALOGUE-R004`, `ORG-CATALOGUE-R005`.
- **FR-002**: The page is one self-contained file that explains itself and draws the true flow. Rows: `ORG-CATALOGUE-R006`, `ORG-CATALOGUE-R007`, `ORG-CATALOGUE-R008`, `ORG-CATALOGUE-R009`, `ORG-CATALOGUE-R010`, `ORG-CATALOGUE-R011`, `ORG-CATALOGUE-R012`, `ORG-CATALOGUE-R013`, `ORG-CATALOGUE-R014`, `ORG-CATALOGUE-R015`, `ORG-CATALOGUE-R016`, `ORG-CATALOGUE-R019`, `ORG-CATALOGUE-R020`.
- **FR-003**: Mined use cases enter through one intake, and coverage of agents and tool groups is reported. Rows: `ORG-CATALOGUE-R021`, `ORG-CATALOGUE-R022`, `ORG-CATALOGUE-R023`, `ORG-CATALOGUE-R026`.
- **FR-004**: Cases about money, health and contact with people carry a proven guard. Rows: `ORG-CATALOGUE-R024`.
- **FR-005**: Each required use case has one row and one case, and none is dropped in silence. Rows: `ORG-CATALOGUE-R025`, `ORG-CATALOGUE-R030`, `ORG-CATALOGUE-R031`, `ORG-CATALOGUE-R032`, `ORG-CATALOGUE-R033`, `ORG-CATALOGUE-R034`, `ORG-CATALOGUE-R035`, `ORG-CATALOGUE-R036`, `ORG-CATALOGUE-R037`, `ORG-CATALOGUE-R038`, `ORG-CATALOGUE-R039`, `ORG-CATALOGUE-R040`, `ORG-CATALOGUE-R041`, `ORG-CATALOGUE-R042`, `ORG-CATALOGUE-R043`., `ORG-CATALOGUE-R046`, `ORG-CATALOGUE-R047`, `ORG-CATALOGUE-R048`, `ORG-CATALOGUE-R049`, `ORG-CATALOGUE-R050`, `ORG-CATALOGUE-R051`, `ORG-CATALOGUE-R052`
- **FR-006**: A missing ability is met by a connector that is installed, used and removed. Rows: `ORG-CATALOGUE-R037.7`.

## Success Criteria

- **SC-001**: The verifier reports zero violations for every published use case and the browser test passes at 360, 768, 1440 and 2560 pixels. Rows: `ORG-CATALOGUE-R001`, `ORG-CATALOGUE-R008`.
- **SC-002**: The coverage report holds 52 register entries, and each published one passes the verifier. Rows: `ORG-CATALOGUE-R025`.
- **SC-003**: The page, the catalogue document and the coverage report give the same counts in one build. Rows: `ORG-CATALOGUE-R026`.

## Assumptions

- The public repositories at main and at their newest release tag are the source of truth for what exists and what is released.
- "Works today" means released, not that a given deployment has been set up.
