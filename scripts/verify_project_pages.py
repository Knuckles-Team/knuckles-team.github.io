#!/usr/bin/env python3
"""Check that every repository's old Pages address forwards to its hub page and that the hub page renders docs.

    python scripts/verify_project_pages.py [--origin https://knuckles-team.github.io] [--only name ...]

For each connector and project of the registry it reads the repository's old home page and its ``/spec-delivery/``
page, expects a redirect to the hub page and to the repository's Canopy view, then reads the hub page and expects
at least one documentation section, and one deep documentation path of the repository. It prints ``N/N`` and exits 1 on any failure (SITE-FRONT-R050). Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REFRESH = re.compile(r'http-equiv="refresh" content="0; url=([^"]+)"')
DOC = re.compile(r'<section class="doc-section" id="[^"]+" data-doc="([^"]+)"')


def old_address(relative: str) -> str:
    """The directory address the old documentation site served for a page of the docs folder."""
    parts = relative.removesuffix(".md").split("/")
    return "/".join(parts[:-1] if parts[-1] == "index" else parts)


def get(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, ""
    except OSError:
        return 0, ""


def check(origin: str, group: str, name: str) -> list[str]:
    problems = []
    hub = f"{origin}/{group}/{name}/"
    code, home = get(f"{origin}/{name}/")
    target = REFRESH.search(home)
    if code != 200 or not target or not target.group(1).startswith(hub):
        problems.append(f"old address does not forward to {hub} (status {code})")
    code, delivery = get(f"{origin}/{name}/spec-delivery/")
    target = REFRESH.search(delivery)
    if (
        code != 200
        or not target
        or f"/architecture/#repo={name}" not in target.group(1)
    ):
        problems.append(
            f"/spec-delivery/ does not forward to the Canopy view (status {code})"
        )
    code, page = get(hub)
    if code != 200 or "doc-section" not in page or "data-sx-header" not in page:
        problems.append(
            f"hub page {hub} shows no documentation under the shared header (status {code})"
        )
    # a deep documentation path: the nested page whose old address has the most parts
    pages = [d for d in DOC.findall(page) if d != "README.md"]
    if pages:
        deep = max(pages, key=lambda d: (len(old_address(d).split("/")), d))
        address = old_address(deep)
        url = f"{origin}/{name}/{address}/" if address else f"{origin}/{name}/"
        code, text = get(url)
        target = REFRESH.search(text)
        if code != 200 or not target or not target.group(1).startswith(f"{hub}#doc-"):
            problems.append(
                f"deep path {url} does not forward to a section of {hub} (status {code})"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="https://knuckles-team.github.io")
    parser.add_argument("--only", nargs="*", default=[])
    args = parser.parse_args(argv)
    code, text = get(f"{args.origin}/ecosystem.json")
    if code != 200:
        print(
            f"REGISTRY_UNREACHABLE: {args.origin}/ecosystem.json answered {code}",
            file=sys.stderr,
        )
        return 2
    registry = json.loads(text)
    items = [("connectors", c["id"]) for c in registry["connectors"]] + [
        ("projects", p["id"]) for p in registry["projects"] if p.get("page_url")
    ]
    if args.only:
        items = [i for i in items if i[1] in args.only]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda i: check(args.origin, *i), items))
    failed = 0
    for (group, name), problems in zip(items, results, strict=True):
        if problems:
            failed += 1
            print(f"FAIL {group}/{name}: " + "; ".join(problems))
    print(
        f"{len(items) - failed}/{len(items)} repositories forward and render documentation"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
