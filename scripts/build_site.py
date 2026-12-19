#!/usr/bin/env python3
"""Build the front site: hub, connector directory, contribute, videos, status, 404, registry, sitemap.

Every page wears the shared shell (header, tokens) and design language v2 from the pipelines checkout, so
the hub, the explorer, the use cases and every documentation site look like one product.
Pages a person or another builder authored as plain HTML (use cases, status) are wrapped
the same way. Standard library only. See SITE-FRONT-R004 and SITE-FRONT-R005.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import canopy_pages
import ecosystem_registry
import guide_plans
import guides
import site_numbers
import site_shader
import skills_reference
import status_split


def load_shell_lib(pipelines: Path):
    spec = importlib.util.spec_from_file_location(
        "site_shell", pipelines / "scripts" / "site_shell.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _e(value: str) -> str:
    return escape(str(value), quote=True)


AGENT_PAGE = "/use-cases/#agent/"
AGENT_JS = """(function(){var q=document.getElementById('aq');if(!q)return;var rows=[].slice.call(document.querySelectorAll('[data-agent]'));var groups=[].slice.call(document.querySelectorAll('[data-agent-group]'));var count=document.getElementById('acount');var none=document.getElementById('anone');q.addEventListener('input',function(){var parts=q.value.toLowerCase().split(/\\s+/).filter(Boolean);var shown=0;rows.forEach(function(r){var t=(r.textContent+' '+r.getAttribute('data-role')).toLowerCase();var ok=parts.every(function(p){return t.indexOf(p)>=0});r.hidden=!ok;if(ok)shown++});groups.forEach(function(g){g.hidden=!g.querySelector('[data-agent]:not([hidden])')});count.textContent=shown+(shown===1?' agent':' agents')+(parts.length?' match':'');none.hidden=shown>0})})();"""
AGENTS_NAV = {"id": "agents", "label": "Agents", "href": "/agents/"}


def with_agents_nav(shell: dict) -> dict:
    """The shared shell plus an Agents entry beside Use cases, in the header, the phone drawer and the footer.

    The shell itself is vended by the pipelines repository; this site adds its own
    page to the menu without editing that file. Applying it twice changes nothing (SITE-FRONT-R021).
    """
    out = dict(shell)
    nav = [dict(item) for item in shell["nav"]]
    if not any(item["id"] == AGENTS_NAV["id"] for item in nav):
        at = next((i for i, item in enumerate(nav) if item["id"] == "use-cases"), -1)
        nav.insert(at + 1, dict(AGENTS_NAV))
    out["nav"] = nav
    footer = [
        {**col, "links": [dict(link) for link in col["links"]]}
        for col in shell["footer"]
    ]
    for col in footer:
        if col["title"] == "Explore" and not any(
            link["href"] == AGENTS_NAV["href"] for link in col["links"]
        ):
            at = next(
                (
                    i
                    for i, link in enumerate(col["links"])
                    if link["href"] == "/use-cases/"
                ),
                len(col["links"]) - 1,
            )
            col["links"].insert(
                at + 1, {"label": AGENTS_NAV["label"], "href": AGENTS_NAV["href"]}
            )
    out["footer"] = footer
    return out


def load_agents(usecases: Path | None) -> list[dict]:
    """Every agent the use-case build lists, read from the file it writes from the agent pages' own data."""
    if not usecases:
        return []
    path = usecases / "agents-list.json"
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["agents"]


V2_FILES = ("tokens-v2.css", "shell-v2.css", "pages-v2.css", "motion.css", "motion.js")
MOTION_GATE = (
    "<script>try{if(!matchMedia('(prefers-reduced-motion: reduce)').matches){var d=document.documentElement;"
    "d.classList.add('mo');setTimeout(function(){if(!window.__moReady)d.classList.remove('mo')},4000)}}catch(e){}</script>"
)


def v2_head(*, pages: bool) -> str:
    """Design language v2 for the head, in the order that matters (SITE-FRONT-R040).

    The motion gate comes first so hidden states exist from the first paint; the tokens follow the pinned package
    tokens, then the shell, then (for hub pages) the page styles, then the motion styles and script.
    """
    links = [
        '<link rel="stylesheet" href="/assets/tokens-v2.css">',
        '<link rel="stylesheet" href="/assets/shell-v2.css">',
    ]
    if pages:
        links += [
            '<link rel="stylesheet" href="/assets/hub.css">',
            '<link rel="stylesheet" href="/assets/pages-v2.css">',
        ]
    links += [
        '<link rel="stylesheet" href="/assets/motion.css">',
        '<script src="/assets/motion.js" defer></script>',
    ]
    return MOTION_GATE + "".join(links)


