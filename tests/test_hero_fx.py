"""The hero effect is one pinned, verified, lazily loaded module (SITE-FRONT-R042)."""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import re
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import site_shader
import site_tokens

HERO = (ROOT / "site/assets/hero-fx.js").read_text(encoding="utf-8")


def _package(extra: dict[str, bytes] | None = None) -> bytes:
    buf = io.BytesIO()
    members = {
        f"package/{m}": f"// {m}\n".encode()
        for m in (*site_shader.MODULES, *site_shader.NOTICES)
    }
    members.update(extra or {})
    with tarfile.open(fileobj=buf, mode="w:gz") as archive:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _integrity(data: bytes) -> str:
    return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()


def test_the_pin_is_exact_and_only_the_hero_modules_and_notices_are_vendored():
    lock = site_shader.load_lock()
    assert re.fullmatch(r"\d+\.\d+\.\d+", lock["version"]) and lock[
        "integrity"
    ].startswith("sha512-")
    data = _package({"package/dist/other.js": b"unused"})
    files = site_shader.extract(data, integrity=_integrity(data))
    assert set(files) == {m.removeprefix("dist/") for m in site_shader.MODULES} | set(
        site_shader.NOTICES
    )
    assert "LICENSE" in files and "NOTICE" in files  # the licence asks for both


def test_tampered_bytes_are_refused_before_anything_is_read():
    data = _package()
    with pytest.raises(site_tokens.TokenError):
        site_shader.extract(data + b"x", integrity=_integrity(data))


def test_a_loose_pin_is_refused(tmp_path):
    lock = tmp_path / "lock.json"
    lock.write_text(
        '{"package":"p","version":"^0.0.84","tarball":"https://registry.npmjs.org/p/-/p-1.tgz","integrity":"sha512-AA=="}',
        encoding="utf-8",
    )
    with pytest.raises(site_tokens.TokenError):
        site_shader.load_lock(lock)


@pytest.mark.spec("SITE-FRONT-R042")
def test_the_effect_loads_late_and_only_where_motion_and_data_are_allowed():
    assert "[data-hero-fx]" in HERO and 'addEventListener("load"' in HERO
    assert (
        "prefers-reduced-motion: reduce" in HERO
        and "saveData" in HERO
        and "webgl2" in HERO
    )
    assert "import(" in HERO  # lazy, never in the page's own request chain
    assert not re.search(
        r"<script[^>]*hero-fx",
        (ROOT / "site/assets/motion.js").read_text(encoding="utf-8"),
    )
    assert gzip.compress(HERO.encode()) and len(gzip.compress(HERO.encode())) < 3000
