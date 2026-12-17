# SITE-FRONT — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

The front site is one build at the organization root. `scripts/build_site.py` writes the pages and the registry, wraps each page with the shared header from the pipelines repository, and adds the use-case page, Canopy and the status report. The Pages workflow publishes the tree only after the link check passes.

## Technical Context

- **Language/Version**: Python 3.12 or newer
- **Primary Dependencies**: the pipelines checkout (shell, generator, Canopy builder), the pinned design token package
- **Storage**: N/A
- **Testing**: pytest with fixtures; no network call
- **Target Platform**: GitHub Pages
- **Project Type**: static web site generator
- **Performance Goals**: N/A
- **Constraints**: public, shipped facts only; no page repeats a header
- **Scale/Scope**: about 12 page kinds and 100 connectors

## Constitution Check

- R-I public shipped facts: pass; the registry probe and the link check refuse dead addresses.
- R-II owner specs hold requirements: pass; this spec only presents the platform.

## Project Structure

- `scripts/build_site.py`, `scripts/ecosystem_registry.py`, `scripts/check_connector_copy.py`, `scripts/public_spec_report.py`, `scripts/requirement_progress.py`, `scripts/site_tokens.py` (existing)
- `site/assets/hub.css`, `site/content/`, `site/data/connector-copy.json`, `site/llms.txt` (existing)
- `.github/workflows/pages.yml`, `.github/workflows/tests.yml` (existing)

## Phase 0: Research

The findings are in [research.md](research.md).

## Phase 1: Design

1. **Owner.** The `knuckles-team.github.io` repository owns the front site; the shell belongs to pipelines and the platform requirements to their owners.
2. **Cohesion.** Page building, the registry and the connector texts change together and sit in `scripts/`; the status report changes with the generator and stays in its own module.
3. **Dependency direction.** The site depends on the pipelines checkout, never the reverse; the shell reaches the registry only through the public file.
4. **Interface depth.** none: the build exposes one command and the helpers are concrete modules with one caller each.
5. **Special cases.** The use-case page and Canopy join as pages built elsewhere through one wrap path, with no per-page branch.
6. **State.** none: the site holds no lifecycle; each build writes a whole tree.
7. **Environment.** The pipelines checkout path and the probe switch are command-line options of the build.

## Phase 2: Task approach

One task per row, producer first: build, registry, pages, then the workflow that publishes them.

## Complexity Tracking

none

## Build contract

Run `ruff check scripts tests`, `ruff format --check scripts tests` and `pytest tests` from the repository root. The pre-push `spec` gate must pass. The build adds no scanner suppression and no second copy of the shell.

## Production caller chain

The Pages workflow runs `scripts/build_site.py` (`main`), which calls `build`, `Site.wrap` and `build_registry`; the workflow then uploads the tree. No obsolete path remains to delete.

## Cross-repo seams

- `contracts/shell.md`: the shared shell, owned by PIPE-PAGES-R090, used by SITE-FRONT-R001 and SITE-FRONT-R004.
- `contracts/status-documents.md`: the generated status documents, owned by PIPE-GATES-R027, used by SITE-FRONT-R007.
- `contracts/canopy-publishing.md`: the explorer and its export, published by SITE-FRONT-R010.
