"""The Connectors and Agents tabs and their detail pages (SITE-FRONT-R022 to R029).

Every name on these pages is the name it was given: a connector by its package name, an agent by the title
of its prompt. A connector is in one category, the explorer model's domain. Each connector and each agent has a
page inside the site, under the shared shell, with breadcrumbs, a way back and a secondary link to its source
that opens in a new tab. A section whose data the build does not hold is left out and listed, never filled in.
Styling is carried by class names and CSS custom properties; the values come from the design tokens.
Standard library only.
"""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

import connector_docs
import site_numbers

AGENT_PAGE = "/agents/"
# The size at which an earlier text list was cut. A tool count that equals it means a list was truncated, not counted.
TOOL_PAGE_SIZE = 60
SOURCE_LABEL = "Source (opens in a new tab)"
INSTALL_THROUGH_ARBORA = "arbora plugin install --harness <your harness>"


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def agent_href(agent: dict) -> str:
    owner, stem = agent["id"].split("/", 1)
    return f"/agents/{owner}/{stem}/"


def new_tab(href: str, label: str = SOURCE_LABEL) -> str:
    """The one kind of link that leaves the site: secondary, in a new tab."""
    return (
        f'<a class="cx-action cx-action--source press" href="{_e(href)}" target="_blank" '
        f'rel="noopener noreferrer">{_e(label)}</a>'
    )


def crumbs(*steps: tuple[str, str | None]) -> str:
    """Breadcrumbs: every step but the last is a page of this site."""
    items = []
    for label, href in steps:
        if href:
            items.append(
                f'<li><a href="{_e(href)}" target="_self">{_e(label)}</a></li>'
            )
        else:
            items.append(f'<li><span aria-current="page">{_e(label)}</span></li>')
    return f'<nav class="cat-crumbs" aria-label="Breadcrumb"><ol>{"".join(items)}</ol></nav>'


def band_style(key: str) -> str:
    """The category attribute the stylesheet maps onto one hue family (``catalog.css``)."""
    return f'data-cat="{_e(key)}"'


INDEXED = Path(__file__).resolve().parents[1] / "site/data/indexed-packages.json"


def install_command(connector: str) -> str:
    """The package index only for a name that is a release of ours; the repository for every other connector."""
    if connector in json.loads(INDEXED.read_text(encoding="utf-8"))["packages"]:
        return f"pip install {connector}"
    return (
        f'pip install "{connector} @ git+https://github.com/Knuckles-Team/{connector}"'
    )


PACKAGE_WORD = re.compile(r"\b\w+-(?:mcp|api|agent|connector)\b", re.IGNORECASE)


#: So many questions of an agent stand open on its page; the rest is folded.
SHOWN_CASES = 12


