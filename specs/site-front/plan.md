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

## Design language v2 (SITE-FRONT-R032 to R043)

- Tokens: `site/assets/tokens-v2.css` is loaded after the pinned package tokens and re-maps the shared names the shell reads. The biome families and the feature-motion scale were added to the package source (OVERSTORY-DESIGN-R015.7); until a package version carrying them is published and pinned in `scripts/site-tokens.lock.json`, the site keeps this file as the staging copy. After that bump the hue values are deleted from the file and only the role mapping (primary, status, category, group) stays here.
- Motion stack: CSS transitions and keyframes, the Web Animations API where needed, cross-document view transitions for tab changes, and a registered `@property` integer for counters. No animation engine, no scroll library, no particle or vector runtime. Pages call only `motion.reveal`, `motion.stagger`, `motion.draw`, `motion.count`, `motion.transition` and `motion.init`, so the implementation behind them can change without touching a page.
- Effect layer: one shader effect from the paper-design shaders package (Apache-2.0, vanilla), pinned to the exact version 0.0.84 because the package is pre-1.0, vendored through `scripts/site_shader.py` with the same lock-and-integrity mechanism as the tokens, lazily loaded on the home page only. Five of its modules are kept (about 35 KB raw, 10.4 KB compressed against a 30 KB budget) with its LICENSE and NOTICE files. Re-measure on every bump.
- Shell: the header, tab bar and search keep one geometry. Canopy is built by the pipelines explorer builder, which still marks its header wide; `scripts/architecture_shell.py` drops that class after the build. The lasting fix is for the explorer builder to stop emitting it; this step is then a no-op.
- Proof: `scripts/check_contrast.py` (unit tested) and `scripts/check_layout.py` (manual, needs a browser).

## Cross-repo seams (design language v2)

- `OVERSTORY-DESIGN-R015.7` (overstory, `packages/design-tokens`): the palette and motion scale this site stages in `tokens-v2.css`. Published as `@knuckles-team/arbora-design-tokens`.
- `PIPE-PAGES-R090` (pipelines): the shared shell stylesheet and script this site layers `shell-v2.css` over; the explorer builder owns the wide header class this site removes after the build.

