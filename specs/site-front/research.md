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
- A-3: No repository commits a derived prompt, so the page is the place to review one. Status: decided D-1. Decision: the site shows the prompts of the released wheel (SITE-FRONT-R071).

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

## Decisions

- D-1 (2026-12-21): A derived prompt is reviewed on its connector's page, which reads the newest released wheel (SITE-FRONT-R071). A committed copy was rejected, because it would need a hand edit after each release of the connector SDK.
- D-2 (2027-01-01): The site build copies a released film beside its page (SITE-FRONT-R072). The film and its record stay release assets and are in no git history; this repository lists the project, the tag and the digest of the record. Linking the asset was rejected: GitHub answers it with the type `application/octet-stream` and `nosniff`, and the signed address behind it ends after five minutes, so a paused film stops. Storing the film in a repository was rejected, because each new version would stay in the history for good. Reading the record from the default branch of the project was rejected, because a film could then not appear before the next landing in that project. The cost: a published site may hold 1 GB. The films may use 800 MB, which is about fifteen films of 50 MB, or a hundred and more connector films that serve one small file of about 6 MB each (`served` in the record). More films need shorter films, smaller files or another host.

## Alternatives

- One site per repository with its own header. Rejected: a visitor meets different headers and every repository repeats the shell.
- A site that reads live data from the platform at view time. Rejected: the front page must work with no server and no credential.
- A committed registry file kept by hand. Rejected: it drifts from the repositories; the registry is generated.

## Design language v2

- A single green wash. Rejected: the owner found the site muted and mono green. The palette is seven hues (glacier, lagoon, jungle, mango, dragonfruit, passionfruit, berry) on alpine-snow and white-sand surfaces, deep lagoon night in dark mode. Primary is glacier blue; green is one biome.
- A scroll or animation engine (GSAP, Lenis, anime.js, Theatre.js) for page motion. Rejected: the site is static and multi-page, browsers now do view transitions, scroll-linked effects and registered properties natively, and every engine adds a dependency and a licence to track.
- Lottie or Rive runtimes. Rejected: they need WebAssembly and add a runtime for animations that hand-authored SVG with CSS already covers.
- Particle and 3D libraries (three.js, tsParticles, Pixi). Rejected for the site: no surface needs them; the city owns its own renderer.
- A number-flow element for counters. Rejected for now: a registered CSS property needs no script; revisit if a custom element is acceptable.
- Shader effects: one only. The mesh-gradient shader of the paper-design package gives the hero water-like depth in about 10 KB compressed, pauses itself when hidden, and has a static equivalent, so the poster and the live effect look alike. Pinned exactly (pre-1.0).
- A footer. Removed: nothing in it was required; the Contribute page and the Projects menu hold the links.

## Review

Author: sonnet lane
Reviewer: coordinator (a different agent; sign-off requested)

- R-1: a generic connector sentence could be published. Closed by: SITE-FRONT-R006.
- R-2: a registry address that no longer answers could be published. Closed by: SITE-FRONT-R003.
