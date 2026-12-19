"""The forwarding check names the repositories that do not forward or render (SITE-FRONT-R050)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_project_pages


def _redirect(url: str) -> str:
    return f'<meta http-equiv="refresh" content="0; url={url}">'


@pytest.mark.spec("SITE-FRONT-R050")
def test_a_repository_that_forwards_and_renders_passes_and_one_that_does_not_is_named(
    monkeypatch,
) -> None:
    origin = "https://o.test"
    pages = {
        f"{origin}/good/": (200, _redirect(f"{origin}/projects/good/#doc-home")),
        f"{origin}/good/spec-delivery/": (
            200,
            _redirect(f"{origin}/architecture/#repo=good"),
        ),
        f"{origin}/projects/good/": (
            200,
            '<header data-sx-header></header><section class="doc-section">',
        ),
        f"{origin}/bad/": (200, "<html>old site</html>"),
        f"{origin}/bad/spec-delivery/": (200, "<html>old</html>"),
        f"{origin}/projects/bad/": (404, ""),
    }
    monkeypatch.setattr(
        verify_project_pages, "get", lambda url: pages.get(url, (404, ""))
    )
    assert verify_project_pages.check(origin, "projects", "good") == []
    assert len(verify_project_pages.check(origin, "projects", "bad")) == 3
