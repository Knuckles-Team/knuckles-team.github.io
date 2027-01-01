"""Publish the films: their player pages, captions, text versions and the pictures of their version lines.

Everything that belongs to a film is an asset of the release ``film-<version>`` in the repository of its project, and
in no git history. ``site/data/films.json`` lists the films: the project, the tag, the SHA-256 value of the film's
``player.json`` and, while the film shows a version that is not out yet, the ``coming`` entry. ``player.json`` holds
the SHA-256 values of the other files. The build copies the files beside the page, because a release asset answers with
no video type and its address ends after five minutes: a paused film could not go on. See SITE-FRONT-R072.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from html import escape
from pathlib import Path

OWNER = "Knuckles-Team"
LIST = Path(__file__).resolve().parents[1] / "site/data/films.json"
# A tag that begins with "v" would start the package release of a project.
TAG = re.compile(r"film-\d+\.\d+\.\d+")
SIZES = {"large": "final.mp4", "small": "final-720.mp4"}
BESIDE = ("captions.vtt", "poster.jpg", "poster-play.jpg")
# A published site may hold 1 GB in all. The films leave room for the pages.
BUDGET = 800_000_000
NEEDED = ("title", "summary", "seconds", "files", "scenes")


class FilmRefused(Exception):
    """The list or a record is not sound, or released bytes are not the recorded ones."""


def load_list(path: Path = LIST) -> list[dict]:
    """The listed films. Each has a project, a film tag and the digest of its record."""
    entries = json.loads(path.read_text(encoding="utf-8"))["films"]
    for entry in entries:
        name = entry.get("project", "?")
        if not TAG.fullmatch(entry.get("tag", "")):
            raise FilmRefused(f"FILM_LIST_UNSOUND: {name} has no tag film-<version>")
        if not re.fullmatch(r"[0-9a-f]{64}", entry.get("player_sha256", "")):
            raise FilmRefused(f"FILM_LIST_UNSOUND: {name} has no digest of its record")
        if "coming" in entry and set(entry["coming"]) != {"shows", "install"}:
            raise FilmRefused(
                f"FILM_LIST_UNSOUND: coming of {name} needs shows and install"
            )
    if len({entry["project"] for entry in entries}) != len(entries):
        raise FilmRefused("FILM_LIST_UNSOUND: a project is listed twice")
    return entries


def _asset(entry: dict, name: str, digest: str, opener) -> bytes:
    url = f"https://github.com/{OWNER}/{entry['project']}/releases/download/{entry['tag']}/{name}"
    with opener(url, timeout=120) as answer:
        data = answer.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise FilmRefused(f"FILM_CHANGED: {url} is not the recorded file")
    return data


def sizes(film: dict) -> list[str]:
    """The sizes of the film that a page serves. A record with ``served`` keeps the others in its release."""
    return film.get("served", list(SIZES.values()))


def _copied(film: dict) -> list[str]:
    return [*sizes(film), *BESIDE]


def spoken(captions: str) -> str:
    """The words of a captions file in one line."""
    kept = [
        line
        for line in captions.splitlines()
        if line and line != "WEBVTT" and "-->" not in line
    ]
    return re.sub(r"\s+", " ", " ".join(kept)).strip()


def fetch(entry: dict, out: Path, opener=urllib.request.urlopen) -> dict | None:
    """Copy the film of one entry to ``out`` and return its record. None when its release does not exist yet."""
    try:
        record = _asset(entry, "player.json", entry["player_sha256"], opener)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    film = json.loads(record)
    missing = [key for key in NEEDED if not film.get(key)]
    missing += [name for name in _copied(film) if name not in film.get("files", {})]
    if not sizes(film) or not set(sizes(film)) <= set(SIZES.values()):
        missing.append("served")
    if missing:
        raise FilmRefused(
            f"FILM_RECORD_UNSOUND: the record of {entry['project']} lacks {', '.join(missing)}"
        )
    out.mkdir(parents=True, exist_ok=True)
    for name in _copied(film):
        (out / name).write_bytes(
            _asset(entry, name, film["files"][name]["sha256"], opener)
        )
    captions = spoken((out / "captions.vtt").read_text(encoding="utf-8"))
    if captions != " ".join(scene["said"] for scene in film["scenes"]):
        raise FilmRefused(
            f"FILM_RECORD_UNSOUND: captions and text version of {entry['project']} differ"
        )
    return film


def version_lines(name: str, coming: dict | None) -> list[str]:
    """The line about versions. It comes from ``coming`` in the list and ends with that entry."""
    if not coming:
        return []
    return [
        f"This film shows {name} {coming['shows']}, which is coming next.",
        f"What you can install today: {coming['install']}.",
    ]


def version_picture(name: str, coming: dict | None) -> str:
    """The version line as a picture, so that a README needs no edit of its own when the release is out."""
    lines = version_lines(name, coming) or [
        "This film shows what you can install today."
    ]
    height = 24 + 26 * len(lines)
    text = "".join(
        f'<text x="240" y="{33 + 26 * n}" text-anchor="middle">{escape(line)}</text>'
        for n, line in enumerate(lines)
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 {height}" width="480" height="{height}" role="img">'
        f"<title>{escape(' '.join(lines))}</title>"
        f'<rect width="480" height="{height}" rx="12" fill="#fff1cf"/>'
        f'<g font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif" font-size="17" fill="#3b2a05">{text}</g></svg>\n'
    )


def _seconds(value: int) -> str:
    return f"{value // 60} min {value % 60} s"


def page(film: dict) -> str:
    """The player with the version line above it and the whole film as text below it."""
    line = " ".join(version_lines(film["name"], film["coming"]))
    notice = f'<p class="film-version">{escape(line)}</p>' if line else ""
    scenes = "".join(
        f'<li><h3>{escape(s["title"])}</h3><p class="film-seen">{escape(s["seen"])}</p>'
        f"<blockquote><p>{escape(s['said'])}</p></blockquote></li>"
        for s in film["scenes"]
    )
    served = sizes(film)
    small, best = served[-1], served[0]
    narrow = (
        f'<source src="{small}" type="video/mp4" media="(max-width: 800px)">'
        if small != best
        else ""
    )
    return (
        f'<div class="hub-page-head"><h1>{escape(film["title"])}</h1><p class="hub-lede">{escape(film["summary"])}</p>{notice}</div>'
        '<section class="hub-section film" aria-label="Film">'
        '<video controls playsinline preload="metadata" poster="poster.jpg" width="1920" height="1080">'
        f'{narrow}<source src="{best}" type="video/mp4">'
        '<track kind="captions" src="captions.vtt" srclang="en" label="English">'
        f'<a href="{best}">Download the film</a></video>'
        f'<p class="film-facts">{_seconds(film["seconds"])}, with voice. The words are in the picture. '
        f'<a href="#text">Read the film as text</a> · <a href="{small}" download>{"Small file" if narrow else "Download"} ({film["files"][small]["bytes"] // 1_000_000} MB)</a> · '
        f'<a href="{escape(film["about"])}" target="_self">More about {escape(film["name"])}</a></p></section>'
        f'<section class="hub-section"><h2 id="text">The film as text</h2><ol class="film-text">{scenes}</ol></section>'
    )


def card(project: str, film: dict) -> str:
    return (
        f'<li class="film-card lift"><a href="/videos/{escape(project)}/" target="_self">'
        f'<img src="/videos/{escape(project)}/poster-play.jpg" alt="" width="960" height="540" loading="lazy">'
        f"<h3>{escape(film['title'])}</h3></a><p>{escape(film['summary'])}</p></li>"
    )


def publish(registry: dict, out: Path, entries=None, fetcher=fetch) -> dict[str, dict]:
    """Write the files of every released film below ``out/videos`` and return the films by project id."""
    films: dict[str, dict] = {}
    size = 0
    about = {p["id"]: f"/projects/{p['id']}/" for p in registry["projects"]}
    about |= {c["id"]: f"/connectors/{c['id']}/" for c in registry["connectors"]}
    names = {p["id"]: p["name"] for p in registry["projects"] + registry["connectors"]}
    for entry in load_list() if entries is None else entries:
        project = entry["project"]
        if project not in names:
            raise FilmRefused(f"FILM_LIST_UNSOUND: {project} is not in the registry")
        target = out / "videos" / project
        film = fetcher(entry, target)
        if film is None:
            print(
                f"films: {project} has no release {entry['tag']} yet; no page",
                file=sys.stderr,
            )
            continue
        size += sum(film["files"][item]["bytes"] for item in _copied(film))
        if size > BUDGET:
            raise FilmRefused(
                f"FILM_BUDGET: with {project} the films hold {size} bytes, more than {BUDGET}"
            )
        name, coming = names[project], entry.get("coming")
        (target / "version.svg").write_text(
            version_picture(name, coming), encoding="utf-8"
        )
        films[project] = {
            **film,
            "name": name,
            "coming": coming,
            "about": about[project],
        }
    return films