class Site:
    """One build: the shell library, the registry document and the output directory."""

    def __init__(
        self,
        pipelines: Path,
        out: Path,
        registry: dict,
        base: str,
        numbers: dict | None = None,
    ) -> None:
        self.numbers = numbers
        self.lib = load_shell_lib(pipelines)
        self.shell = with_agents_nav(
            self.lib.load_shell(pipelines / "templates/mkdocs-theme/shell/shell.json")
        )
        self.out = out
        self.registry = registry
        self.base = base.rstrip("/")
        self.pages: list[str] = []

    # --- the shell -------------------------------------------------------------------------
    def wrap(
        self,
        body: str,
        *,
        title: str,
        section: str | None,
        description: str = "",
        canonical: str = "",
    ) -> str:
        """A complete document: head assets, shared header and the body; there is no footer (SITE-FRONT-R036)."""
        desc = (
            f'<meta name="description" content="{_e(description)}">'
            if description
            else ""
        )
        canon = f'<link rel="canonical" href="{_e(canonical)}">' if canonical else ""
        return (
            '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{_e(title)}</title>{desc}{canon}"
            '<link rel="icon" href="/assets/shell/icons/arbora.png" type="image/png">'
            f"{self.lib.head_assets()}{v2_head(pages=True)}</head>"
            f'<body class="sx-page">{self.lib.header_html(self.shell, section=section)}'
            f'<main class="hub" id="main">{body}</main></body></html>\n'
        )

    def wrap_existing(self, html: str, *, section: str | None) -> str:
        """Put a standalone page (use cases, status) under the shared shell; idempotent."""
        if "data-sx-header" in html:
            return html
        # a standalone page may carry its own placeholder bar until it joins the shared header
        html = re.sub(
            r"""<header class=["']uc-shell["'][^>]*>.*?</header>\s*""",
            "",
            html,
            count=1,
            flags=re.DOTALL,
        )
        head = self.lib.head_assets() + v2_head(pages=False)
        html = re.sub(r"</head>", head + "</head>", html, count=1, flags=re.IGNORECASE)
        html = re.sub(
            r"(<body[^>]*>)",
            lambda m: (
                m.group(1).replace("<body", "<body", 1)
                + self.lib.header_html(self.shell, section=section)
            ),
            html,
            count=1,
            flags=re.IGNORECASE,
        )
        return html

    def write(self, rel: str, text: str) -> None:
        path = self.out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if rel.endswith(("index.html", ".html")):
            self.pages.append(rel)

    # --- content ---------------------------------------------------------------------------
    def _local(self, url: str | None) -> str | None:
        """An absolute registry address as a root-relative one when it is on this origin."""
        if url and url.startswith(self.base):
            return url[len(self.base) :] or "/"
        return url

    def project_card(self, project: dict, *, compact: bool = False) -> str:
        page = self._local(project.get("page_url"))
        name = _e(project["name"])
        title = f'<a href="{_e(page)}" target="_self">{name}</a>' if page else name
        links = []
        if page:
            links.append(f'<a href="{_e(page)}" target="_self">Documentation</a>')
        links.append(f'<a href="{_e(project["repo_url"])}">Source</a>')
        if project.get("video_url"):
            links.append(f'<a href="{_e(project["video_url"])}">Video</a>')
        cls = " hub-card--compact" if compact else ""
        cls += f" hue-{_e(project['group'])} lift" if project.get("group") else " lift"
        return (
            f'<li class="hub-card{cls}"><img src="{_e(self._local(project["icon"]))}" alt="" width="48" height="48" loading="lazy">'
            f'<h3>{title}</h3><p>{_e(project["purpose"])}</p><div class="hub-links">{"".join(links)}</div></li>'
        )

    def canopy_tile(self) -> str:
        """The home tile for Canopy; its figures come from the one numbers document (SITE-FRONT-R060)."""
        if self.numbers is None:
            return "A zoomable map of the whole ecosystem and the state of every requirement."
        return _e(site_numbers.canopy_tile(self.numbers))

    def connector_scope(self) -> str:
        if self.numbers is None:
            return ""
        return f'<p class="hub-status">{_e(site_numbers.connector_line(self.numbers))} {_e(site_numbers.scope(self.numbers))}</p>'

    def home(self) -> str:
        reg = self.registry
        groups = []
        for group in reg["groups"]:
            items = [p for p in reg["projects"] if p["group"] == group["id"]]
            if items:
                spans = row_spans(len(items))
                cards = "".join(
                    self.project_card(p).replace("<li ", f'<li style="--span:{n}" ', 1)
                    for p, n in zip(items, spans, strict=True)
                )
                groups.append(
                    f'<div class="hub-group"><h3>{_e(group["title"])}</h3>'
                    f'<ul class="hub-cards" data-motion="stagger" style="--n:{len(items)}">{cards}</ul></div>'
                )
        domains: dict[str, dict] = {}
        for c in reg["connectors"]:
            d = domains.setdefault(
                c["domain"], {"title": c["domain_title"], "count": 0}
            )
            d["count"] += 1
        chips = "".join(
            f'<li><a class="hub-chip" href="/connectors/?domain={_e(k)}" target="_self">{_e(v["title"])} <small>{v["count"]}</small></a></li>'
            for k, v in sorted(domains.items(), key=lambda kv: -kv[1]["count"])
        )
        n = len(reg["connectors"])
        marks = "".join(
            f'<img src="/assets/shell/icons/{k}.png" alt="">'
            for k in (
                "arbora",
                "medulla",
                "scion-sdk",
                "meristem",
                "overstory",
                "axil",
                "tuig",
                "understory",
                "arbora-city",
            )
        )
        videos = [p for p in reg["projects"] + reg["connectors"] if p.get("video_url")]
        video_tile = (
            f'<a class="hub-tile lift" href="/videos/" target="_self"><h3>Videos</h3><p>{len(videos)} short films that show a project at work.</p></a>'
            if videos
            else ""
        )
        begin = "".join(
            f'<a class="hub-tile lift" href="{_e(x["url"])}" target="_self"><h3>{_e(x["title"])}</h3><p>{_e(x["who"])}</p></a>'
            for x in load_paths()["paths"]
        )
        return f"""
<div class="hero-fx" data-hero-fx aria-hidden="true"></div>
<script src="/assets/hero-fx.js" defer></script>
<div class="hub-top">
<section class="hub-hero" data-motion="stagger">
  <p class="hub-eyebrow"><span class="hub-dot" aria-hidden="true"></span>Arbora ecosystem</p>
  <h1>Agents that work with the systems you already run.</h1>
  <p class="hub-lede">Arbora is an open platform for building AI agents and connecting them to your tools. Every request is checked before it runs, and everything an agent does is kept as knowledge you can search and explain.</p>
  <div class="hub-actions">
    <a class="btn-primary press sheen" href="/use/" target="_self">Use Arbora</a>
    <a class="btn-warm press sheen" href="/build/" target="_self">Build with Arbora</a>
    <a class="btn-quiet press" href="/connectors/" target="_self">Browse {n} connectors</a>
    <a class="btn-quiet press" href="/use-cases/" target="_self">See use cases</a>
  </div>
  <dl class="hub-kpis">
    <div><dt>Connectors</dt><dd><span class="hub-count" data-motion="count" data-to="{n}">{n}</span></dd></div>
    <div><dt>Projects</dt><dd><span class="hub-count" data-motion="count" data-to="{len(reg["projects"])}">{len(reg["projects"])}</span></dd></div>
    <div><dt>Domains</dt><dd><span class="hub-count" data-motion="count" data-to="{len(domains)}">{len(domains)}</span></dd></div>
  </dl>
</section>
<div class="hub-marks" aria-hidden="true" data-motion="stagger">{marks}</div>
</div>
<section class="hub-section" id="begin">
  <h2>Where to begin</h2>
  <div class="hub-begin" data-motion="stagger">{begin}</div>
  <p class="hub-lede">Changing something? The <a href="/contribute/#owner" target="_self">ownership table on the contribute page</a> names the repository that owns each kind of change: the web interface (overstory), the query language and storage engine (medulla), a connector (its own repository).</p>
</section>
<section class="hub-section" id="projects">
  <h2>The projects</h2>
  <p class="hub-lede">Arbora is the one door in front of everything. Medulla remembers, Meristem runs a task, and the Scion SDK connects the outside world. You work through the interface that suits you.</p>
  {"".join(groups)}
</section>
<section class="hub-section" id="connectors">
  <h2>{n} connectors, one for each system</h2>
  <p class="hub-lede">A connector lets agents read from and act on one external system, such as a media server, a ticket queue or a database. Each has its own documentation.</p>
  <ul class="hub-chips" data-motion="stagger">{chips}</ul>
  <a class="btn-quiet press" href="/connectors/" target="_self">Open the connector directory</a>
</section>
<section class="hub-section" id="explore">
  <h2>Look closer</h2>
  <div class="hub-explore" data-motion="stagger">
    <a class="hub-tile lift" href="/use/" target="_self"><h3>Use Arbora</h3><p>Connect your assistant once, ask in plain words, approve what changes.</p></a>
    <a class="hub-tile lift" href="/build/" target="_self"><h3>Build with Arbora</h3><p>Connect a new system, create an agent or a skill, or change the platform.</p></a>
    <a class="hub-tile lift" href="/use-cases/" target="_self"><h3>Use cases</h3><p>Real jobs, and which projects and connectors do each part.</p></a>
    <a class="hub-tile lift" href="/architecture/" target="_self"><h3>Canopy</h3><p>{self.canopy_tile()}</p></a>
    <a class="hub-tile lift" href="/status/" target="_self"><h3>Delivery status</h3><p>What each project has delivered and what is still open.</p></a>
    {video_tile}
  </div>
</section>
<section class="hub-section" id="contribute">
  <h2>Take part</h2>
  <p class="hub-lede">Every change starts as a written requirement in the project that owns it. Pick an open one and follow the path from idea to release.</p>
  <a class="btn-quiet" href="/contribute/" target="_self">How to contribute</a>
</section>
"""

    def connectors(self) -> str:
        reg = self.registry
        cards = []
        for c in reg["connectors"]:
            page = self._local(c["page_url"]) or c["repo_url"]
            cards.append(
                f'<li data-domain="{_e(c["domain"])}" data-text="{_e((c["name"] + " " + c["repo"] + " " + c["purpose"] + " " + c["domain_title"] + " " + " ".join(c["questions"])).lower())}">'
                f'<a href="{_e(page)}" target="_self">{_e(c["name"])}</a>: {_e(c["purpose"])}</li>'
            )
        domains: dict[str, dict] = {}
        for c in reg["connectors"]:
            d = domains.setdefault(
                c["domain"], {"title": c["domain_title"], "count": 0}
            )
            d["count"] += 1
        chips = "".join(
            f'<li><button class="hub-chip" type="button" data-domain-filter="{_e(k)}" aria-pressed="false">{_e(v["title"])} <small>{v["count"]}</small></button></li>'
            for k, v in sorted(domains.items(), key=lambda kv: -kv[1]["count"])
        )
        for key, info in domains.items():
            items = "".join(
                f'<li><a href="{_e(self._local(c["page_url"]) or c["repo_url"])}" target="_self">{_e(c["name"])}</a>: {_e(c["purpose"])}</li>'
                for c in reg["connectors"]
                if c["domain"] == key
            )
            self.write(
                f"connectors/{key}/index.html",
                self.wrap(
                    f'<div class="hub-page-head"><p class="hub-eyebrow"><a href="/connectors/" target="_self">Connectors</a></p>'
                    f"<h1>{_e(info['title'])} connectors</h1></div>"
                    f'<section class="hub-section"><ul class="hub-plain hub-plain--col">{items}</ul></section>',
                    title=f"{info['title']} connectors | Arbora ecosystem",
                    section="connectors",
                    description=f"The {info['title']} connectors.",
                ),
            )
        by_domain = "".join(
            f'<li><a href="/connectors/{_e(k)}/" target="_self">{_e(v["title"])}</a> <small>{v["count"]}</small></li>'
            for k, v in sorted(domains.items(), key=lambda kv: -kv[1]["count"])
        )
        return f"""
<div class="hub-page-head">
  <h1>Connectors</h1>
  <p class="hub-lede">Each connector links agents to one external system. Search by name or by what it does, or narrow by domain. Yours is missing? <a href="/build/#connector" target="_self">Build it in one go.</a></p>
</div>
<section class="hub-section" style="padding-top:12px">
  <h2>By domain</h2>
  <ul class="hub-plain" id="by-domain">{by_domain}</ul>
  <label class="sx-visually-hidden" for="cq">Search connectors</label>
  <input class="hub-search" id="cq" type="search" placeholder="Search {len(reg["connectors"])} connectors" autocomplete="off">
  <ul class="hub-chips" id="domains" data-motion="stagger">{chips}</ul>
  <p class="hub-status" id="count" role="status" aria-live="polite">{len(reg["connectors"])} connectors</p>
  {self.connector_scope()}
  <ul class="hub-plain hub-plain--col" id="list">{"".join(cards)}</ul>
  <p class="hub-empty" id="none" hidden>No connector matches. Try a shorter search or clear the domain.</p>
</section>
<script>{CONNECTOR_JS}</script>
"""

    def agents(self, agents: list[dict]) -> str:
        """The agents index: every agent page, grouped by the project that serves it, readable without a script."""
        head = (
            '<div class="hub-page-head"><h1>Agents</h1>'
            '<p class="hub-lede">Every agent the connectors and Arbora serve. Each is a written prompt: open one to read what it is told, what needs a person\'s approval, and the use cases it takes part in. Search matches the purpose of each agent too.</p></div>'
        )
        if not agents:
            return (
                head
                + '<section class="hub-section"><p class="hub-empty">The list of agents is generated with the use cases. This local build did not generate it.</p></section>'
            )
        groups: dict[str, list[dict]] = {}
        for agent in agents:
            groups.setdefault(agent["ownerName"], []).append(agent)
        order = sorted(groups, key=lambda k: (not groups[k][0]["builtin"], k.lower()))
        sections = []
        for owner in order:
            items = "".join(
                f'<li class="hub-agent" data-agent data-role="{_e(agent["role_line"])}">'
                f'<a class="hub-agent__name" href="{_e(AGENT_PAGE + agent["id"])}" target="_self" title="{_e(agent["role_line"])}">{_e(agent["name"])}</a>'
                f'<span class="hub-agent__state">{"Released" if agent["avail"] == "works_today" else "Not yet released"}</span></li>'
                for agent in sorted(groups[owner], key=lambda a: a["name"].lower())
            )
            sections.append(
                f'<section class="hub-agent-group" data-agent-group><h2>{_e(owner)} <small>{len(groups[owner])}</small></h2>'
                f'<ul class="hub-agents">{items}</ul></section>'
            )
        return (
            head + '<section class="hub-section">'
            '<label class="sx-visually-hidden" for="aq">Search agents</label>'
            f'<input class="hub-search" id="aq" type="search" placeholder="Search {len(agents)} agents" autocomplete="off">'
            f'<p class="hub-status" id="acount" role="status" aria-live="polite">{len(agents)} agents</p>'
            f"{''.join(sections)}"
            '<p class="hub-empty" id="anone" hidden>No agent matches. Try a shorter search.</p></section>'
            f"<script>{AGENT_JS}</script>"
        )

    def videos(self) -> str:
        reg = self.registry
        items = [p for p in reg["projects"] + reg["connectors"] if p.get("video_url")]
        if items:
            cards = "".join(self.project_card(p, compact=True) for p in items)
            body = f'<ul class="hub-cards" data-motion="stagger">{cards}</ul>'
        else:
            body = '<p class="hub-empty">No video is published yet. When a project publishes one, it appears here and on that project\'s page.</p>'
        return f'<div class="hub-page-head"><h1>Videos</h1><p class="hub-lede">Short films that show a project at work.</p></div><section class="hub-section">{body}</section>'

    def contribute(self) -> str:
        fragment = (ROOT / "site/content/contribute.html").read_text(encoding="utf-8")
        return f'<div class="hub-page-head"><h1>Develop and contribute</h1></div>{path_box("develop")}{fragment}'

    def content_page(self, name: str, title: str, path_id: str) -> str:
        fragment = (ROOT / f"site/content/{name}.html").read_text(encoding="utf-8")
        return f'<div class="hub-page-head"><h1>{_e(title)}</h1></div>{path_box(path_id)}{fragment}'

    def start(self) -> str:
        cards = "".join(
            f'<a class="hub-tile lift" href="{_e(p["url"])}" target="_self"><h3>{_e(p["title"])}</h3>'
            f"<p><strong>For:</strong> {_e(p['who'])}</p><p><strong>First step:</strong> {_e(p['first'])}</p></a>"
            for p in load_paths()["paths"]
        )
        return (
            '<div class="hub-page-head"><h1>Start here</h1><p class="hub-lede">Four paths. Pick the one that matches what you want to do.</p></div>'
            f'<section class="hub-section"><div class="hub-begin">{cards}</div></section>'
        )

    def skills(self, source: Path | None, *, offline: bool) -> str:
        """The skills index, generated from checkouts; each project's list is written beside it."""
        if source and source.is_dir():
            groups = skills_reference.collect(source, self.shell["projects"])
            if groups:
                for group in groups:
                    self.write(
                        f"skills/{group['slug']}/index.html",
                        self.wrap(
                            skills_reference.render_project(group),
                            title=f"{group['name']} skills | Arbora ecosystem",
                            section=None,
                            description=f"The skills {group['name']} ships.",
                        ),
                    )
                return skills_reference.render(groups)
        if not offline:
            raise SystemExit(
                "SITE_BUILD_FAILED: no skill checkouts to read; pass --skills-src"
            )
        return (
            '<div class="hub-page-head"><h1>Skills</h1><p class="hub-lede">The published site reads this list from the '
            "repositories on every build. This local build had no checkouts to read.</p></div>"
        )

    def not_found(self) -> str:
        return (
            '<div class="hub-page-head"><h1>That page is not here</h1>'
            '<p class="hub-lede">The address may be old or mistyped. These places will get you back on track.</p></div>'
            '<section class="hub-section"><div class="hub-actions">'
            '<a class="btn-primary" href="/" target="_self">Home</a>'
            '<a class="btn-quiet" href="/connectors/" target="_self">Connectors</a>'
            '<a class="btn-quiet" href="/use-cases/" target="_self">Use cases</a>'
            '<a class="btn-quiet" href="/architecture/" target="_self">Canopy</a></div></section>'
        )


