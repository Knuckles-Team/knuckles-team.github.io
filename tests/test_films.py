"""A project's film: its page, its card, its text version and the one version line (SITE-FRONT-R072)."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site
import films

REGISTRY = {"projects": [{"id": "alpha", "name": "Alpha"}], "connectors": []}
COMING = {"shows": "2.1.0", "install": "2.0.9"}
LINE = "This film shows Alpha 2.1.0, which is coming next. What you can install today: 2.0.9."
RELEASE = {
    "final.mp4": b"large film",
    "final-720.mp4": b"small film",
    "captions.vtt": b"WEBVTT\n\n00:00.000 --> 00:02.000\nA pot\nis gone.\n",
    "poster.jpg": b"poster",
    "poster-play.jpg": b"poster with a play sign",
}
SCENES = [{"title": "The shop", "seen": "A small shop.", "said": "A pot is gone."}]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _release(**changes) -> tuple[dict, dict[str, bytes]]:
    """A list entry and the assets of its release."""
    record = {
        "title": "Alpha: it finds the pot",
        "summary": "A potter looks for a pot.",
        "seconds": 64,
        "files": {k: {"sha256": _sha(v), "bytes": len(v)} for k, v in RELEASE.items()},
        "scenes": SCENES,
        **changes,
    }
    player = json.dumps(record).encode()
    entry = {"project": "alpha", "tag": "film-1.0.0", "player_sha256": _sha(player)}
    return entry, {**RELEASE, "player.json": player}


def _publish(out: Path, entry: dict, assets: dict[str, bytes], asked=None):
    def opener(url: str, timeout: int = 0):
        if asked is not None:
            asked.append(url)
        name = url.rsplit("/", 1)[1]
        if name not in assets:
            raise urllib.error.HTTPError(url, 404, "not found", {}, None)
        return io.BytesIO(assets[name])

    return films.publish(
        REGISTRY,
        out,
        [entry],
        fetcher=lambda item, target: films.fetch(item, target, opener),
    )


def _videos(published: dict) -> str:
    site = object.__new__(build_site.Site)
    site.registry = {
        "projects": [dict(REGISTRY["projects"][0], video_url="x")],
        "connectors": [],
    }
    return site.videos(published)


@pytest.mark.spec("SITE-FRONT-R072")
def test_a_released_film_gets_its_page_its_card_and_its_version_line(tmp_path):
    asked: list[str] = []
    entry, assets = _release()
    published = _publish(tmp_path, {**entry, "coming": COMING}, assets, asked)
    assert asked[0] == (
        "https://github.com/Knuckles-Team/alpha/releases/download/film-1.0.0/player.json"
    )
    for name, data in RELEASE.items():
        assert (tmp_path / "videos/alpha" / name).read_bytes() == data
    page = films.page(published["alpha"])
    assert LINE in page and page.index(LINE) < page.index("<video")
    picture = (tmp_path / "videos/alpha/version.svg").read_text(encoding="utf-8")
    assert f"<title>{LINE}</title>" in picture
    assert 'media="(max-width: 800px)"' in page and 'kind="captions"' in page
    assert "A pot is gone." in page and "A small shop." in page
    listing = _videos(published)
    assert 'href="/videos/alpha/"' in listing and "No video is published" not in listing


@pytest.mark.spec("SITE-FRONT-R072")
def test_a_film_that_serves_one_size_leaves_the_other_in_its_release(
    tmp_path, monkeypatch
):
    asked: list[str] = []
    entry, assets = _release(served=["final-720.mp4"])
    size = sum(len(data) for data in RELEASE.values()) - len(RELEASE["final.mp4"])
    monkeypatch.setattr(films, "BUDGET", size)  # only what is served counts
    published = _publish(tmp_path, entry, assets, asked)
    assert not any(url.endswith("/final.mp4") for url in asked)
    assert not (tmp_path / "videos/alpha/final.mp4").exists()
    page = films.page(published["alpha"])
    assert page.count("<source") == 1 and 'src="final.mp4"' not in page
    assert 'href="final.mp4"' not in page and "Small file" not in page
    for served in ([], ["audit.jpg"]):
        with pytest.raises(films.FilmRefused, match=r"FILM_RECORD_UNSOUND.*served"):
            _publish(tmp_path, *_release(served=served))


@pytest.mark.spec("SITE-FRONT-R072")
def test_without_a_coming_entry_no_page_speaks_of_a_coming_version(tmp_path):
    published = _publish(tmp_path, *_release())
    picture = (tmp_path / "videos/alpha/version.svg").read_text(encoding="utf-8")
    page = films.page(published["alpha"])
    assert "film-version" not in page
    assert "coming" not in page + picture


@pytest.mark.spec("SITE-FRONT-R072")
def test_a_film_without_a_release_has_no_page(tmp_path, capsys):
    entry, _ = _release()
    assert _publish(tmp_path, entry, {}) == {}
    assert not (tmp_path / "videos/alpha").exists()
    assert "alpha has no release film-1.0.0 yet" in capsys.readouterr().err


@pytest.mark.spec("SITE-FRONT-R072")
def test_a_release_that_lacks_a_recorded_file_stops_the_build(tmp_path):
    entry, assets = _release()
    del assets["final-720.mp4"]
    with pytest.raises(urllib.error.HTTPError):
        _publish(tmp_path, entry, assets)


@pytest.mark.spec("SITE-FRONT-R072")
def test_changed_bytes_and_an_unsound_record_are_refused(tmp_path):
    entry, assets = _release()
    for name in assets:
        with pytest.raises(films.FilmRefused, match="FILM_CHANGED"):
            _publish(tmp_path, entry, {**assets, name: b"other"})
    with pytest.raises(films.FilmRefused, match=r"FILM_RECORD_UNSOUND.*summary"):
        _publish(tmp_path, *_release(summary=""))
    said = [{**SCENES[0], "said": "A pot is found."}]
    with pytest.raises(films.FilmRefused, match=r"FILM_RECORD_UNSOUND.*differ"):
        _publish(tmp_path, *_release(scenes=said))


@pytest.mark.spec("SITE-FRONT-R072")
def test_films_that_fill_the_site_are_refused(tmp_path, monkeypatch):
    size = sum(len(data) for data in RELEASE.values())
    monkeypatch.setattr(films, "BUDGET", size)
    assert _publish(tmp_path, *_release())
    monkeypatch.setattr(films, "BUDGET", size - 1)
    with pytest.raises(films.FilmRefused, match="FILM_BUDGET"):
        _publish(tmp_path, *_release())


@pytest.mark.spec("SITE-FRONT-R072")
@pytest.mark.parametrize(
    "change",
    [
        {"tag": "video-1.0.0"},
        {"tag": "v1.0.0"},
        {"player_sha256": "abc"},
        {"coming": {"shows": "2.1.0"}},
    ],
)
def test_an_unsound_list_is_refused(tmp_path, change):
    path = tmp_path / "films.json"
    entry, _ = _release()
    path.write_text(json.dumps({"films": [entry]}), encoding="utf-8")
    assert films.load_list(path) == [entry]
    path.write_text(json.dumps({"films": [{**entry, **change}]}), encoding="utf-8")
    with pytest.raises(films.FilmRefused, match="FILM_LIST_UNSOUND"):
        films.load_list(path)


@pytest.mark.spec("SITE-FRONT-R072")
def test_the_published_list_is_sound():
    assert [entry["project"] for entry in films.load_list()] == ["arbora", "medulla"]
