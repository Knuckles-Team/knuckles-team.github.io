#!/usr/bin/env python3
"""Vendor the one hero effect from the pinned shader package (SITE-FRONT-R042).

The lock file beside this module pins the package by name, exact version, registry tarball address and sha512
integrity, the same way the design tokens are pinned. The bytes are verified before any member is read, and only the
modules the hero needs (plus the licence and notice files the licence asks us to keep) are written to
``assets/vendor/paper-shaders/``. A build that cannot fetch the package still builds: the hero keeps its static
gradient and the page loses nothing. Standard library only.
"""

from __future__ import annotations

import io
import re
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_tokens

LOCK_PATH = Path(__file__).resolve().with_name("site-shader.lock.json")
# the modules the mesh-gradient hero loads, and nothing else
MODULES = (
    "dist/shader-mount.js",
    "dist/vertex-shader.js",
    "dist/shader-sizing.js",
    "dist/shader-utils.js",
    "dist/shaders/mesh-gradient.js",
)
NOTICES = ("LICENSE", "NOTICE")
GZIP_BUDGET_BYTES = 30 * 1024


def load_lock(path: Path = LOCK_PATH) -> dict:
    """Read the pin and refuse anything that is not an exact, verified pin."""
    lock = site_tokens.load_lock(path)
    if not re.fullmatch(r"\d+\.\d+\.\d+", lock["version"]):
        raise site_tokens.TokenError("the shader lock does not pin an exact version")
    return lock


def extract(tarball: bytes, *, integrity: str) -> dict[str, bytes]:
    """Verify first, then return the vendored files by their path under the vendor directory."""
    site_tokens.verify_integrity(tarball, integrity)
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(tarball), mode="r:gz") as archive:
        for member in (*MODULES, *NOTICES):
            handle = archive.extractfile(archive.getmember(f"package/{member}"))
            if handle is None:
                raise site_tokens.TokenError(f"the package holds no {member}")
            files[member.removeprefix("dist/")] = handle.read()
    return files


def vendor_files(lock: dict | None = None, *, opener=None) -> dict[str, bytes]:
    """Download, verify and select the hero modules."""
    lock = lock if lock is not None else load_lock()
    kwargs = {"opener": opener} if opener is not None else {}
    return extract(
        site_tokens.fetch_payload(lock, **kwargs), integrity=lock["integrity"]
    )


def write(files: dict[str, bytes], dest: Path) -> list[Path]:
    written = []
    for name, data in files.items():
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        written.append(target)
    return written
