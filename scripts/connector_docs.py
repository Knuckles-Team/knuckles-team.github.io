"""Render a connector's released documentation into its hub page (SITE-FRONT-R044).

The connector page at ``/connectors/<id>/`` is the connector's documentation page. This module reads the README and
the ``docs/`` tree of the connector's released tree and returns one navigable block: a contents list and one section
for each page. A connector with no released tree has no block.

The section id of a page is ``doc-<slug>``: the path without ``.md`` and without a trailing ``index``, joined by
hyphens. The pipelines repository writes a redirect page to the same ids (``connector/redirects.py``).
"""

from __future__ import annotations

import html
import io
import json
import os
import posixpath
import re
import shutil
import subprocess
import tarfile
import time
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath

try:  # the Pages job installs it; a local build without it shows no documentation block
    import markdown
except ImportError:  # pragma: no cover - environment dependent
    markdown = None

OWNER = "Knuckles-Team"
MAX_BYTES = 12 * 1024 * 1024
NAV_LINE = re.compile(r"^\s*-\s+(?:[^:]+:\s*)?([\w./ -]+\.md)\s*$", re.MULTILINE)
PAIRED = re.compile(
    r"<\s*(script|style|iframe|object|embed|form)\b.*?</\s*\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
STRAY = re.compile(
    r"</?\s*(?:script|style|iframe|object|embed|form|link|meta)\b[^>]*>", re.IGNORECASE
)
HANDLER = re.compile(r"""\s+on\w+\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""", re.IGNORECASE)
SCRIPT_URL = re.compile(
    r"""(href|src)\s*=\s*(["'])\s*(?:javascript|data):[^"']*\2""", re.IGNORECASE
)


INDEXED = Path(__file__).resolve().parents[1] / "site/data/indexed-packages.json"


def _source(connector: str, extras: str = "") -> str:
    return f'"{connector}{extras} @ git+https://github.com/Knuckles-Team/{connector}"'


def _indexed(connector: str) -> bool:
    return connector in json.loads(INDEXED.read_text(encoding="utf-8"))["packages"]


def install_command(connector: str) -> str:
    """The package index only for a name that is a release of ours; the repository for every other connector."""
    return f"pip install {connector if _indexed(connector) else _source(connector)}"


def own_source(text: str, repo: str) -> str:
    """A repository's own documentation, with its install commands naming the repository until it is published.

    An older release can still name the package index although the name there is not ours.
    """
    if _indexed(repo):
        return text
    command = re.compile(
        rf"""((?:pip|uv tool) install |--from[ ",]+)["']?{re.escape(repo)}(\[[\w,-]+\])?["']?(?=[\s`|,<]|$)(?! @)"""
    )
    return command.sub(
        lambda m: m.group(1).rstrip('"') + _source(repo, m.group(2) or ""), text
    )


def slug(relative: str) -> str:
    """The section id suffix of a documentation page (matches ``pipelines_hooks.connector.redirects.doc_slug``)."""
    parts = PurePosixPath(relative).with_suffix("").parts
    if parts and parts[-1] == "index":
        parts = parts[:-1]
    return "-".join(parts).lower().replace("_", "-").replace(" ", "-") or "home"


def latest_tag(repo: str, token: str | None) -> str | None:
    """The newest release tag of ``repo`` (a ``v`` tag), or ``None`` when it has none or the network is not there."""
    request = urllib.request.Request(
        f"https://api.github.com/repos/{OWNER}/{repo}/tags?per_page=30",
        headers={
            "Accept": "application/vnd.github+json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            tags = [t["name"] for t in json.load(response)]
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError):
        return None
    return next((t for t in tags if re.fullmatch(r"v\d+(\.\d+)*", t)), None)


def fetch(repo: str, tag: str | None, token: str | None, dest: Path) -> Path | None:
    """Download the tree of ``repo`` at ``tag`` (the default branch when ``tag`` is empty) and keep its README, ``docs/`` and ``mkdocs.yml``.

    Returns the directory, or ``None`` when the release or the network is not there.
    """
    request = urllib.request.Request(
        f"https://api.github.com/repos/{OWNER}/{repo}/tarball/{tag or ''}".rstrip("/"),
        headers={
            "Accept": "application/vnd.github+json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
    )
    data = b""
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read(MAX_BYTES + 1)
            break
        except urllib.error.HTTPError as error:
            if error.code in {403, 404}:
                return None
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(2 * (attempt + 1))
    else:
        return None
    if len(data) > MAX_BYTES:
        return None
    root = dest / repo
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for member in tar.getmembers():
            name = PurePosixPath(member.name)
            rel = PurePosixPath(*name.parts[1:])
            keep = (
                rel.name in {"README.md", "mkdocs.yml"}
                and len(rel.parts) == 1
                or (rel.parts[:1] == ("docs",) and rel.suffix == ".md")
            )
            if not member.isfile() or not keep or ".." in rel.parts:
                continue
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            handle = tar.extractfile(member)
            if handle is not None:
                target.write_bytes(handle.read())
    return root if root.is_dir() else None


def docs_name(root: Path) -> str:
    """The documentation folder of a tree: ``docs``, or ``pages`` for a repository that keeps its pages there."""
    return (
        "docs" if (root / "docs").is_dir() or not (root / "pages").is_dir() else "pages"
    )


def fetch_git(repo: str, tag: str | None, dest: Path) -> Path | None:
    """Fetch only the README, ``mkdocs.yml`` and the Markdown under ``docs/`` and ``pages/`` of a large repository.

    A partial, sparse, shallow clone moves a few megabytes where a tarball of the whole tree can move hundreds.
    Returns the directory, or ``None`` when the release or the network is not there.
    """
    root = dest / repo
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    url = f"https://github.com/{OWNER}/{repo}.git"
    branch = ["--branch", tag] if tag else []
    steps = [
        [
            "git",
            "clone",
            "-q",
            "--depth",
            "1",
            "--filter=blob:none",
            "--no-checkout",
            *branch,
            url,
            str(root),
        ],
        [
            "git",
            "-C",
            str(root),
            "sparse-checkout",
            "set",
            "--no-cone",
            "/README.md",
            "/mkdocs.yml",
            "/docs/**/*.md",
            "/pages/**/*.md",
        ],
        ["git", "-C", str(root), "checkout", "-q"],
    ]
    for step in steps:
        for attempt in range(3):
            done = subprocess.run(
                step, env=env, capture_output=True, timeout=300, check=False
            )
            if done.returncode == 0:
                break
            time.sleep(2 * (attempt + 1))
        else:
            shutil.rmtree(root, ignore_errors=True)
            return None
    return root


def order(root: Path) -> list[str]:
    """Documentation pages of ``root`` as paths under its documentation folder: the ``nav`` order first, then the rest alphabetically."""
    docs = root / docs_name(root)
    found = (
        sorted(p.relative_to(docs).as_posix() for p in docs.rglob("*.md"))
        if docs.is_dir()
        else []
    )
    config = root / "mkdocs.yml"
    listed: list[str] = []
    if config.is_file():
        text = config.read_text(encoding="utf-8", errors="replace")
        block = text.split("\nnav:", 1)[1] if "\nnav:" in text else ""
        block = re.split(r"\n[A-Za-z_]", block, maxsplit=1)[0]
        listed = [m.strip() for m in NAV_LINE.findall(block) if m.strip() in found]
    ordered = list(
        dict.fromkeys(listed + (["index.md"] if "index.md" in found else []) + found)
    )
    return ordered


def clean(fragment: str) -> str:
    """Drop what a connector's Markdown must not bring into the hub page: scripts, styles, frames and handlers."""
    fragment = STRAY.sub("", PAIRED.sub("", fragment))
    fragment = HANDLER.sub("", fragment)
    return SCRIPT_URL.sub(r"\1=\2#\2", fragment)


def _assets(fragment: str, base: str, repo: str) -> str:
    """A picture the page names relative to its own file is read from the repository, not from this site."""

    def rewrite(match: re.Match) -> str:
        quote, src = match.group(1), match.group(2)
        if src.startswith(("http:", "https:", "data:", "/", "#", "mailto:")):
            return match.group(0)
        path = posixpath.normpath(posixpath.join(base, src.split("#")[0].split("?")[0]))
        if path.startswith(".."):
            return match.group(0)
        return f"src={quote}https://raw.githubusercontent.com/{OWNER}/{repo}/HEAD/{path}{quote}"

    return re.sub(r"""\bsrc=(["'])([^"']*)\1""", rewrite, fragment)


def _links(fragment: str, here: str, pages: set[str]) -> str:
    """Point a link to another documentation page at that page's section, and open other sites in a new tab."""

    def rewrite(match: re.Match) -> str:
        href = match.group(1)
        if href.startswith(("http://", "https://")):
            return f'href="{href}" target="_blank" rel="noopener noreferrer"'
        if href.startswith(("#", "mailto:")):
            return match.group(0)
        path, _, _anchor = href.partition("#")
        target = (PurePosixPath(here).parent / path).as_posix()
        target = (
            target[5:] if here == "README.md" and target.startswith("docs/") else target
        )
        norm = str(PurePosixPath(*[p for p in target.split("/") if p not in ("", ".")]))
        if norm in pages:
            return f'href="#doc-{slug(norm)}"'
        return 'href="#documentation"'

    return re.sub(r'href="([^"]*)"', rewrite, fragment)


ORIGIN = "https://knuckles-team.github.io"
HUB_ROUTES = {
    "connectors",
    "agents",
    "architecture",
    "use",
    "build",
    "status",
    "contribute",
    "use-cases",
    "videos",
    "projects",
}
ANCHOR = re.compile(r'<a href="([^"]*)"([^>]*)>(.*?)</a>', re.DOTALL)


def _own_site(
    fragment: str, connectors: set[str], projects: set[str] | None = None
) -> str:
    """Links to this site's old connector and project sites go to the hub page. A link to a page that no longer exists is text."""

    def rewrite(match: re.Match) -> str:
        href, _rest, label = match.groups()
        if not href.startswith(ORIGIN):
            return match.group(0)
        parts = [p for p in href[len(ORIGIN) :].split("#")[0].split("/") if p]
        if not parts or parts[0] in HUB_ROUTES:
            return f'<a href="{href[len(ORIGIN) :] or "/"}">{label}</a>'
        if parts[0] in connectors:
            return f'<a href="/connectors/{parts[0]}/">{label}</a>'
        if parts[0] in (projects or set()):
            return f'<a href="/projects/{parts[0]}/">{label}</a>'
        return label

    return ANCHOR.sub(rewrite, fragment)


def _anchors(body: str, ident: str) -> str:
    """An in-page link whose heading the renderer numbered differently points at the top of its own section."""
    ids = set(re.findall(r'id="([^"]+)"', body))
    return re.sub(
        r'href="#(doc-[^"]+)"',
        lambda m: (
            m.group(0)
            if m.group(1) in ids
            or m.group(1).startswith("doc-")
            and "--" not in m.group(1)
            else f'href="#doc-{ident}"'
        ),
        body,
    )


def render(
    root: Path,
    connector: str,
    connectors: set[str] | None = None,
    projects: set[str] | None = None,
) -> dict | None:
    """The documentation block of the released tree at ``root``: ``{"html", "toc", "pages"}``, or ``None``."""
    if markdown is None:
        return None
    readme = root / "README.md"
    names = order(root)
    if not names and not readme.is_file():
        return None
    pages = set(names)
    sources = ([("README.md", "readme", readme)] if readme.is_file() else []) + [
        (n, slug(n), root / docs_name(root) / n) for n in names
    ]
    sections, toc = [], []
    for relative, ident, path in sources:
        md = markdown.Markdown(
            extensions=["extra", "toc", "admonition", "sane_lists"],
            extension_configs={
                "toc": {"baselevel": 2, "toc_depth": "2-4", "permalink": False}
            },
        )
        text = path.read_text(encoding="utf-8", errors="replace")
        if connector in (connectors or ()):
            text = own_source(text, connector)
        body = md.convert(text)
        title = (
            next(
                iter(
                    re.findall(
                        r"^#\s+(.+)$",
                        path.read_text(encoding="utf-8", errors="replace"),
                        re.MULTILINE,
                    )
                ),
                "",
            )
            or PurePosixPath(relative).stem.replace("-", " ").replace("_", " ").title()
        ).strip()
        body = re.sub(
            r'id="([^"]+)"',
            lambda m, ident=ident: f'id="doc-{ident}--{m.group(1)}"',
            body,
        )
        body = re.sub(
            r'href="#(?!doc-)([^"]+)"',
            lambda m, ident=ident: f'href="#doc-{ident}--{m.group(1)}"',
            body,
        )
        base = (
            ""
            if path == readme
            else posixpath.join(docs_name(root), posixpath.dirname(relative))
        )
        body = _assets(body, base, connector)
        body = clean(
            _own_site(_links(body, relative, pages), connectors or set(), projects)
        )
        body = _anchors(body, ident)
        if not re.search(r"<h2\b", body):
            body = f"<h2>{html.escape(title)}</h2>" + body
        sections.append(
            f'<section class="doc-section" id="doc-{ident}" data-doc="{html.escape(relative)}">{body}</section>'
        )
        tokens = md.toc_tokens
        if len(tokens) == 1:
            tokens = tokens[0].get("children", [])
        sub = "".join(
            f'<li><a href="#doc-{ident}--{t["id"]}">{t["name"]}</a></li>'
            for t in tokens
        )
        toc.append(
            f'<li><a href="#doc-{ident}">{html.escape(title)}</a>{f"<ul>{sub}</ul>" if sub else ""}</li>'
        )
    return {
        "html": "".join(sections),
        "toc": f'<ul class="doc-toc__list">{"".join(toc)}</ul>',
        "pages": len(sources),
    }


def block(docs: dict | None) -> str:
    """The section of the connector page: a contents list beside the rendered pages."""
    if not docs:
        return ""
    return (
        '<section class="hub-section doc-block" id="documentation"><h2>Documentation</h2>'
        '<div class="doc-layout"><nav class="doc-toc" aria-label="In this documentation">'
        f"<details open><summary>Contents <small>{docs['pages']}</small></summary>{docs['toc']}</details></nav>"
        f'<div class="doc-body">{docs["html"]}</div></div></section>'
    )


def load_tree(directory: Path | None, repo: str) -> Path | None:
    """A released tree prepared in advance (a directory holding one folder for each connector)."""
    if directory is None:
        return None
    root = directory / repo
    return root if root.is_dir() else None


def write_index(docs: dict[str, dict], path: Path) -> None:
    """Which connectors show documentation, for the build log and the checks."""
    path.write_text(
        json.dumps({k: v["pages"] for k, v in sorted(docs.items())}, indent=1),
        encoding="utf-8",
    )