class Catalog:
    """Builds the pages from the registry, the connector texts, the use cases and the agent data."""

    def __init__(
        self,
        registry: dict,
        *,
        copy: dict[str, dict],
        usecases: dict | None,
        agents: list[dict],
        details: dict[str, dict],
        facts: dict[str, dict],
        numbers: dict | None = None,
        docs: dict[str, dict] | None = None,
        project_docs: dict[str, dict] | None = None,
        agent_cases: dict[str, list[dict]] | None = None,
    ) -> None:
        self.agent_cases = agent_cases or {}
        self.numbers = numbers
        self.docs = docs or {}
        self.project_docs = project_docs or {}
        self.registry = registry
        self.copy = copy
        self.cases = (usecases or {}).get("use_cases", [])
        self.agents = agents
        self.details = details
        self.facts = facts
        self.cats = {c["key"]: c for c in registry["categories"]}
        self.by_id = {c["id"]: c for c in registry["connectors"]}
        self.missing: dict[str, list[str]] = {}

    # --- data -----------------------------------------------------------------------------
    def agents_of(self, owner: str) -> list[dict]:
        return sorted(
            (a for a in self.agents if a["owner"] == owner),
            key=lambda a: a["name"].lower(),
        )

    def cases_of(self, repo: str) -> list[dict]:
        return [
            c
            for c in self.cases
            if any(s.get("connector") == repo for s in c.get("steps", []))
        ]

    def note(self, page: str, section: str) -> None:
        self.missing.setdefault(section, []).append(page)

    @property
    def unsourced(self) -> list[str]:
        """One line for each section that some pages left out because the build holds no data for it."""
        return [
            f"{len(pages)} pages leave out {section} (no source data in this build)"
            for section, pages in sorted(self.missing.items())
        ]

    def served_tools(self, repo: str) -> list[str]:
        """The tools the connector's newest release serves, and nothing else: no count is shown without them.

        The list comes from the connector's released tree (the use-case build writes it as ``tools_released``). The
        default branch is only a cross-check shown on the status line, never a count, because a connector that proxies
        an upstream registers few tools itself and a scan of its main tree would understate what it serves.
        """
        names = list(self.facts.get(repo, {}).get("tools_released") or [])
        if len(names) == TOOL_PAGE_SIZE:
            raise ValueError(
                f"TOOL_COUNT_AT_PAGE_SIZE: {repo} shows exactly {TOOL_PAGE_SIZE} tools, "
                "the size at which lists were cut; count the connector's registered tools instead"
            )
        return names

    # --- the Connectors tab -----------------------------------------------------------------
    def connector_card(self, c: dict) -> str:
        names = self.served_tools(c["id"])
        tools = len(names)
        system = (
            f'<span class="cat-card__system">Connects {_e(c["system"])}</span>'
            if c["system"]
            else ""
        )
        text = " ".join(
            [
                c["name"],
                c["system"],
                c["purpose"],
                c["domain_title"],
                *c["questions"],
                *names,
            ]
        ).lower()
        meter = (
            f'<span class="cat-card__meta">{tools} tool{"" if tools == 1 else "s"}</span>'
            if tools
            else ""
        )
        return (
            f'<li class="cat-card lift" data-domain="{_e(c["domain"])}" data-text="{_e(text)}">'
            f'<a class="cat-card__name" href="/connectors/{_e(c["id"])}/" target="_self">{_e(c["name"])}</a>'
            f'{system}<p class="cat-card__purpose">{_e(c["purpose"])}</p>{meter}</li>'
        )

    def connectors_index(self) -> str:
        reg = self.registry
        chips = "".join(
            f'<li><button class="hub-chip" type="button" data-domain-filter="{_e(k["key"])}" aria-pressed="false" {band_style(k["key"])}>'
            f"{_e(k['title'])} <small>{sum(1 for c in reg['connectors'] if c['domain'] == k['key'])}</small></button></li>"
            for k in reg["categories"]
        )
        bands = []
        for cat in reg["categories"]:
            members = [c for c in reg["connectors"] if c["domain"] == cat["key"]]
            if not members:
                continue
            bands.append(
                f'<section class="cat-band" data-motion="reveal" id="cat-{_e(cat["key"])}" data-band="{_e(cat["key"])}" {band_style(cat["key"])}>'
                f'<header class="cat-band__head"><h2>{_e(cat["title"])} <small>{len(members)}</small></h2>'
                f"<p>{_e(cat['description'])}</p>"
                f'<a class="cat-band__more" href="/connectors/{_e(cat["key"])}/" target="_self">Only this category</a></header>'
                f'<ul class="cat-cards" data-motion="stagger">{"".join(self.connector_card(c) for c in members)}</ul></section>'
            )
        n = (
            self.numbers["repositories"]["connectors"]
            if self.numbers
            else len(reg["connectors"])
        )
        scope = (
            f'<p class="hub-status" id="scope">{_e(site_numbers.connector_line(self.numbers))} {_e(site_numbers.scope(self.numbers))}</p>'
            if self.numbers and "rows" in self.numbers
            else ""
        )
        return f"""
<div class="hub-page-head">
  <h1>Connectors</h1>
  <p class="hub-lede">Each connector links agents to one external system and keeps the name it was given. They are grouped by what they reach. Search by name, system, purpose or tool. Yours is missing? <a href="/build/#connector" target="_self">Build it in one go.</a></p>
</div>
<section class="hub-section" data-motion="reveal" id="search">
  <label class="sx-visually-hidden" for="cq">Search connectors</label>
  <input class="hub-search" id="cq" type="search" placeholder="Search {n} connectors" autocomplete="off">
  <ul class="hub-chips" id="domains">{chips}</ul>
  <p class="hub-status" id="count" role="status" aria-live="polite">{n} connectors</p>
  <div id="bands">{"".join(bands)}</div>
  <p class="hub-empty" id="none" hidden>No connector matches. Try a shorter search or clear the category.</p>
  {scope}
</section>
<script>{CONNECTOR_JS}</script>
"""

    # --- one project ----------------------------------------------------------------------------
    def project_page(self, p: dict) -> str:
        """A project's page is its documentation: the README and the docs tree of its released tree (SITE-FRONT-R049)."""
        repo = p["id"]
        actions = [
            '<a class="cx-action cx-action--primary press" href="/" target="_self">Back to the ecosystem</a>',
            '<a class="cx-action press" href="#documentation" target="_self">Documentation</a>',
            f'<a class="cx-action press" href="/architecture/#repo={_e(repo)}" target="_self">Canopy</a>'
            + new_tab(p["repo_url"]),
        ]
        return (
            f'<div class="hub-page-head">{crumbs(("Ecosystem", "/"), (p["name"], None))}'
            f'<h1>{_e(p["name"])}</h1><p class="hub-lede">{_e(p["purpose"])}</p>'
            f'<div class="cx-actions">{"".join(actions)}</div></div>'
            f"{connector_docs.block(self.project_docs.get(repo))}"
        )

    def category_page(self, cat: dict) -> str:
        members = [c for c in self.registry["connectors"] if c["domain"] == cat["key"]]
        return (
            f'<div class="hub-page-head">{crumbs(("Ecosystem", "/"), ("Connectors", "/connectors/"), (cat["title"], None))}'
            f'<h1>{_e(cat["title"])}</h1><p class="hub-lede">{_e(cat["description"])}</p></div>'
            f'<section class="cat-band" {band_style(cat["key"])}><ul class="cat-cards" data-motion="stagger">'
            f"{''.join(self.connector_card(c) for c in members)}</ul></section>"
        )

    # --- one connector -----------------------------------------------------------------------
    def connector_page(self, c: dict) -> str:
        repo = c["id"]
        text = self.copy.get(repo, {})
        cat = self.cats[c["domain"]]
        facts = self.facts.get(repo, {})
        page = f"/connectors/{repo}/"
        docs = c["page_url"]
        actions = [
            '<a class="cx-action cx-action--primary press" href="/" target="_self">Back to the ecosystem</a>'
        ]
        if repo in self.docs:
            actions.append(
                '<a class="cx-action press" href="#documentation" target="_self">Documentation</a>'
            )
        elif docs:
            actions.append(
                f'<a class="cx-action press" href="{_e(docs)}" target="_self">Documentation</a>'
            )
        actions.append(
            f'<a class="cx-action press" href="/architecture/#repo={_e(repo)}" target="_self">Canopy</a>'
            + new_tab(c["repo_url"])
        )
        sections = [self._what(c, text)]
        sections.append(self._tools(c, text, facts))
        sections.append(self._resources(page, facts))
        sections.append(self._agents(repo))
        sections.append(self._use_cases(repo))
        sections.append(self._status(page, c, facts))
        sections.append(self._specs(page, facts))
        sections.append(self._install(c))
        sections.append(connector_docs.block(self.docs.get(repo)))
        chips = f'<span class="cx-chip cx-chip--category" {band_style(cat["key"])}>{_e(cat["title"])}</span>'
        system = (
            f'<p class="cat-system">Connects {_e(c["system"])}</p>'
            if c["system"]
            else ""
        )
        return (
            f'<div class="hub-page-head cat-detail" data-category="{_e(cat["key"])}" {band_style(cat["key"])}>'
            f"{crumbs(('Ecosystem', '/'), ('Connectors', '/connectors/'), (cat['title'], f'/connectors/{cat["key"]}/'), (repo, None))}"
            f"<h1>{_e(repo)}</h1>{chips}{system}"
            f'<div class="cx-actions">{"".join(actions)}</div></div>'
            f"{''.join(s for s in sections if s)}"
        )

    def _what(self, c: dict, text: dict) -> str:
        questions = "".join(
            f"<li>{_e(q)}</li>" for q in text.get("questions", c.get("questions", []))
        )
        asks = (
            f'<h3>Ask your agent</h3><ul class="cat-list">{questions}</ul>'
            if questions
            else ""
        )
        return f'<section class="hub-section" data-motion="reveal" id="what"><h2>What it does</h2><p>{_e(c["purpose"])}</p>{asks}</section>'

    def _tools(self, c: dict, text: dict, facts: dict) -> str:
        tools = self.served_tools(c["id"])
        if not tools:
            self.note(f"/connectors/{c['id']}/", "tools")
            return ""
        released = (
            set(facts["tools_released"])
            if facts.get("tools_released") is not None
            else None
        )
        main = set(facts.get("tools_main", []))
        effects = facts.get("effects", {})
        changing = {"write_safe", "destructive", "approval_required"}

        def row(tool: str) -> str:
            return f"<li><code>{_e(tool)}</code></li>"

        reads = [t for t in tools if effects.get(t) == "read"]
        writes = [t for t in tools if effects.get(t) in changing]
        other = [t for t in tools if t not in reads and t not in writes]

        def group(title: str, items: list[str], note: str) -> str:
            if not items:
                return ""
            body = f'<ul class="cat-tools">{"".join(row(t) for t in items)}</ul>'
            if len(items) > 12:
                body = (
                    f"<details><summary>Show all {len(items)}</summary>{body}</details>"
                )
            return f'<div class="cat-toolgroup"><h3>{_e(title)} <small>{len(items)}</small></h3><p>{_e(note)}</p>{body}</div>'

        pending = (
            f'<p class="cat-state">{len(main - released)} more on the default branch for the next release.</p>'
            if released is not None and main - released
            else ""
        )
        return (
            f'<section class="hub-section" data-motion="reveal" id="tools"><h2>Tools <small>{len(tools)}</small></h2>'
            f"{group('Read data', reads, 'These look things up and change nothing.')}"
            f"{group('Change data', writes, 'Each one asks for a person to approve it first.')}"
            f"{group('Effect not declared', other, 'The connector does not state whether these read or change data.') if (reads or writes) else group('All tools', other, 'The connector does not declare which of these read or change data.')}"
            f"{pending}</section>"
        )

    def _resources(self, page: str, facts: dict) -> str:
        resources = facts.get("resources")
        if not resources:
            self.note(page, "resources")
            return ""
        items = "".join(f"<li><code>{_e(r)}</code></li>" for r in resources)
        return f'<section class="hub-section" data-motion="reveal" id="resources"><h2>Resources</h2><ul class="cat-list">{items}</ul></section>'

    def _agents(self, repo: str) -> str:
        agents = self.agents_of(repo)
        if not agents:
            return ""
        items = "".join(
            f'<li><a href="{_e(agent_href(a))}" target="_self">{_e(a["name"])}</a>'
            f'<span class="cat-state">{"Released" if a["avail"] == "works_today" else "Next release"}</span></li>'
            for a in agents
        )
        return f'<section class="hub-section" data-motion="reveal" id="agents"><h2>Agents it serves <small>{len(agents)}</small></h2><ul class="cat-list">{items}</ul></section>'

    def _use_cases(self, repo: str) -> str:
        cases = self.cases_of(repo)
        if not cases:
            return '<section class="hub-section" data-motion="reveal" id="use-cases"><h2>Use cases</h2><p class="hub-empty">No published use case uses this connector yet.</p></section>'
        items = "".join(
            f'<li><a href="/use-cases/#{_e(c["id"])}" target="_self">{_e(c["title"])}</a></li>'
            for c in cases
        )
        return f'<section class="hub-section" data-motion="reveal" id="use-cases"><h2>Use cases <small>{len(cases)}</small></h2><ul class="cat-list">{items}</ul></section>'

    def _status(self, page: str, c: dict, facts: dict) -> str:
        if not facts:
            self.note(page, "status")
            return ""
        rows = []
        if facts.get("version"):
            rows.append(f"<dt>Released version</dt><dd>{_e(facts['version'])}</dd>")
        if "archived" in facts:
            rows.append(
                f"<dt>Maintained</dt><dd>{'No, archived' if facts['archived'] else 'Yes'}</dd>"
            )
        if facts.get("tools_released") is not None and facts.get("tools_main"):
            rows.append(
                f"<dt>Tools released</dt><dd>{len(facts['tools_released'])} of {len(facts['tools_main'])} on the default branch</dd>"
            )
        return f'<section class="hub-section" data-motion="reveal" id="status"><h2>Status</h2><dl class="cat-facts">{"".join(rows)}</dl></section>'

    def _specs(self, page: str, facts: dict) -> str:
        rows = facts.get("spec_rows")
        if not rows:
            self.note(page, "specs and rows")
            return ""
        return (
            '<section class="hub-section" data-motion="reveal" id="specs"><h2>Specs and requirements</h2>'
            f'<p>{_e(rows)} requirement rows in its specs. <a href="/status/" target="_self">Delivery status of every project</a></p></section>'
        )

    def _install(self, c: dict) -> str:
        command = install_command(c["id"])
        return (
            '<section class="hub-section" data-motion="reveal" id="install"><h2>Install</h2>'
            f"<p>On its own:</p><pre><code>{_e(command)}</code></pre>"
            f"<p>Through Arbora, connect your assistant once:</p><pre><code>{_e(INSTALL_THROUGH_ARBORA)}</code></pre></section>"
        )

    # --- the Agents tab ------------------------------------------------------------------------
    def agent_item(self, a: dict, cat: str = "") -> str:
        released = a["avail"] == "works_today"
        cases = len(a.get("usecases", [])) + len(self.agent_cases.get(a["ref"], []))
        owner = a["owner"]
        who = (
            f'<a class="hub-agent__owner" href="/connectors/{_e(owner)}/" target="_self">{_e(owner)}</a>'
            if owner in self.by_id
            else f'<span class="hub-agent__owner">{_e(owner) if not a["builtin"] else "Arbora"}</span>'
        )
        return (
            f'<li class="hub-agent" data-agent data-role="{_e(a["role_line"])}" data-cat="{_e(cat)}" '
            f'data-state="{"released" if released else "soon"}" data-owner="{_e(owner)}">'
            f'<a class="hub-agent__name" href="{_e(agent_href(a))}" target="_self" title="{_e(a["role_line"])}">{_e(a["name"])}</a>'
            f"{who}"
            f'<span class="hub-agent__state hub-agent__state--{"ok" if released else "soon"}">{"Released" if released else "Not yet released"}</span>'
            f'<span class="hub-agent__cases">{f"{cases} use case" + ("s" if cases != 1 else "") if cases else "\u2014"}</span></li>'
        )

    def _agent_group(
        self, key: str, title: str, items: list[dict], style: str = ""
    ) -> str:
        rows = "".join(
            self.agent_item(a, key)
            for a in sorted(items, key=lambda a: (a["name"].lower(), a["owner"]))
        )
        return (
            f'<details class="agent-group" data-agent-group data-cat="{_e(key)}" {style}>'
            f'<summary><span class="agent-group__title">{_e(title)}</span> <small data-total="{len(items)}">{len(items)}</small></summary>'
            f'<ul class="hub-agents">{rows}</ul></details>'
        )

    def agents_index(self) -> str:
        head = (
            '<div class="hub-page-head"><h1>Agents</h1>'
            '<p class="hub-lede">Every agent the connectors and Arbora serve, under the name it was given. Open one to read what it is told, what needs a person\'s approval, and the use cases it takes part in. Search matches the purpose of each agent too.</p></div>'
        )
        if not self.agents:
            return (
                head
                + '<section class="hub-section"><p class="hub-empty">The list of agents is generated with the use cases. This local build did not generate it.</p></section>'
            )
        groups: list[tuple[str, str, list[dict], str]] = []
        builtin = [a for a in self.agents if a["builtin"]]
        if builtin:
            groups.append(("arbora", "Built into Arbora", builtin, ""))
        owners = {a["owner"] for a in self.agents if not a["builtin"]}
        placed: set[str] = set()
        for cat in self.registry["categories"]:
            members = [
                a
                for a in self.agents
                if not a["builtin"]
                and self.by_id.get(a["owner"], {}).get("domain") == cat["key"]
            ]
            if members:
                placed.update(a["owner"] for a in members)
                groups.append(
                    (cat["key"], cat["title"], members, band_style(cat["key"]))
                )
        stray = sorted(owners - placed)
        if stray:
            groups.append(
                (
                    "elsewhere",
                    "Served elsewhere",
                    [a for a in self.agents if a["owner"] in stray],
                    "",
                )
            )
            self.missing.setdefault(
                "a category for the agents of " + ", ".join(stray), []
            ).append("/agents/")
        chips = "".join(
            f'<li><button class="hub-chip" type="button" data-agent-cat="{_e(k)}" aria-pressed="false">{_e(t)} <small>{len(m)}</small></button></li>'
            for k, t, m, _ in groups
        )
        states = "".join(
            f'<li><button class="hub-chip" type="button" data-agent-state="{k}" aria-pressed="false">{t}</button></li>'
            for k, t in (("released", "Released"), ("soon", "Not yet released"))
        )
        n = len(self.agents)
        bands = "".join(self._agent_group(k, t, m, st) for k, t, m, st in groups)
        return (
            head + '<section class="hub-section">'
            '<div class="agent-tools"><label class="sx-visually-hidden" for="aq">Search agents</label>'
            f'<input class="hub-search" id="aq" type="search" placeholder="Search {n} agents" autocomplete="off">'
            '<button class="agent-toggle" type="button" id="atoggle" hidden>Expand all</button></div>'
            f'<ul class="hub-chips" id="acats" aria-label="Category">{chips}</ul>'
            f'<ul class="hub-chips" id="astates" aria-label="Status">{states}</ul>'
            f'<p class="hub-status" id="acount" role="status" aria-live="polite">{n} agents</p>'
            f'{bands}<p class="hub-empty" id="anone" hidden>No agent matches. Try a shorter search.</p></section>'
            f"<script>{AGENT_JS}</script>"
        )

    # --- one agent --------------------------------------------------------------------------------
    def agent_page(self, a: dict) -> str:
        owner, stem = a["id"].split("/", 1)
        page = agent_href(a)
        detail = self.details.get(owner, {}).get(stem)
        connector = self.by_id.get(owner)
        cat = self.cats.get(connector["domain"]) if connector else None
        trail = [("Ecosystem", "/"), ("Agents", "/agents/")]
        if cat:
            trail.append((cat["title"], f"/connectors/{cat['key']}/"))
        if connector:
            trail.append((owner, f"/connectors/{owner}/"))
        trail.append((a["name"], None))
        actions = [
            '<a class="cx-action cx-action--primary press" href="/agents/" target="_self">Back to the agents</a>'
        ]
        if connector:
            actions.append(
                f'<a class="cx-action press" href="/connectors/{_e(owner)}/" target="_self">The {_e(owner)} connector</a>'
            )
        if detail and detail.get("source_url"):
            actions.append(
                new_tab(detail["source_url"], "Prompt source (opens in a new tab)")
            )
        sections = []
        if detail:
            sections.append(self._agent_text(detail))
        else:
            self.note(page, "the prompt text")
        sections.append(self._agent_cases(a))
        state = "Released" if a["avail"] == "works_today" else "Not yet released"
        served = (
            f'<a href="/connectors/{_e(owner)}/" target="_self">{_e(owner)}</a>'
            if connector
            else _e(a.get("ownerName", owner))
        )
        style = band_style(cat["key"]) if cat else ""
        return (
            f'<div class="hub-page-head cat-detail" {style}>{crumbs(*trail)}<h1>{_e(a["name"])}</h1>'
            f'<p class="hub-lede">{_e(a.get("tagline") or a["role_line"])}</p>'
            f'<p class="cat-system">Served by {served}. {state}.</p>'
            f'<div class="cx-actions">{"".join(actions)}</div></div>{"".join(sections)}'
        )

    def _agent_text(self, d: dict) -> str:
        out = []
        if d.get("goal"):
            out.append(
                f'<section class="hub-section" data-motion="reveal" id="goal"><h2>Goal</h2><p>{_e(d["goal"])}</p></section>'
            )
        if d.get("directive"):
            out.append(
                f'<section class="hub-section" data-motion="reveal" id="directive"><h2>What it is told</h2><p>{_e(d["directive"])}</p></section>'
            )
        if d.get("workflow"):
            steps = "".join(f"<li>{_e(s)}</li>" for s in d["workflow"])
            out.append(
                f'<section class="hub-section" data-motion="reveal" id="workflow"><h2>How it works</h2><ol class="cat-list">{steps}</ol></section>'
            )
        if d.get("approval"):
            items = "".join(f"<li><code>{_e(t)}</code></li>" for t in d["approval"])
            out.append(
                f'<section class="hub-section" data-motion="reveal" id="approval"><h2>Needs a person\'s approval</h2><ul class="cat-list">{items}</ul></section>'
            )
        rules = [r for r in d.get("rules", []) if r.get("polarity") == "must_not"]
        if rules:
            items = "".join(f"<li>{_e(r['text'])}</li>" for r in rules)
            out.append(
                f'<section class="hub-section" data-motion="reveal" id="never"><h2>What it must never do</h2><ul class="cat-list">{items}</ul></section>'
            )
        return "".join(out)

    def _agent_cases(self, a: dict) -> str:
        cases = a.get("usecases", [])
        asked = self.agent_cases.get(a["ref"], [])
        if asked:
            return self._asked(cases, asked)
        if not cases:
            return '<section class="hub-section" data-motion="reveal" id="use-cases"><h2>Use cases</h2><p class="hub-empty">No published use case uses this agent yet.</p></section>'
        items = "".join(
            f'<li><a href="/use-cases/#{_e(c["id"])}" target="_self">{_e(c["title"])}</a></li>'
            for c in cases
        )
        return f'<section class="hub-section" data-motion="reveal" id="use-cases"><h2>Use cases <small>{len(cases)}</small></h2><ul class="cat-list">{items}</ul></section>'

    def _asked(self, cases: list[dict], asked: list[dict]) -> str:
        """The use cases shown step by step, then what else the agent can be asked."""

        def line(c: dict) -> str:
            first = " <small>Asks you first.</small>" if c["asks_first"] else ""
            return f"<li>{_e(c['question'])}{first}</li>"

        out = [
            (
                '<section class="hub-section" data-motion="reveal" id="use-cases">'
                f"<h2>Use cases <small>{len(cases) + len(asked)}</small></h2>"
            )
        ]
        if cases:
            items = "".join(
                f'<li><a href="/use-cases/#{_e(c["id"])}" target="_self">{_e(c["title"])}</a></li>'
                for c in cases
            )
            out.append(f'<h3>Shown step by step</h3><ul class="cat-list">{items}</ul>')
        shown = "".join(line(c) for c in asked[:SHOWN_CASES])
        out.append(
            "<h3>What you can ask it</h3><p>Read from what the agent declares; not yet passed runs.</p>"
            f'<ul class="cat-list">{shown}</ul>'
        )
        rest = asked[SHOWN_CASES:]
        if rest:
            items = "".join(line(c) for c in rest)
            out.append(
                f'<details><summary>{len(rest)} more</summary><ul class="cat-list">{items}</ul></details>'
            )
        return "".join(out) + "</section>"

    # --- the search index -------------------------------------------------------------------------------
    def search_index(self) -> dict:
        """One entry for each project, connector, agent and use case (SITE-FRONT-R029)."""
        entries = []
        for p in self.registry["projects"]:
            entries.append(
                {
                    "kind": "project",
                    "name": p["name"],
                    "url": p.get("page_url") or p["repo_url"],
                    "text": p["purpose"],
                }
            )
        for c in self.registry["connectors"]:
            tools = " ".join(self.served_tools(c["id"]))
            entries.append(
                {
                    "kind": "connector",
                    "name": c["name"],
                    "url": f"/connectors/{c['id']}/",
                    "category": c["domain"],
                    "text": f"{c['system']} {c['purpose']} {tools}".strip(),
                }
            )
        for a in self.agents:
            connector = self.by_id.get(a["owner"])
            entries.append(
                {
                    "kind": "agent",
                    "name": a["name"],
                    "url": agent_href(a),
                    "category": connector["domain"] if connector else "",
                    "text": f"{a['role_line']} {a['owner']}",
                }
            )
        for c in self.cases:
            entries.append(
                {
                    "kind": "use case",
                    "name": c["title"],
                    "url": f"/use-cases/#{c['id']}",
                    "text": c.get("summary", ""),
                }
            )
        return {"schema": 1, "entries": entries}

    # --- writing ------------------------------------------------------------------------------------------
    def machine_titles(self) -> list[str]:
        """Agent ids whose title repeats a package name: made by a tool at the source, to be renamed there."""
        return sorted(
            a["id"]
            for a in self.agents
            if not a["builtin"] and PACKAGE_WORD.search(a["name"])
        )

    def write(self, site) -> None:
        for agent_id in self.machine_titles():
            self.note(
                agent_id,
                "a given title (it repeats a package name; rename it in the connector)",
            )
        site.write(
            "connectors/index.html",
            site.wrap(
                self.connectors_index(),
                title="Connectors | Arbora ecosystem",
                section="connectors",
                description="Every connector under the name it was given, grouped by category, with a search.",
            ),
        )
        for cat in self.registry["categories"]:
            if any(c["domain"] == cat["key"] for c in self.registry["connectors"]):
                site.write(
                    f"connectors/{cat['key']}/index.html",
                    site.wrap(
                        self.category_page(cat),
                        title=f"{cat['title']} connectors | Arbora ecosystem",
                        section="connectors",
                        description=cat["description"],
                    ),
                )
        for p in self.registry["projects"]:
            if p.get("page_url") and p["id"] in self.project_docs:
                site.write(
                    f"projects/{p['id']}/index.html",
                    site.wrap(
                        self.project_page(p),
                        title=f"{p['name']} | Arbora ecosystem",
                        section=None,
                        description=p["purpose"],
                    ),
                )
        for c in self.registry["connectors"]:
            site.write(
                f"connectors/{c['id']}/index.html",
                site.wrap(
                    self.connector_page(c),
                    title=f"{c['id']} | {c['domain_title']} | Arbora ecosystem",
                    section="connectors",
                    description=c["purpose"],
                ),
            )
        site.write(
            "agents/index.html",
            site.wrap(
                self.agents_index(),
                title="Agents | Arbora ecosystem",
                section="agents",
                description="Every agent, grouped by category and connector.",
            ),
        )
        for a in self.agents:
            owner, stem = a["id"].split("/", 1)
            site.write(
                f"agents/{owner}/{stem}/index.html",
                site.wrap(
                    self.agent_page(a),
                    title=f"{a['name']} | Agents | Arbora ecosystem",
                    section="agents",
                    description=a["role_line"],
                ),
            )
        site.write(
            "search-index.json", json.dumps(self.search_index(), ensure_ascii=False)
        )
        site.write(
            "categories.json",
            json.dumps(
                {"schema": 1, "categories": self.registry["categories"]},
                indent=1,
                ensure_ascii=False,
            )
            + "\n",
        )


