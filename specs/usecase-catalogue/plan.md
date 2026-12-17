# ORG-CATALOGUE — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

The use cases are data (`use-cases/data/usecases.json`). `use-cases/tools/fetch_sources.py` fetches the public repositories the data names at main and at their newest release tag; `verify.py` checks every claim against them; `build.py` resolves the data (stages, agent prompt text, quoted rules, computed availability) and writes one `index.html` embedding the data, the pinned design tokens, the styles and the script. Nothing is published unless the verifier passes.

## Technical Context

- **Language/Version**: Python 3.12 for the tools (standard library only); plain JavaScript and CSS for the page.
- **Testing**: `python -m pytest -q use-cases/tests`; the browser test uses the installed headless Chrome and the verifier tests use a small fixture of fetched-repository trees.
- **Constraints**: public text carries no internal names; the directory has no dependency on other files of this repository (the tokens are copied in and a test keeps them equal to the verified block).

## Constitution Check

- Spec-driven: pass. Every file belongs to a row of this family.
- No hand-written status: pass. Availability is computed by the verifier.
- Public text hygiene: pass. The verifier refuses private hosts, paths and names.

## Project Structure

- `use-cases/data/usecases.json` — the checked use cases.
- `use-cases/tools/` — `fetch_sources.py`, `sources.py`, `verify.py`, `build.py`.
- `use-cases/site/` — `template.html`, `app.js`, `app.css`, `tokens.css`.
- `use-cases/tests/` — verifier, build and browser tests.
