"""Compare the guides with the shared-facts file of the Arbora repository.

The facts file lists the call shapes and commands that the skills and the guide pages share, one
``[[fact]]`` table each with a literal ``text``. Every text must appear, as written, on the built
/use/ or /build/ page. The old call shape ``act(action=`` must appear nowhere. See SITE-FRONT-R014.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from html import unescape
from pathlib import Path

FORBIDDEN = ("act(action=",)


def page_text(path: Path) -> str:
    html = path.read_text(encoding="utf-8")
    html = re.sub(r"<script.*?</script>", "", html, flags=re.DOTALL)
    return unescape(re.sub(r"<[^>]+>", "", html))


def check(facts: list[dict], text: str) -> list[str]:
    """The problems: a fact that is missing from the pages, or a forbidden shape that is present."""
    problems = [
        f"missing fact {f.get('id', '?')}: {f['text']}"
        for f in facts
        # a fact written for a Markdown skill wraps code in backticks; a page shows code in its own markup
        if f["text"].replace("`", "") not in text
    ]
    problems += [
        f"forbidden shape on the pages: {bad}" for bad in FORBIDDEN if bad in text
    ]
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "facts", type=Path, help="guide_facts.toml from the Arbora repository"
    )
    parser.add_argument("site", type=Path, help="the built site tree")
    args = parser.parse_args(argv)
    facts = tomllib.loads(args.facts.read_text(encoding="utf-8")).get("fact", [])
    text = "\n".join(
        page_text(args.site / name / "index.html") for name in ("use", "build")
    )
    problems = check(facts, text)
    for line in problems:
        print(line, file=sys.stderr)
    print(f"guide facts: {len(facts)} facts, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
