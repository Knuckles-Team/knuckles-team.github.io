"""Split the generated status report into pages that each fit one fetch (SITE-FRONT-R018).

The report is one long table of specifications. The front page keeps the totals, the delivery
table, the evidence rules and a link for every repository. Each repository gets its own page
with its rows, the filters and the script that drives them; a repository with many rows is
split into numbered pages. Standard library only.
"""

from __future__ import annotations

import html as htmllib
import re

# One page of rows stays well under what a text fetch returns (20000 characters).
PAGE_TEXT_LIMIT = 9000

ROW = re.compile(
    r'(<tr data-repo="([^"]*)"[^>]*>.*?</tr>)(?=<tr data-repo|</tbody>)', re.DOTALL
)


def slug(repo: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", repo.lower()).strip("-")


def _text_len(fragment: str) -> int:
    """The text a fetch returns: the words plus the address of every link."""
    addresses = sum(len(a) for a in re.findall(r'href="([^"]*)"', fragment))
    return addresses + len(htmllib.unescape(re.sub(r"<[^>]+>", "", fragment)))


def _between(text: str, start: str, end: str) -> str:
    i = text.index(start)
    return text[i : text.index(end, i)]


def split(report: str, numbers: dict | None = None) -> dict[str, str]:
    """Pages by path: ``status/index.html`` and ``status/<repository>/index.html``."""
    main_start = report.index("<main>")
    main_end = report.index("</main>")
    before, main, after = (
        report[:main_start],
        report[main_start + len("<main>") : main_end],
        report[main_end + len("</main>") :],
    )
    script_match = re.search(r"<script>.*?</script>", after, re.DOTALL)
    script = script_match.group(0) if script_match else ""
    rest = after.replace(script, "", 1)

    intro = main[: main.index("<h2>Specifications</h2>")]
    if numbers is not None:
        # SITE-FRONT-R061: the totals come from the one numbers document, which covers every scanned repository.
        import site_numbers

        head, _, _ = intro.partition("<h2>Requirement delivery</h2>")
        head = re.sub(
            r"<p><strong>(\d+) specs</strong>",
            r"<p>Read in detail below: <strong>\1 specs</strong>",
            head,
            count=1,
        )
        intro = head + site_numbers.status_block(numbers)
    legend = _between(main, "<details><summary>State legend", "<label>Search")
    controls = _between(main, "<label>Search", "<table>")
    tail = main[main.index("<h2>Authority register</h2>") :]
    rows = [(m.group(2), m.group(1)) for m in ROW.finditer(main)]
    head = "<thead><tr><th>Specification</th><th>Owner</th><th>Delivery</th><th>Acceptance</th><th>Requirements delivered</th><th>Public evidence / issue</th></tr></thead>"

    by_repo: dict[str, list[str]] = {}
    for repo, row in rows:
        by_repo.setdefault(repo, []).append(row)

    pages: dict[str, str] = {}
    index_links = []
    for repo, repo_rows in by_repo.items():
        chunks: list[list[str]] = [[]]
        size = 0
        for row in repo_rows:
            n = _text_len(row)
            if chunks[-1] and size + n > PAGE_TEXT_LIMIT:
                chunks.append([])
                size = 0
            chunks[-1].append(row)
            size += n
        open_specs = sum(
            1 for r in repo_rows if re.search(r'data-open="[1-9]', r.split(">", 1)[0])
        )
        names = []
        for number, chunk in enumerate(chunks, 1):
            suffix = "" if number == 1 else f"-{number}"
            path = f"status/{slug(repo)}{suffix}/index.html"
            names.append((f"/status/{slug(repo)}{suffix}/", len(chunk)))
            nav = (
                '<p><a href="/status/">Delivery status</a>'
                + (f" · page {number} of {len(chunks)}" if len(chunks) > 1 else "")
                + "</p>"
            )
            body = (
                f"{nav}<h1>Specification status: {htmllib.escape(repo)}</h1>"
                f"<p>{len(repo_rows)} specifications, {open_specs} with open requirements. "
                'The totals and the evidence rules are on the <a href="/status/">delivery status page</a>.</p>'
                f"{legend}{controls}<table>{head}<tbody>{''.join(chunk)}</tbody></table>"
            )
            page = f"{before}<main>{body}</main>{script}{rest}"
            page = re.sub(
                r"<title>.*?</title>",
                f"<title>Specification status: {htmllib.escape(repo)}</title>",
                page,
                count=1,
            )
            pages[path] = page
        links = ", ".join(
            f'<a href="{u}">{htmllib.escape(repo)}{"" if i == 0 else f" (page {i + 1})"}</a>'
            for i, (u, _) in enumerate(names)
        )
        index_links.append(
            f"<li>{links}: {len(repo_rows)} specifications, {open_specs} with open requirements"
            f' (<a href="{names[0][0]}?open=1">only the open ones</a>)</li>'
        )

    listing = (
        '<h2 id="open-work">Specifications by repository</h2>'
        "<p>Each repository has its own page, with its specifications, their open requirements and filters. "
        "To find work waiting for a contributor, follow the open-ones link of a repository.</p>"
        f"<ul>{''.join(index_links)}</ul>"
    )
    index_main = f"{intro}{listing}{legend}{tail}"
    pages["status/index.html"] = f"{before}<main>{index_main}</main>{rest}"
    return pages