CONNECTOR_JS = """
(function(){
  var q=document.getElementById('cq'),list=document.getElementById('list'),cnt=document.getElementById('count'),none=document.getElementById('none');
  var items=[].slice.call(list.children),chips=[].slice.call(document.querySelectorAll('[data-domain-filter]'));
  var dom='';
  function apply(){
    var t=q.value.trim().toLowerCase(),n=0;
    items.forEach(function(li){
      var ok=(!dom||li.dataset.domain===dom)&&(!t||li.dataset.text.indexOf(t)>-1);
      li.hidden=!ok; if(ok)n++;
    });
    cnt.textContent=n+(n===1?' connector':' connectors');
    none.hidden=n>0;
    chips.forEach(function(c){c.setAttribute('aria-pressed',String(c.dataset.domainFilter===dom));});
    var p=new URLSearchParams(); if(t)p.set('q',t); if(dom)p.set('domain',dom);
    history.replaceState(null,'',location.pathname+(p.toString()?'?'+p:''));
  }
  chips.forEach(function(c){c.addEventListener('click',function(){dom=dom===c.dataset.domainFilter?'':c.dataset.domainFilter;apply();});});
  q.addEventListener('input',apply);
  var s=new URLSearchParams(location.search); q.value=s.get('q')||''; dom=s.get('domain')||''; apply();
})();
"""


