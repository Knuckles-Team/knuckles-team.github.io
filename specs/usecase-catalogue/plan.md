# ORG-CATALOGUE — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

The use cases are data (`use-cases/data/usecases.json`). `use-cases/tools/fetch_sources.py` fetches the public repositories the data names at main and at their newest release tag; `verify.py` checks every claim against them; `build.py` resolves the data (stages, agent prompt text, quoted rules, computed availability) and writes one `index.html` embedding the data, the pinned design tokens, the styles and the script. Nothing is published unless the verifier passes.

## Technical Context

- **Language/Version**: Python 3.12 for the tools (standard library only); plain JavaScript and CSS for the page.
- **Primary Dependencies**: the Python standard library for the tools; `jsonschema` in the development group only; headless Chrome for the browser test.
- **Storage**: none; the fetched repositories live in a scratch directory and the build writes one output directory.
- **Target Platform**: a static page served from the organization's front-site repository, read in current desktop and phone browsers.
- **Project Type**: a static site directory with its own build tools and tests.
- **Performance Goals**: the page opens and filters one hundred use cases without a visible wait, and draws wires on a detail page in one frame.
- **Scale/Scope**: about seventy written use cases today, 49 more from the register, and up to 64 drafts for each fetched connector.
- **Testing**: `python -m pytest -q use-cases/tests`; the browser test uses the installed headless Chrome and the verifier tests use a small fixture of fetched-repository trees.
- **Constraints**: public text carries no internal names; the directory has no dependency on other files of this repository (the tokens are copied in and a test keeps them equal to the verified block).

## Constitution Check

- Spec-driven: pass. Every file belongs to a row of this family.
- No hand-written status: pass. Availability is computed by the verifier.
- Public text hygiene: pass. The verifier refuses private hosts, paths and names.

## Project Structure

- `use-cases/data/usecases.json` — the checked use cases.
- `use-cases/data/register.json` (new) — the required use cases and the guard table.
- `use-cases/tools/` — `fetch_sources.py`, `sources.py`, `verify.py`, `build.py`, `drafts.py` (new), `coverage.py` (new).
- `use-cases/site/` — `template.html`, `app.js`, `app.css`, `tokens.css`.
- `use-cases/tests/` — verifier, build and browser tests.

## Phase 0: Research

The grounding, assumptions, gap sweep and review are in [research.md](research.md). The earlier catalogue was sampled against the repositories first, and the failures became rows R001 to R005.

## Phase 1: Design

The data is checked by one verifier (`use-cases/tools/verify.py`) and resolved by one build (`use-cases/tools/build.py`). Availability and whether a step asks are computed there, never stored (R017, R018). The page and the catalogue document are derived outputs.

### Design answers

- **Owner:** `use-cases/tools/verify.py` owns every check, `build.py` owns the resolved output and `catalogue.py` owns the published document.
- **Cohesion:** the verifier only decides true or false against the fetched trees; the build only shapes verified data into the page and the catalogue.
- **Dependency direction:** `build.py` depends on `verify.py`, `catalogue.py` and `sources.py`; `verify.py` depends on `sources.py`; nothing in the tools depends on the page.
- **Interface depth:** `verify.weakest` and `verify.asks_for` are the only places that combine an availability or decide whether a step asks.
- **Special cases:** a step with a door list, an input or a planned row is a kind of step with its own check, not an exception to the others.
- **State:** none stored. Availability, asks and the catalogue are recomputed from the trees on every build.
- **Environment:** the tools run with the standard library on a build host with no network beyond the fetch step; the browser test needs headless Chrome.

### The register, the drafts and the coverage (ORG-CATALOGUE-R021 to R040)

Three inputs meet in one verifier. The released connector wheels hold drafts that the builder mined from their tools. The owner's register holds 52 required cases. Persons write cases, and a written case replaces its draft. `drafts.py`, `coverage.py` and `check_guards` are the only new code. Each required case is one data record with no code of its own.

A case works across connectors through the engine. A step keeps the agent of its own connector, a rule or a stored query of the engine joins the systems, and the assistant shows the result. No connector agent acts in two connectors. A built-in agent of arbora plans across them, and each write still runs as a call of one connector with its own approval. An act step waits for its own approval, also when one screen shows several of them.

### Links that a case waits for

