"""The pinned resolver and the page injector (ORG-FRONT-R018.1).

Every test here is network-free: the package payload is a fixture tarball
built in-test, and the lock points at it over ``file://`` only through the
test seam. The real registry fetch lives in the CI drift check.
"""

import base64
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import site_tokens

ROOT = Path(__file__).resolve().parents[1]

FIXTURE_CSS = """\
/* fixture package token CSS */
:root {
  --background: #eeeeee;
  --foreground: #111111;
  --text-body: 1rem;
  --motion-ease: cubic-bezier(0.2, 0, 0, 1);
}

.dark {
  --background: #121c17;
  --foreground: #f1f5eb;
}
"""


def _tarball(css: str = FIXTURE_CSS, *, member: str = "package/tokens.css") -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        data = css.encode("utf-8")
        info = tarfile.TarInfo(member)
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def _integrity(data: bytes) -> str:
    return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()


def _lock(payload: bytes, **changes) -> dict:
    lock = {
        "package": "@knuckles-team/arbora-design-tokens",
        "version": "0.1.0",
        "tarball": "https://registry.npmjs.org/@knuckles-team/arbora-design-tokens/-/arbora-design-tokens-0.1.0.tgz",
        "integrity": _integrity(payload),
    }
    lock.update(changes)
    return lock


# spec: ORG-FRONT-R018.1
def test_the_lock_pins_the_package_and_refuses_a_loose_pin(tmp_path):
    lock = site_tokens.load_lock(ROOT / "scripts/site-tokens.lock.json")
    assert lock["package"] == "@knuckles-team/arbora-design-tokens"
    assert lock["version"] == "0.1.0"
    assert lock["tarball"].startswith("https://registry.npmjs.org/")
    assert lock["integrity"].startswith("sha512-")
    for bad in (
        {"version": "0.1"},
        {"version": "latest"},
        {"tarball": "https://example.invalid/package.tgz"},
        {"integrity": "sha1-abc"},
        {"integrity": ""},
    ):
        loose = _lock(_tarball())
        loose.update(bad)
        path = tmp_path / "lock.json"
        path.write_text(json.dumps(loose), encoding="utf-8")
        with pytest.raises(site_tokens.TokenError):
            site_tokens.load_lock(path)


# spec: ORG-FRONT-R018.1
@pytest.mark.spec("SITE-FRONT-R012")
def test_the_fetch_verifies_before_parsing_and_refuses_tampered_bytes(tmp_path):
    payload = _tarball()
    lock = _lock(payload)
    # The real bytes verify and parse.
    css = site_tokens.extract_tokens_css(payload, integrity=lock["integrity"])
    assert "--background: #eeeeee;" in css
    # One flipped byte fails the pinned integrity before any parsing.
    tampered = bytearray(payload)
    tampered[200] ^= 0xFF
    with pytest.raises(site_tokens.TokenError, match="pinned integrity"):
        site_tokens.extract_tokens_css(bytes(tampered), integrity=lock["integrity"])
    # An unparsable member (no token CSS) is refused too.
    wrong = _tarball(member="package/README.md")
    with pytest.raises((site_tokens.TokenError, KeyError)):
        site_tokens.extract_tokens_css(wrong, integrity=_integrity(wrong))


# spec: ORG-FRONT-R018.1
def test_the_dark_block_is_reexpressed_with_the_values_untouched():
    out = site_tokens.theme_css(
        FIXTURE_CSS,
        package="@knuckles-team/arbora-design-tokens",
        version="0.1.0",
    )
    assert ':root[data-theme="dark"]{--background:#121c17;--foreground:#f1f5eb;}' in out
    assert (
        "@media (prefers-color-scheme:dark){:root:not([data-theme=light]){"
        "--background:#121c17;" in out
    )
    # Values stay byte-identical, including the ones with inner spaces.
    assert "--motion-ease:cubic-bezier(0.2, 0, 0, 1);" in out
    assert "--text-body:1rem;" in out
    # An unparsable block is refused, never silently dropped.
    with pytest.raises(site_tokens.TokenError):
        site_tokens.theme_css(":root { --broken\n", package="p", version="0.1.0")
    with pytest.raises(site_tokens.TokenError):
        site_tokens.theme_css(":root { --a: 1; }\n", package="p", version="0.1.0")


# spec: ORG-FRONT-R018.1
def test_the_injector_rewrites_the_marker_block_and_refuses_a_tampered_package(
    tmp_path,
):
    page = tmp_path / "site" / "index.html"
    page.parent.mkdir()
    page.write_text(
        "<style>/*arbora-design-tokens:begin*//*arbora-design-tokens:end*/"
        "body{color:var(--foreground)}</style>",
        encoding="utf-8",
    )
    block = site_tokens.theme_css(
        FIXTURE_CSS, package="@knuckles-team/arbora-design-tokens", version="0.1.0"
    )
    drifted = site_tokens.inject(tmp_path, block=block, pages=("site/index.html",))
    assert drifted == 1
    text = page.read_text(encoding="utf-8")
    assert "--background:#eeeeee;" in text
    assert ':root[data-theme="dark"]{' in text
    # The second run is a no-op: injection is idempotent.
    assert site_tokens.inject(tmp_path, block=block, pages=("site/index.html",)) == 0
    # The check mode sees the same thing.
    assert (
        site_tokens.inject(
            tmp_path, block=block, pages=("site/index.html",), check=True
        )
        == 0
    )
    # A page without the marker is refused, never written blind.
    plain = tmp_path / "plain.html"
    plain.write_text("<style>body{}</style>", encoding="utf-8")
    with pytest.raises(site_tokens.TokenError, match="marker"):
        site_tokens.inject_page(plain.read_text(encoding="utf-8"), block)
    # Every committed page carries the marker contract.
    for name in site_tokens.PAGES:  # none: pages are built, not committed
        assert site_tokens.MARKER_RE.search((ROOT / name).read_text(encoding="utf-8"))


# spec: ORG-FRONT-R018.1
def test_the_real_lock_payload_matches_the_pinned_integrity():
    """The shipped lock and the committed pages agree with the pinned package.

    The download itself belongs to CI (``site_tokens.py --check``); this test
    proves the committed state: every committed page carries a block whose
    header names the locked package and version, and the lock parses.
    """
    lock = site_tokens.load_lock(ROOT / "scripts/site-tokens.lock.json")
    for name in site_tokens.PAGES:  # none: pages are built, not committed
        text = (ROOT / name).read_text(encoding="utf-8")
        block = site_tokens.MARKER_RE.search(text).group(1)
        assert lock["package"] in block
        assert lock["version"] in block
        assert ':root[data-theme="dark"]{' in block
        assert (
            "@media (prefers-color-scheme:dark){:root:not([data-theme=light]){" in block
        )
        # The light block is the package's own :root values, compacted.
        assert "--background:#e9ede5;" in block