def load_recordings(directory: Path, required: bool) -> dict[str, dict]:
    """The recordings of the guides, by guide. A guide without one shows no output; publishing refuses that."""
    found = {}
    for guide in ("use", "build"):
        path = directory / f"{guide}.json"
        if path.is_file():
            found[guide] = json.loads(path.read_text(encoding="utf-8"))
    missing = [g for g in ("use", "build") if g not in found]
    if required and missing:
        raise SystemExit(
            f"SITE_BUILD_FAILED: no recording of the {', '.join(missing)} guide in {directory}"
        )
    if required and len(found.get("use", {}).get("turns", [])) < len(
        guide_plans.USE_TURNS
    ):
        raise SystemExit(
            "SITE_BUILD_FAILED: the Use guide recording lacks a turn of the plan"
        )
    return found


def load_paths() -> dict:
    return json.loads((ROOT / "site/data/paths.json").read_text(encoding="utf-8"))


def insert_after_head(page: str, box: str) -> str:
    """Put a block after the page's first heading block, so the page still opens with its own title."""
    marker = "</div>"
    i = page.index(marker) + len(marker)
    return page[:i] + box + page[i:]


def path_box(path_id: str) -> str:
    """Who a path is for, its first step and where it leads, shown first on the path's page."""
    p = next(x for x in load_paths()["paths"] if x["id"] == path_id)
    leads = "".join(
        f'<li><a href="{_e(u)}">{_e(label)}</a></li>' for label, u in p["leads"]
    )
    return (
        f'<section class="hub-section path-box" id="path-{_e(path_id)}" data-motion="reveal"><dl>'
        f"<div><dt>Who this is for</dt><dd>{_e(p['who'])}</dd></div>"
        f"<div><dt>First step</dt><dd>{_e(p['first'])}</dd></div></dl>"
        f"<div><p><strong>Where it leads</strong></p><ul>{leads}</ul></div></section>"
    )


