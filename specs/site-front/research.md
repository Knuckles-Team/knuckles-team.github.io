# SITE-FRONT — Research

## Grounding

- `scripts/build_site.py:1` builds the whole tree; `Site.wrap` and `Site.wrap_existing` add the shared header (SITE-FRONT-R001, SITE-FRONT-R005).
- `scripts/ecosystem_registry.py:1` builds, validates and probes the registry (SITE-FRONT-R002, SITE-FRONT-R003).
- `scripts/check_connector_copy.py:1` checks the connector texts (SITE-FRONT-R006).
- `scripts/public_spec_report.py:1` and `scripts/requirement_progress.py:1` produce the status page (SITE-FRONT-R007, SITE-FRONT-R008).
- `.github/workflows/pages.yml:1` is the one publishing workflow (SITE-FRONT-R009, SITE-FRONT-R010).
- The shared shell is owned by the pipelines repository under PIPE-PAGES-R090; the seam is `contracts/shell.md`.
- Status documents come from the pipelines generator under PIPE-GATES-R027; the seam is `contracts/status-documents.md`.

## Assumptions

- A-1: the pipelines checkout provides the shell, the generator and the Canopy builder at the default branch. Status: resolved-by-fact `.github/workflows/pages.yml:1` checks it out before the build. Decision: none needed.
- A-2: the use-case page is built by its own tool and joins the tree through SITE-FRONT-R005. Status: resolved-by-fact `scripts/build_site.py:1` takes it as an input directory. Decision: none needed.

## Gap sweep

- crud: n/a: the site is generated; nothing is created through a form.
- consumers: SITE-FRONT-R001 names the visitors and agents that read the tree.
- config: SITE-FRONT-R012 holds the one pinned setting, the token package version.
- docs: SITE-FRONT-R004 and SITE-FRONT-R011 are the pages and the agent pointer.
- observability: n/a: a static site; the workflow log and the link check are the evidence.
- security-privacy: SITE-FRONT-R004 states that pages show public facts only.
- performance: n/a: one pass over a small tree.
- deploy: SITE-FRONT-R009 is the only deploy path.
- non-goals: n/a: requirements for a component stay with its owner; this site only presents them.

## Contradictions

- same-repo: none found between the twelve rows.
- cross-repo-index: none found; `pipelines-hook spec-id-index` lists no other SITE-FRONT row.
- constitution: none found; the repository articles ask for public, shipped facts and owner specs.
- ecosystem-boundaries: none found; the routing table gives the front site its own row and prefix.

## Alternatives

- One site per repository with its own header. Rejected: a visitor meets different headers and every repository repeats the shell.
- A site that reads live data from the platform at view time. Rejected: the front page must work with no server and no credential.
- A committed registry file kept by hand. Rejected: it drifts from the repositories; the registry is generated.

## Review

Author: sonnet lane
Reviewer: coordinator (a different agent; sign-off requested)

- R-1: a generic connector sentence could be published. Closed by: SITE-FRONT-R006.
- R-2: a registry address that no longer answers could be published. Closed by: SITE-FRONT-R003.
