# Film seam

Provider: pipelines PIPE-PAGES-R071
Consumer: knuckles-team.github.io SITE-FRONT-R072

## Wire shape

- Everything that belongs to a film is an asset of the immutable release `film-<version>` of its project: `player.json`, `captions.vtt`, `poster.jpg`, `poster-play.jpg`, `final.mp4`, `final-720.mp4`, `audit.jpg` and `digest.json`.
- The tag never begins with `v`. A tag `v*` starts the package release of a project.
- `player.json` holds the title, the summary, the length, the text version and, for each other file, its SHA-256 value and its size.
- `site/data/films.json` of this repository lists the project, the tag, the SHA-256 value of `player.json` and, while the film shows a version that is not out yet, `coming` with `shows` and `install`.
- The build copies the served files to `/videos/<id>/`. This is the one place where a built site holds film bytes; no repository holds them in its history.

## Refusal codes

- `FILM_LIST_UNSOUND`: an entry of the list has no film tag, no digest, a half `coming` entry or an unknown project.
- `FILM_RECORD_UNSOUND`: the record lacks an entry, or its text version differs from the captions.
- `FILM_CHANGED`: the released bytes differ from the recorded value.
- `FILM_BUDGET`: all films together hold more than 800 MB.

## Authoritative types

The release rule is `reference/video-hosting.md` in the pipelines repository. The release belongs to the project that owns the film.

## Test vectors

`tests/test_films.py::test_changed_bytes_and_an_unsound_record_are_refused`, `tests/test_films.py::test_an_unsound_list_is_refused` and `tests/test_films.py::test_films_that_fill_the_site_are_refused`.