def agent_files(base: str) -> tuple[str, str]:
    """The machine-readable routes (agent-index.json) and the llms.txt that opens with them."""
    data = load_paths()
    index = {
        "site": base + "/",
        "paths": [
            {
                "id": p["id"],
                "title": p["title"],
                "url": base + p["url"],
                "for": p["who"],
                "first_step": p["first"],
            }
            for p in data["paths"]
        ],
        "questions": [
            {"question": q["q"], "go_to": base + q["url"]} for q in data["questions"]
        ],
        "registry": base + "/ecosystem.json",
        "canopy": [
            {"id": v["id"], "url": base + v["href"], "answers": v["question"]}
            for v in canopy_pages.views()
        ],
        "numbers": base + "/architecture/export/numbers.json",
    }
    lines = [
        "# Knuckles-Team ecosystem: start here.",
        f"Site: {base}/",
        "",
        "Paths (pick one):",
    ]
    lines += [
        f"- {p['title']}: {base}{p['url']}  For: {p['who']}" for p in data["paths"]
    ]
    lines += ["", "Question -> page (one link each):"]
    lines += [f"- {q['q']} {base}{q['url']}" for q in data["questions"]]
    lines += ["", f"Machine-readable form of this list: {base}/agent-index.json", ""]
    return json.dumps(index, indent=1) + "\n", "\n".join(lines) + "\n"