The links, their owners and the rule are in [data-model.md](data-model.md#links-that-a-case-waits-for). A row names its links by the numbers of that table (ORG-CATALOGUE-R025).

## Phase 2: Task approach

Each row is bound to a test in `use-cases/tests/`. The verifier tests use a small fixture of fetched trees, the build tests run the real build on it, and the browser tests open the built page in headless Chrome. Order of work follows the row dependencies in [tasks.md](tasks.md).

## Complexity Tracking

No constitution violation is carried. The only added moving part is the operations dump of arbora, which exists because arbora's registry is the one authority for served operations (R014).

## Build contract

The build runs `use-cases/tools/fetch_sources.py`, then `use-cases/tools/dump_operations.py` for the release and for main, then `use-cases/tools/build.py --out DIR`. A violation exits non-zero and writes nothing. The site's Pages workflow runs these steps before it publishes the directory (R009).

## Production caller chain

The Pages workflow calls the three tools above, then the site build copies the output directory under `/use-cases/`. A visitor's browser loads `index.html`, which embeds the data and the script. Arbora reads `catalogue/usecases.v2.json` by its pinned digest.

## Cross-repo seams

- `ORG-CATALOGUE-R014` reads the operations that arbora serves, through a dump of its registry. Contract: [contracts/operations-dump.md](contracts/operations-dump.md).
- `ORG-CATALOGUE-R051` and `ORG-CATALOGUE-R052` read the workflows that arbora registers for the use cases. Contract: [contracts/registered-workflows.md](contracts/registered-workflows.md).
- `ORG-CATALOGUE-R015` publishes the catalogue document that arbora pins by digest. Contract: [contracts/published-catalogue.md](contracts/published-catalogue.md).
- `CONN-FIREFLY-III-MCP-CONNECTOR-CONTENT-R006` and 4 more rows of `firefly-iii-mcp` serve the register cases. Contract: [contracts/register-firefly-iii-mcp.md](contracts/register-firefly-iii-mcp.md).
- `SCION-COMPUTER-USE-R001` and 10 more rows of `scion-sdk` serve the register cases. Contract: [contracts/register-scion-sdk.md](contracts/register-scion-sdk.md).
- `MEDULLA-BUSINESS-OPS-R007.1` and 61 more rows of `medulla` serve the register cases. Contract: [contracts/register-medulla.md](contracts/register-medulla.md).
- `CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.2` and 4 more rows of `mealie-mcp` serve the register cases. Contract: [contracts/register-mealie-mcp.md](contracts/register-mealie-mcp.md).
- `CONN-WEBARCHIVER-WEB-SOURCE-R020.1` and 2 more rows of `webarchiver` serve the register cases. Contract: [contracts/register-webarchiver.md](contracts/register-webarchiver.md).
- `ARBORA-BUILTIN-R090.2` and 56 more rows of `arbora` serve the register cases. Contract: [contracts/register-arbora.md](contracts/register-arbora.md).
- `CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.2` and 4 more rows of `wger-agent` serve the register cases. Contract: [contracts/register-wger-agent.md](contracts/register-wger-agent.md).
- `CONN-TWENTY-MCP-R004.1` and 5 more rows of `twenty-mcp` serve the register cases. Contract: [contracts/register-twenty-mcp.md](contracts/register-twenty-mcp.md).
- `CONN-LISTMONK-API-R010.1` and 3 more rows of `listmonk-api` serve the register cases. Contract: [contracts/register-listmonk-api.md](contracts/register-listmonk-api.md).
- `CONN-ERPNEXT-AGENT-R016.1` and 2 more rows of `erpnext-agent` serve the register cases. Contract: [contracts/register-erpnext-agent.md](contracts/register-erpnext-agent.md).
- `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R013` and 6 more rows of `systems-manager` serve the register cases. Contract: [contracts/register-systems-manager.md](contracts/register-systems-manager.md).
- `PIPE-GATES-R134` and 4 more rows of `pipelines` serve the register cases. Contract: [contracts/register-pipelines.md](contracts/register-pipelines.md).
- `CONN-CONTAINER-MANAGER-MCP-R038.1` and 2 more rows of `container-manager-mcp` serve the register cases. Contract: [contracts/register-container-manager-mcp.md](contracts/register-container-manager-mcp.md).
- `UNDERSTORY-SURFACES-R020.6` of `understory` serves the register cases. Contract: [contracts/register-understory.md](contracts/register-understory.md).
- `CITY-MAPPING-R003` and 2 more rows of `arbora-city` serve the register cases. Contract: [contracts/register-arbora-city.md](contracts/register-arbora-city.md).
- `US-SKILL-BUILDER-R004` of `universal-skills` serves the register cases. Contract: [contracts/register-universal-skills.md](contracts/register-universal-skills.md).
