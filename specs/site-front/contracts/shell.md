# Shared shell seam

Provider: pipelines PIPE-PAGES-R090
Consumer: knuckles-team.github.io SITE-FRONT-R001
Consumer: knuckles-team.github.io SITE-FRONT-R004
Consumer: knuckles-team.github.io SITE-FRONT-R034

## Wire shape

- `templates/mkdocs-theme/shell/shell.json` in the pipelines repository holds the header, footer, group and project data.
- `scripts/site_shell.py` renders the header and footer as plain HTML; `build_site.py` calls `header_html`, `footer_html` and `copy_assets`.
- `assets/shell/` (stylesheet, script, icons, tokens) is written beside the built site.
- `ecosystem.json` is the registry the shell script may refresh the project list from; the header works without it.

## Refusal codes

- `SHELL_MISSING`: a built page does not carry exactly one `data-sx-header`. The link check refuses the build.

## Authoritative types

The shell data schema is the `shell.json` file in the pipelines repository. This repository holds no copy.

## Test vectors

`tests/test_site_build.py::test_the_build_writes_the_hub_directory_registry_and_sitemap` builds the hub against a pipelines checkout and asserts the single header and footer.
