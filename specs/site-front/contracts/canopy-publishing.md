# Canopy publishing seam

Consumer: pipelines PIPE-PAGES-R056.3
Consumer: pipelines PIPE-PAGES-R057.3
Consumer: pipelines PIPE-PAGES-R042
Consumer: pipelines PIPE-PAGES-R056
Consumer: pipelines PIPE-PAGES-R057
Consumer: pipelines PIPE-PAGES-R057.2
Provider: knuckles-team.github.io SITE-FRONT-R010

## Wire shape

- The site workflow checks out `releases/` and `scripts/architecture_explorer` from the pipelines default branch.
- `build.py --mode github --page hub/build/site/architecture/index.html` writes `export/rows.json` and `export/rows.md` beside the page.
- `rows.json` holds `{schema, built_at, heads, view, digest, rows[]}`.

## Refusal codes

- `status-uncomputable`: the status report cannot compute a repository. The render exits 1 and the last page stays.
- `unsafe-path`, `export-row-missing`, `release-manifest-invalid`: see the pipelines contract. The build exits 1.

## Authoritative types

The row export schema is written by `scripts/architecture_explorer/build.py` in the pipelines repository. This repository holds no copy of it.

## Test vectors

`tests/test_architecture_explorer_site.py::test_workflow_verifies_the_export_files_before_upload` checks the export files before the upload; the pipelines repository holds the export fixtures.
