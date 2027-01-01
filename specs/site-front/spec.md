# SITE-FRONT — The front site

**Spec ID:** SITE-FRONT. **Requirements:** SITE-FRONT-R001, SITE-FRONT-R002, SITE-FRONT-R003, SITE-FRONT-R004, SITE-FRONT-R005, SITE-FRONT-R006, SITE-FRONT-R007, SITE-FRONT-R008, SITE-FRONT-R009, SITE-FRONT-R010, SITE-FRONT-R011, SITE-FRONT-R012, SITE-FRONT-R013, SITE-FRONT-R014, SITE-FRONT-R015, SITE-FRONT-R016, SITE-FRONT-R017, SITE-FRONT-R018, SITE-FRONT-R019, SITE-FRONT-R020, SITE-FRONT-R021, SITE-FRONT-R032, SITE-FRONT-R033, SITE-FRONT-R034, SITE-FRONT-R035, SITE-FRONT-R036, SITE-FRONT-R037, SITE-FRONT-R038, SITE-FRONT-R039, SITE-FRONT-R040, SITE-FRONT-R041, SITE-FRONT-R042, SITE-FRONT-R043, SITE-FRONT-R044, SITE-FRONT-R045, SITE-FRONT-R046, SITE-FRONT-R047, SITE-FRONT-R048, SITE-FRONT-R049, SITE-FRONT-R050, SITE-FRONT-R060, SITE-FRONT-R061, SITE-FRONT-R062, SITE-FRONT-R063, SITE-FRONT-R064, SITE-FRONT-R065, SITE-FRONT-R066, SITE-FRONT-R067, SITE-FRONT-R068, SITE-FRONT-R069, SITE-FRONT-R070, SITE-FRONT-R071, SITE-FRONT-R072. **Delivery:** specified.
**Acceptance:** not audited.

## Delivery mapping

Component: site
Part: pipelines.front.site — The front site at the organization root

## User Scenarios and Testing

### User Story 1 - Find the project, connector or use case I need (Priority: P1)

A stranger opens the root address and wants to know what the ecosystem does, see every project and connector, and reach the documentation of one.

**Independent Test**: Run `python scripts/build_site.py --pipelines <pipelines checkout> --out build --offline`, open `build/index.html`, and run `python scripts/site_links.py build` from the pipelines checkout.

**Acceptance Scenarios**:

1. **Given** the built site, **When** a visitor opens the home page, **Then** one header, a plain statement of what the ecosystem does, the projects by group and the use cases are on the first screens, and no row id or internal state word is the primary content.
2. **Given** the connectors page, **When** a visitor types a name or picks a domain, **Then** only matching connectors stay visible.
3. **Given** `ecosystem.json`, **When** the shared header loads it, **Then** the Projects menu lists the registry's projects; when it is unavailable the header keeps its built-in list.

### User Story 2 - Move between tabs on one beautiful, steady page (Priority: P1)

A visitor moves between Use, Build, Connectors, Use cases and Canopy and expects the header, tab bar and search to stay where they are while the content changes with a calm animation, in a colour language drawn from glaciers, lagoons, jungle and fruit rather than one muted green.

**Independent Test**: Build the site, run `python scripts/check_layout.py` against it, and open every tab at 1280x800, 1920x1200, 3440x1440 and 390x844 in light and dark.

**Acceptance Scenarios**:

1. **Given** any tab, **When** the visitor follows another tab, **Then** the header rectangle is identical and only the content below it changes, with a transition unless motion is reduced.
2. **Given** `/use/` or `/build/` on a 16:10 or ultrawide screen, **Then** the blocks share one content width and wide screens use more columns.
3. **Given** the palette, **Then** every text and background pair meets WCAG AA in light and dark.

### Edge Cases

- A documentation page that is not published yet answers 404: its address leaves the registry and the card links the repository only.
- Any other registry address that does not answer fails the build.
- A video address appears only when a video is really published.

### Assumptions

- The pipelines repository owns the shared header, footer, tokens and icons; this repository builds the pages that use them.
- The use-case page and its catalogue are published under `/use-cases/` from their own builder.

## Outcome

The root address is the one public front page of the ecosystem: the home page, `/connectors/`, `/use-cases/`, `/architecture/` (Canopy), `/status/`, `/contribute/`, `/videos/`, `ecosystem.json`, a sitemap and a 404 page, all under the shared header.
The organization profile and the community files stay in the organization repository, which also redirects every old address.
