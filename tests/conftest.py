"""Tests make no network call: the pinned hero effect is not downloaded by a build under test."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


@pytest.fixture(autouse=True)
def _no_shader_download(monkeypatch):
    import build_site

    monkeypatch.setattr(build_site, "_shader", lambda: {})
