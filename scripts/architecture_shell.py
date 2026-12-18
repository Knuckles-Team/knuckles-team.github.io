#!/usr/bin/env python3
"""Put the built Canopy page under the same shell as every other tab (SITE-FRONT-R034).

The explorer builder gives its header the wide variant, which moves the tab bar and the search box. This step runs
after the explorer build: it drops the wide class and links design language v2 and the motion library, so moving
from any tab to Canopy changes only the content below the header. Running it twice changes nothing.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_site import V2_FILES, v2_head

HEADER = re.compile(r'<header class="sx-header([^"]*)"([^>]*data-sx-header[^>]*)>')


class ShellDrift(ValueError):
    """SHELL_DRIFT: the page does not carry exactly one shared header."""


def apply(page: str) -> str:
    if len(HEADER.findall(page)) != 1:
        raise ShellDrift(
            "SHELL_DRIFT: the Canopy page does not carry exactly one shared header"
        )
    page = HEADER.sub(
        lambda m: (
            f'<header class="sx-header{m.group(1).replace(" sx-wide", "")}"{m.group(2)}>'
        ),
        page,
        count=1,
    )
    if "/assets/tokens-v2.css" not in page:
        # the explorer carries its own style blocks after the head; the v2 files go after the last of them so
        # that they win over the explorer's copy of the shell rules
        marker = page.rfind("</style>")
        at = marker + len("</style>") if marker != -1 else page.lower().rfind("</head>")
        page = page[:at] + v2_head(pages=False) + page[at:]
    return page


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: architecture_shell.py <built Canopy index.html>", file=sys.stderr)
        return 2
    path = Path(args[0])
    try:
        path.write_text(apply(path.read_text(encoding="utf-8")), encoding="utf-8")
    except ShellDrift as error:
        print(error, file=sys.stderr)
        return 1
    print(
        f"architecture shell: {path} wears the shared shell ({len(V2_FILES)} v2 files)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