HUB_MAJOR = 1


def write_hub_assets(out: Path, pipelines: Path, tokens_css: str) -> dict:
    """Publish the versioned design asset set at ``/assets/hub/v<major>/`` (SITE-FRONT-R030).

    ``connector.css`` is the bundle a connector page links: the tokens, the shared shell rules and the catalog and
    connector-bar rules, in that order. The parts, ``shell.js``, ``categories.json`` and a manifest with the sha256 of
    each file ride beside it.
    """
    import hashlib

    root = Path(__file__).resolve().parents[1]
    shell = pipelines / "templates/mkdocs-theme/shell"
    assets = root / "site/assets"
    parts = {
        "tokens.css": tokens_css,
        "tokens-v2.css": (assets / "tokens-v2.css").read_text(encoding="utf-8"),
        "shell.css": (shell / "shell.css").read_text(encoding="utf-8"),
        "shell-v2.css": (assets / "shell-v2.css").read_text(encoding="utf-8"),
        "motion.css": (assets / "motion.css").read_text(encoding="utf-8"),
        "catalog.css": (assets / "catalog.css").read_text(encoding="utf-8"),
    }
    bundle = "\n".join(parts.values())
    files = {
        **parts,
        "connector.css": bundle,
        "shell.js": (shell / "shell.js").read_text(encoding="utf-8"),
        "motion.js": (assets / "motion.js").read_text(encoding="utf-8"),
    }
    target = out / "assets" / "hub" / f"v{HUB_MAJOR}"
    target.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (target / name).write_text(text, encoding="utf-8")
    model = json.loads(
        (pipelines / "scripts/architecture_explorer/model.json").read_text(
            encoding="utf-8"
        )
    )
    from ecosystem_registry import categories

    cats = {"schema": 1, "categories": categories(model)}
    (target / "categories.json").write_text(
        json.dumps(cats, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    names = [*files, "categories.json"]
    manifest = {
        "major": HUB_MAJOR,
        "files": {
            n: hashlib.sha256((target / n).read_bytes()).hexdigest()
            for n in sorted(names)
        },
    }
    (target / "manifest.json").write_text(
        json.dumps(manifest, indent=1) + "\n", encoding="utf-8"
    )
    return manifest


def load_details(usecases: Path | None) -> dict[str, dict]:
    """The prompt texts the use-case build writes, one file per serving repository."""
    out: dict[str, dict] = {}
    if usecases and (usecases / "agents").is_dir():
        for path in sorted((usecases / "agents").glob("*.json")):
            out[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return out


def load_agent_cases(usecases: Path | None) -> dict[str, list[dict]]:
    """What each agent can be asked, by its reference (ORG-CATALOGUE-R046)."""
    path = usecases / "catalogue" / "agent-cases.v1.json" if usecases else None
    if path is None or not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))["agents"]


def load_facts(usecases: Path | None) -> dict[str, dict]:
    """Per-connector release facts (version, archived, released tools, resources, specs), when the use-case build wrote them."""
    path = usecases / "connector-facts.json" if usecases else None
    if path and path.is_file():
        return json.loads(path.read_text(encoding="utf-8")).get("connectors", {})
    return {}


CONNECTOR_JS = """
(function(){
  var q=document.getElementById('cq'),cnt=document.getElementById('count'),none=document.getElementById('none');
  var cards=[].slice.call(document.querySelectorAll('.cat-card')),bands=[].slice.call(document.querySelectorAll('.cat-band'));
  var chips=[].slice.call(document.querySelectorAll('[data-domain-filter]'));
  var dom='';
  function apply(){
    (window.motion?window.motion.transition:function(f){f();})(paint);
  }
  function paint(){
    var t=q.value.trim().toLowerCase(),n=0;
    cards.forEach(function(li){
      var ok=(!dom||li.dataset.domain===dom)&&(!t||li.dataset.text.indexOf(t)>-1);
      li.hidden=!ok; if(ok)n++;
    });
    bands.forEach(function(b){b.hidden=!b.querySelector('.cat-card:not([hidden])');});
    cnt.textContent=n+(n===1?' connector':' connectors');
    none.hidden=n>0;
    chips.forEach(function(c){c.setAttribute('aria-pressed',String(c.dataset.domainFilter===dom));});
    var p=new URLSearchParams(); if(t)p.set('q',t); if(dom)p.set('domain',dom);
    history.replaceState(null,'',location.pathname+(p.toString()?'?'+p:'')+location.hash);
  }
  chips.forEach(function(c){c.addEventListener('click',function(){dom=dom===c.dataset.domainFilter?'':c.dataset.domainFilter;apply();});});
  q.addEventListener('input',apply);
  var s=new URLSearchParams(location.search); q.value=s.get('q')||''; dom=s.get('domain')||''; apply();
  if(location.hash==='#search'){q.focus();}
})();
"""

AGENT_JS = """(function(){var q=document.getElementById('aq');if(!q)return;var rows=[].slice.call(document.querySelectorAll('[data-agent]'));var groups=[].slice.call(document.querySelectorAll('[data-agent-group]'));var count=document.getElementById('acount');var none=document.getElementById('anone');var toggle=document.getElementById('atoggle');var cat='',state='';toggle.hidden=false;
function chips(sel,attr,set){[].forEach.call(document.querySelectorAll(sel),function(b){b.addEventListener('click',function(){var v=b.getAttribute(attr);var on=b.getAttribute('aria-pressed')==='true';[].forEach.call(document.querySelectorAll(sel),function(o){o.setAttribute('aria-pressed','false')});if(!on)b.setAttribute('aria-pressed','true');set(on?'':v);apply()})})}
chips('[data-agent-cat]','data-agent-cat',function(v){cat=v});chips('[data-agent-state]','data-agent-state',function(v){state=v});
function apply(){var parts=q.value.toLowerCase().split(/\\s+/).filter(Boolean);var narrowed=parts.length>0||cat!==''||state!=='';var shown=0;rows.forEach(function(r){var t=(r.textContent+' '+r.getAttribute('data-role')).toLowerCase();var ok=parts.every(function(p){return t.indexOf(p)>=0})&&(!cat||r.getAttribute('data-cat')===cat)&&(!state||r.getAttribute('data-state')===state);r.hidden=!ok;if(ok)shown++});groups.forEach(function(g){var n=g.querySelectorAll('[data-agent]:not([hidden])').length;g.hidden=n===0;var s=g.querySelector('summary small');s.textContent=narrowed?n+' of '+s.getAttribute('data-total'):s.getAttribute('data-total');if(narrowed)g.open=n>0;else g.open=false});count.textContent=shown+(shown===1?' agent':' agents')+(narrowed?' match':'');none.hidden=shown>0;toggle.textContent='Expand all'}
q.addEventListener('input',apply);toggle.addEventListener('click',function(){var open=toggle.textContent==='Expand all';groups.forEach(function(g){if(!g.hidden)g.open=open});toggle.textContent=open?'Collapse all':'Expand all'})})();"""
