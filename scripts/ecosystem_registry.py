#!/usr/bin/env python3
"""Generate ``ecosystem.json``: every project and connector with name, purpose, group, icon and addresses.

A connector is named as it was given: ``name`` equals ``id``, the package name; ``system`` is what it reaches.

The registry is the one machine-readable list the shared site header, the hub and the
connector directory read. Projects come from the shared shell data in pipelines; connectors
come from the fleet inventory the architecture explorer already reads (its registry and model),
and each connector's one-line purpose is the description of its repository. A video address
appears only for an entry whose video was really published. Standard library only. See SITE-FRONT-R020.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ORIGIN = "https://knuckles-team.github.io"
ORG = "Knuckles-Team"
SCHEMA = 2
# One glyph per connector domain: the per-connector mark is the shared connector hexagon with this glyph.
DOMAIN_GLYPH = {
    "conn.media": "media",
    "conn.infra": "infrastructure",
    "conn.data": "data",
    "conn.security": "security",
    "conn.business": "business",
    "conn.knowledge": "knowledge",
    "conn.home": "home",
    "conn.finance": "finance",
    "conn.world": "world",
}
FALLBACK_PURPOSE = "Connects {name} to the Arbora ecosystem."


class RegistryError(ValueError):
    """A refusal named by its stable code (the text before the first colon)."""


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _walk(node: dict):
    yield node
    for child in node.get("children", []):
        yield from _walk(child)


def connector_domains(model: dict) -> dict[str, tuple[str, str]]:
    """Map a connector repository to its domain id and title, as the explorer model places it."""
    fleet = next(node for node in _walk(model) if node["id"] == "connectors")
    placed: dict[str, tuple[str, str]] = {}
    for domain in fleet["children"]:
        for child in domain.get("children", []):
            if child.get("repo"):
                placed[child["repo"]] = (domain["id"], domain["label"])
    return placed


def categories(model: dict) -> list[dict]:
    """The categories of the connector fleet in model order: key, title, one-line description, glyph, colour token.

    The nine domains of the architecture explorer model are the one categorization (SITE-FRONT-R023); nothing here
    is typed by hand except the glyph file names, which map a domain key to its icon.
    """
    fleet = next(node for node in _walk(model) if node["id"] == "connectors")
    out = []
    for order, domain in enumerate(fleet["children"], start=1):
        key = domain["id"].removeprefix("conn.")
        out.append(
            {
                "key": key,
                "title": domain["label"],
                "order": order,
                "description": domain.get("desc", "").split(" Each one depends")[0],
                "glyph": DOMAIN_GLYPH.get(domain["id"], "data"),
                "token": f"--cat-{key}",
            }
        )
    return out


def fetch_descriptions(
    org: str = ORG, *, opener=urllib.request.urlopen
) -> dict[str, str]:
    """Repository descriptions in two paged calls; an unreachable API yields none (static text stays)."""
    out: dict[str, str] = {}
    page = 1
    while page < 6:
        url = f"https://api.github.com/orgs/{org}/repos?per_page=100&type=public&page={page}"
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "site-registry/1.0",
                "Accept": "application/vnd.github+json",
            },
        )
        try:
            with opener(request, timeout=20) as response:
                items = json.loads(response.read())
        except (OSError, ValueError):
            return out
        if not items:
            break
        for item in items:
            if item.get("description"):
                out[item["name"]] = item["description"].strip()
        page += 1
    return out


def clean_purpose(text: str) -> str:
    """One calm sentence: the first line, no trailing full stop noise, bounded length."""
    first = " ".join(text.split())
    if len(first) > 140:
        first = first[:137].rsplit(" ", 1)[0] + "..."
    return first


COPY_PATH = Path(__file__).resolve().parents[1] / "site/data/connector-copy.json"


def load_copy(path: Path = COPY_PATH) -> dict[str, dict]:
    """The connector texts (display name, sentence, example questions) keyed by repository."""
    if not path.is_file():
        return {}
    return {
        entry["repo"]: entry for entry in json.loads(path.read_text(encoding="utf-8"))
    }


def build_registry(
    shell: dict,
    registry: dict,
    model: dict,
    *,
    descriptions: dict[str, str] | None = None,
    videos: dict[str, str] | None = None,
    copy: dict[str, dict] | None = None,
    origin: str = ORIGIN,
    now: datetime | None = None,
) -> dict:
    """The registry document. ``videos`` maps an id to an address that really exists."""
    descriptions = descriptions or {}
    copy = copy or {}
    videos = videos or {}
    core = {p["slug"] for p in shell["projects"]}
    domains = connector_domains(model)
    cats = {c["key"]: c for c in categories(model)}
    projects = []
    for project in shell["projects"]:
        slug = project["slug"]
        pages = project.get("pages", True)
        entry = {
            "id": slug,
            "name": project["name"],
            "group": project["group"],
            "purpose": project["purpose"],
            "icon": f"{origin}/assets/shell/icons/{slug}.png",
            "page_url": f"{origin}/{slug}/" if pages else None,
            "repo_url": f"https://github.com/{ORG}/{slug}",
            "use_cases": [],
        }
        if slug in videos:
            entry["video_url"] = videos[slug]
        projects.append(entry)
    connectors = []
    for repo in registry["repositories"]:
        if repo["kind"] != "connector" or repo.get("archived") or repo["name"] in core:
            continue
        name = repo["name"]
        if name not in domains:
            raise RegistryError(
                f"CONNECTOR_UNPLACED: {name} is in no category of the explorer model"
            )
        domain_id, domain_title = domains[name]
        glyph = DOMAIN_GLYPH.get(domain_id, "data")
        text = copy.get(name, {})
        entry = {
            "id": name,
            "name": name,  # the name it was given (SITE-FRONT-R022)
            "system": text.get("system") or "",
            "repo": name,
            "domain": domain_id.removeprefix("conn."),
            "domain_title": domain_title,
            "purpose": text.get("sentence")
            or clean_purpose(descriptions.get(repo["slug"], ""))
            or FALLBACK_PURPOSE.format(name=name),
            "questions": text.get("questions", []),
            "known": text.get("known", 3),
            "icon": f"{origin}/assets/shell/icons/connector-{glyph}.svg",
            "page_url": f"{origin}/{repo['slug']}/",
            "hub_url": f"{origin}/connectors/{name}/",
            "repo_url": f"https://github.com/{ORG}/{repo['slug']}",
            "use_cases": [],
        }
        if name in videos:
            entry["video_url"] = videos[name]
        connectors.append(entry)
    connectors.sort(key=lambda c: (cats[c["domain"]]["order"], c["name"].lower()))
    stamp = (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "schema": SCHEMA,
        "generated": stamp,
        "origin": origin,
        "groups": shell["groups"],
        "categories": list(cats.values()),
        "projects": projects,
        "connectors": connectors,
    }


def _answers(url: str, opener) -> int:
    """The HTTP status of a HEAD request; 0 when nothing answers."""
    request = urllib.request.Request(
        url, method="HEAD", headers={"User-Agent": "site-registry/1.0"}
    )
    try:
        with opener(request, timeout=20) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (OSError, ValueError):
        return 0


def probe_links(
    document: dict, *, opener=urllib.request.urlopen, workers: int = 12
) -> tuple[list[str], list[str]]:
    """Check every address in the registry.

    A documentation page that answers 404 has not been published yet: its address is dropped (the entry
    keeps its repository link) and reported. Any other address that does not answer is a failure.
    Returns (failures, dropped).
    """
    from concurrent.futures import ThreadPoolExecutor

    checks = []
    for kind in ("projects", "connectors"):
        for entry in document.get(kind, []):
            for key in ("page_url", "repo_url", "video_url"):
                if entry.get(key):
                    checks.append((entry, key))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        codes = list(pool.map(lambda item: _answers(item[0][item[1]], opener), checks))
    failures: list[str] = []
    dropped: list[str] = []
    for (entry, key), code in zip(checks, codes, strict=True):
        if 200 <= code < 400:
            continue
        if key == "page_url" and code == 404:
            dropped.append(f"{entry['id']}: {entry[key]} is not published")
            entry[key] = None
        else:
            failures.append(
                f"{entry['id']}: {key} {entry[key]} answered {code or 'nothing'}"
            )
    return failures, dropped


def validate(document: dict) -> list[str]:
    """Structural problems of a registry document; an empty list means it is sound."""
    problems = []
    seen = set()
    for kind in ("projects", "connectors"):
        for entry in document.get(kind, []):
            for key in ("id", "name", "purpose", "icon", "repo_url"):
                if not entry.get(key):
                    problems.append(f"{kind}:{entry.get('id')}: missing {key}")
            if entry["id"] in seen:
                problems.append(f"duplicate id {entry['id']}")
            seen.add(entry["id"])
    keys = {c["key"] for c in document.get("categories", [])}
    for entry in document.get("connectors", []):
        if entry["name"] != entry["id"]:
            problems.append(
                f"NAME_NOT_GIVEN: {entry['id']} is shown as {entry['name']}"
            )
        if entry["id"] in keys:
            problems.append(f"CATEGORY_KEY_CLASH: {entry['id']} is also a category key")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pipelines",
        type=Path,
        required=True,
        help="pipelines checkout (shell data and fleet inventory)",
    )
    parser.add_argument("--origin", default=ORIGIN)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--videos", type=Path, help="JSON map of id to a published video address"
    )
    parser.add_argument(
        "--offline", action="store_true", help="do not read repository descriptions"
    )
    args = parser.parse_args(argv)
    shell = load_json(args.pipelines / "templates/mkdocs-theme/shell/shell.json")
    explorer = args.pipelines / "scripts/architecture_explorer"
    document = build_registry(
        shell,
        load_json(explorer / "registry.json"),
        load_json(explorer / "model.json"),
        descriptions={} if args.offline else fetch_descriptions(),
        copy=load_copy(),
        videos=load_json(args.videos) if args.videos else None,
        origin=args.origin.rstrip("/"),
    )
    problems = validate(document)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(document, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"ecosystem.json: {len(document['projects'])} projects, {len(document['connectors'])} connectors"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