def row_spans(count: int) -> list[int]:
    """How many of twelve columns each card spans so that every row is full: rows of at most four, the longer rows last."""
    rows = -(-count // 4)
    base, extra = divmod(count, rows)
    sizes = [base] * (rows - extra) + [base + 1] * extra
    return [12 // size for size in sizes for _ in range(size)]


def build(
    pipelines: Path,
    out: Path,
    *,
    base: str,
    offline: bool,
    status: Path | None,
    usecases: Path | None,
    videos: Path | None,
    probe: bool = False,
    skills_src: Path | None = None,
    recordings: Path | None = None,
    require_recordings: bool = False,
    canopy: Path | None = None,
) -> Site:
    recs = load_recordings(
        recordings or ROOT / "site/data/recordings", require_recordings
    )
    explorer = pipelines / "scripts/architecture_explorer"
    shell = ecosystem_registry.load_json(
        pipelines / "templates/mkdocs-theme/shell/shell.json"
    )
    registry = ecosystem_registry.build_registry(
        shell,
        ecosystem_registry.load_json(explorer / "registry.json"),
        ecosystem_registry.load_json(explorer / "model.json"),
        descriptions={} if offline else ecosystem_registry.fetch_descriptions(),
        copy=ecosystem_registry.load_copy(),
        videos=ecosystem_registry.load_json(videos) if videos else None,
        origin=base.rstrip("/"),
    )
    problems = ecosystem_registry.validate(registry)
    if probe:
        failures, dropped = ecosystem_registry.probe_links(registry)
        problems += failures
        for line in dropped:
            print(
                f"registry: {line}; the entry links its repository only",
                file=sys.stderr,
            )
    if problems:
        raise SystemExit("ecosystem.json is not sound:\n" + "\n".join(problems))
    numbers = site_numbers.load(canopy)
    try:
        site_numbers.check(numbers, registry)
    except site_numbers.NumbersDisagree as exc:
        raise SystemExit(str(exc)) from exc
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    site = Site(pipelines, out, registry, base, numbers)
    # shell assets (css, js, icons) and the tokens the whole origin shares
    from importlib import import_module  # noqa: F401

    tokens = _tokens(pipelines)
    site.lib.copy_assets(out / "assets" / "shell", tokens_css=tokens)
    for name in ("hub.css", "hero-fx.js", *V2_FILES):
        shutil.copy(ROOT / "site/assets" / name, out / "assets" / name)
    vendored = _shader()
    if vendored:
        site_shader.write(vendored, out / "assets/vendor/paper-shaders")
    site.write(
        "index.html",
        site.wrap(
            site.home(),
            title="Arbora ecosystem",
            section=None,
            description="An open platform for building AI agents and connecting them to the systems you already run.",
            canonical=f"{site.base}/",
        ),
    )
    site.write(
        "connectors/index.html",
        site.wrap(
            site.connectors(),
            title="Connectors | Arbora ecosystem",
            section="connectors",
            description="Every connector, with a search and a domain filter.",
        ),
    )
    site.write(
        "start/index.html",
        site.wrap(
            site.start(),
            title="Start here | Arbora ecosystem",
            section=None,
            description="Four paths: use, run, develop, publish.",
        ),
    )
    for name, title, pid in (
        ("run", "Run a production instance", "run"),
        ("release", "Publish a release", "release"),
    ):
        site.write(
            f"{name}/index.html",
            site.wrap(
                site.content_page(name, title, pid),
                title=f"{title} | Arbora ecosystem",
                section=None,
            ),
        )
    site.write(
        "contribute/index.html",
        site.wrap(
            site.contribute(), title="Contribute | Arbora ecosystem", section=None
        ),
    )
    for rel, body, title, section, text in (
        (
            "use/index.html",
            insert_after_head(guides.use_page(recs.get("use")), path_box("use")),
            "Use Arbora | Arbora ecosystem",
            "use",
            "Connect your assistant once, ask in plain words, approve what changes.",
        ),
        (
            "build/index.html",
            guides.build_page(recs.get("build")),
            "Build with Arbora | Arbora ecosystem",
            "build",
            "Connect a system, create an agent or a skill, or change the platform.",
        ),
    ):
        site.write(rel, site.wrap(body, title=title, section=section, description=text))
    site.write(
        "skills/index.html",
        site.wrap(
            site.skills(skills_src, offline=offline),
            title="Skills | Arbora ecosystem",
            section=None,
            description="Every skill each project ships, searchable.",
        ),
    )
    site.write(
        "videos/index.html",
        site.wrap(site.videos(), title="Videos | Arbora ecosystem", section="videos"),
    )
    site.write(
        "404.html",
        site.wrap(
            site.not_found(), title="Page not found | Arbora ecosystem", section=None
        ),
    )
    if status and status.is_file():
        for rel, page in status_split.split(
            status.read_text(encoding="utf-8"), numbers
        ).items():
            site.write(rel, site.wrap_existing(page, section=None))
    else:
        site.write(
            "status/index.html",
            site.wrap(
                '<div class="hub-page-head"><h1>Delivery status</h1><p class="hub-lede">The published site computes this report from each project\'s default branch on every build. This local build did not generate it.</p></div>',
                title="Delivery status | Arbora ecosystem",
                section=None,
            ),
        )
    for source, target, section in ((usecases, "use-cases", "use-cases"),):
        if source and source.is_dir():
            for path in sorted(source.rglob("*")):
                if path.is_file():
                    rel = f"{target}/{path.relative_to(source).as_posix()}"
                    if path.suffix == ".html":
                        site.write(
                            rel,
                            site.wrap_existing(
                                path.read_text(encoding="utf-8"), section=section
                            ),
                        )
                    else:
                        (out / rel).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy(path, out / rel)
    site.write(
        "agents/index.html",
        site.wrap(
            site.agents(load_agents(usecases)),
            title="Agents | Arbora ecosystem",
            section="agents",
            description="Every agent the connectors and Arbora serve, with its prompt and the use cases it takes part in.",
            canonical=f"{site.base}/agents/",
        ),
    )
    if canopy is not None:
        shutil.copytree(canopy, out / "architecture", dirs_exist_ok=True)
        index = out / "architecture/index.html"
        index.write_text(
            canopy_pages.inject_bar(index.read_text(encoding="utf-8")), encoding="utf-8"
        )
        for asset in ("canopy-views.css", "canopy-program.js"):
            shutil.copy(ROOT / "site/assets" / asset, out / "assets" / asset)
        try:
            canopy_pages.write_all(site, out / "architecture", numbers)
        except canopy_pages.CanopyViewRefused as exc:
            raise SystemExit(str(exc)) from exc
    (out / "ecosystem.json").write_text(
        json.dumps(registry, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out / ".nojekyll").write_text("", encoding="utf-8")
    index_json, llms_head = agent_files(site.base)
    (out / "agent-index.json").write_text(index_json, encoding="utf-8")
    llms = ROOT / "site/llms.txt"
    tail = llms.read_text(encoding="utf-8") if llms.is_file() else ""
    (out / "llms.txt").write_text(
        llms_head + "\nReference\n---------\n" + tail, encoding="utf-8"
    )
    urls = [
        f"{site.base}/" + p.removesuffix("index.html")
        for p in site.pages
        if p.endswith("index.html") and p != "index.html"
    ]
    urls = [f"{site.base}/"] + sorted(urls)
    sitemap = "".join(f"<url><loc>{_e(u)}</loc></url>" for u in urls)
    (out / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sitemap}</urlset>\n',
        encoding="utf-8",
    )
    (out / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {site.base}/sitemap.xml\n", encoding="utf-8"
    )
    return site


def _shader() -> dict[str, bytes]:
    """The pinned hero effect, verified; an unreachable registry leaves the hero on its static gradient."""
    try:
        return site_shader.vendor_files()
    except (
        site_shader.site_tokens.TokenError,
        OSError,
        ValueError,
    ) as error:  # the page works without the effect
        print(f"site: the hero effect was not vendored ({error})", file=sys.stderr)
        return {}


def _tokens(pipelines: Path) -> str:
    sys.path.insert(0, str(pipelines))
    from scripts.pages_tokens import token_css

    css = token_css()
    return css.replace(
        ':root[data-theme="dark"]{',
        ':root[data-theme="dark"],[data-md-color-scheme="slate"]{',
        1,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pipelines", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "build/site")
    parser.add_argument("--base-url", default=ecosystem_registry.ORIGIN)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument(
        "--skills-src",
        type=Path,
        help="a directory with one checkout per project, read for the skills reference",
    )
    parser.add_argument(
        "--status", type=Path, help="a generated status page to publish at /status/"
    )
    parser.add_argument(
        "--use-cases",
        type=Path,
        help="the use-case site directory to publish at /use-cases/",
    )
    parser.add_argument(
        "--videos", type=Path, help="JSON map of published video addresses"
    )
    parser.add_argument(
        "--recordings", type=Path, help="a directory with use.json and build.json"
    )
    parser.add_argument(
        "--require-recordings",
        action="store_true",
        help="fail the build when a guide has no complete recording (publishing uses this)",
    )
    parser.add_argument(
        "--canopy",
        type=Path,
        help="a built Canopy directory to publish at /architecture/, with its views and the one numbers document",
    )
    parser.add_argument(
        "--probe",
        action="store_true",
        help="fail the build when a registry address does not answer",
    )
    args = parser.parse_args(argv)
    site = build(
        args.pipelines,
        args.out,
        base=args.base_url,
        offline=args.offline,
        status=args.status,
        usecases=args.use_cases,
        videos=args.videos,
        probe=args.probe,
        skills_src=args.skills_src,
        recordings=args.recordings,
        require_recordings=args.require_recordings,
        canopy=args.canopy,
    )
    print(f"site: {len(site.pages)} pages written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
