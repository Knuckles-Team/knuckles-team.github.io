#!/usr/bin/env python3
"""Pin the published design-token package and feed the token block to every page.

The lock file beside this module pins ``@knuckles-team/arbora-design-tokens``
by package name, exact version, registry tarball URL and sha512 integrity.
The resolver downloads the tarball, verifies the integrity before it parses
any member, re-expresses the package dark block for the fleet theme contract
(the explicit dark selector plus the system-preference media query), and
injects the verified token block into every committed Pages surface at its
committed marker, idempotently.

There is no vendored copy of the package and no hand-copied token value: the
only source of the block is the verified download, and a drift check
(``--check``) fails when a committed page no longer matches a fresh fetch.

Standard library only. See ORG-FRONT-R018.1.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import io
import json
import re
import sys
import tarfile
import urllib.request
from pathlib import Path

LOCK_PATH = Path(__file__).resolve().with_name("site-tokens.lock.json")

# The committed Pages surfaces the injector maintains. The spec-status report
# and the architecture explorer carry their own token block: the first is
# rendered by scripts/public_spec_report.py and the second is built by the
# pipelines explorer generator, so neither is injected here.
PAGES: tuple[
    str, ...
] = ()  # every page is built; the shell carries the tokens (SITE-FRONT-R021)

BEGIN = "/*arbora-design-tokens:begin*/"
END = "/*arbora-design-tokens:end*/"
MARKER_RE = re.compile(re.escape(BEGIN) + r"(.*?)" + re.escape(END), re.DOTALL)

_DECL_RE = re.compile(r"^--([\w-]+):\s*(.+?);$")
_BLOCK_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")


class TokenError(ValueError):
    """The pinned package could not be resolved, verified or parsed."""


def load_lock(path: Path = LOCK_PATH) -> dict:
    """Read the pin and refuse anything that is not an exact, verified pin."""
    lock = json.loads(path.read_text(encoding="utf-8"))
    name = lock.get("package", "")
    version = lock.get("version", "")
    tarball = lock.get("tarball", "")
    integrity = lock.get("integrity", "")
    if not name or not version:
        raise TokenError("the lock does not pin a package name and version")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise TokenError(f"the lock does not pin an exact version: {version!r}")
    if not tarball.startswith("https://registry.npmjs.org/") or not tarball.endswith(
        ".tgz"
    ):
        raise TokenError(f"the lock does not pin a registry tarball URL: {tarball!r}")
    if not integrity.startswith("sha512-"):
        raise TokenError(f"the lock does not pin a sha512 integrity: {integrity!r}")
    return lock


def verify_integrity(data: bytes, integrity: str) -> None:
    """Compare the download against the pinned sha512, in constant time."""
    expected = base64.b64decode(integrity.removeprefix("sha512-"), validate=True)
    actual = hashlib.sha512(data).digest()
    if not hmac.compare_digest(expected, actual):
        raise TokenError("the download does not match the pinned integrity")


def fetch_payload(lock: dict, *, opener=urllib.request.urlopen) -> bytes:
    """Download the pinned tarball once."""
    request = urllib.request.Request(
        lock["tarball"], headers={"User-Agent": "org-front-door-tokens/1.0"}
    )
    with opener(request, timeout=30) as response:
        return response.read()


def extract_tokens_css(tarball: bytes, *, integrity: str) -> str:
    """Verify the bytes first, then read ``tokens.css`` out of the tarball."""
    verify_integrity(tarball, integrity)
    with tarfile.open(fileobj=io.BytesIO(tarball), mode="r:gz") as archive:
        member = archive.getmember("package/tokens.css")
        extracted = archive.extractfile(member)
        if extracted is None:
            raise TokenError("the package holds no parsable token CSS")
        return extracted.read().decode("utf-8")


def _compact(body: str) -> str:
    """Re-emit declarations compactly; every value stays byte-identical."""
    out = []
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        match = _DECL_RE.match(line)
        if match is None:
            raise TokenError(f"the token CSS holds an unparsable declaration: {line!r}")
        out.append(f"--{match.group(1)}:{match.group(2)};")
    if not out:
        raise TokenError("the token CSS holds no declarations")
    return "".join(out)


def theme_css(raw_css: str, *, package: str, version: str) -> str:
    """Re-express the package tokens for the fleet theme contract.

    The light ``:root`` block is kept with its values untouched. The dark
    block is emitted twice: once for the explicit dark selector and once
    inside the system-preference media query, so a page with no script still
    follows the system theme and an explicit choice always wins.
    """
    bare = re.sub(r"/\*.*?\*/", "", raw_css, flags=re.DOTALL)
    blocks = {}
    for selector, body in _BLOCK_RE.findall(bare):
        blocks[selector.strip()] = _compact(body)
    if ":root" not in blocks or ".dark" not in blocks:
        raise TokenError("the token CSS holds no parsable light or dark block")
    light = blocks[":root"]
    dark = blocks[".dark"]
    header = (
        f"/* {package} {version}: verified against the lock; do not edit by hand. */"
    )
    return (
        f"{header}\n"
        f":root{{{light}}}\n"
        f':root[data-theme="dark"]{{{dark}}}\n'
        f"@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark}}}}}"
    )


def token_css(lock: dict | None = None, *, opener=urllib.request.urlopen) -> str:
    """The verified token block: fetch, verify, extract, re-express."""
    lock = lock if lock is not None else load_lock()
    tarball = fetch_payload(lock, opener=opener)
    raw_css = extract_tokens_css(tarball, integrity=lock["integrity"])
    return theme_css(raw_css, package=lock["package"], version=lock["version"])


def inject_page(text: str, block: str) -> str:
    """Replace the marker block; the markers themselves stay committed."""
    if not MARKER_RE.search(text):
        raise TokenError("the page holds no token marker")
    replacement = f"{BEGIN}\n{block}\n{END}"
    return MARKER_RE.sub(lambda _: replacement, text, count=1)


def inject(
    root: Path,
    *,
    block: str | None = None,
    pages: tuple[str, ...] = PAGES,
    check: bool = False,
) -> int:
    """Inject the token block into every page; return the number of drifts.

    With ``check`` the pages are only compared: a committed page that no
    longer matches a fresh block is a drift, and the caller fails.
    """
    block = block if block is not None else token_css()
    drifted = 0
    for name in pages:
        path = root / name
        text = path.read_text(encoding="utf-8")
        injected = inject_page(text, block)
        if injected == text:
            continue
        drifted += 1
        if not check:
            path.write_text(injected, encoding="utf-8")
    return drifted


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail when a committed page drifted from a fresh fetch",
    )
    args = parser.parse_args(argv)
    try:
        drifted = inject(args.root, check=args.check)
    except TokenError as error:
        print(f"site-tokens: {error}", file=sys.stderr)
        return 1
    if args.check and drifted:
        print(
            f"site-tokens: {drifted} page(s) drifted from the pinned package; "
            "run the inject step and commit the result",
            file=sys.stderr,
        )
        return 1
    print(
        f"site-tokens: {'checked' if args.check else 'injected'} {len(PAGES)} page(s), {drifted} drift(s)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
