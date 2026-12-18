#!/usr/bin/env python3
"""Build the organization-wide public HTML index from owner-native specs.

Only committed files in public GitHub checkouts are read. No workspace
manifest, private draft repository, deployment inventory, or live service is
needed. The output is a point-in-time snapshot, not a live CI status feed.
"""

from __future__ import annotations

import argparse
import functools
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any

try:
    from .requirement_progress import progress, requirement_rows
except ImportError:  # direct script invocation from the workflow
    from requirement_progress import progress, requirement_rows

try:  # the register and its renderer belong to the organization repository (ORG-AUTH); the build puts its scripts on the path
    from authority_register import register_summary
except ImportError:

    def register_summary(register: Any) -> str:
        return "<p>The register is rendered by the organization repository's tooling when the build can reach it.</p>"


try:
    from .site_tokens import token_css
except ImportError:  # direct script invocation from the workflow
    from site_tokens import token_css


def default_token_block() -> str:
    """The verified token block from the pinned package (ORG-FRONT-R018.1)."""
    return token_css()


REPOS = (
    ".github",
    "knuckles-team.github.io",
    "medulla",
    "scion-sdk",
    "meristem",
    "arbora",
    "overstory",
    "repository-manager",
    "pipelines",
    "tuig",
    "emerald-exchange",
    "tunnel-manager",
    "universal-skills",
    "skill-graphs",
    "axil",
)
# Canonical repositories whose Pages site serves /spec-delivery/.
SPEC_DELIVERY_PAGES = (
    "medulla",
    "scion-sdk",
    "meristem",
    "arbora",
    "overstory",
    "tuig",
    "axil",
)
V1_DELIVERY = frozenset(
    {
        "UNKNOWN",
        "SPECIFIED",
        "BUILDING",
        "BUILT",
        "LANDED",
        "CLOSED",
        "DEFERRED",
        "REJECTED",
    }
)
V2_DELIVERY = frozenset({"SPECIFIED", "LANDED", "VERIFIED", "RETIRED"})
DELIVERY = V1_DELIVERY | V2_DELIVERY
ACCEPTANCE = frozenset({"NOT_AUDITED", "PENDING", "ACCEPTED", "FAILED"})
SHA = re.compile(r"[0-9a-f]{40}\Z")
PUBLIC_URL = re.compile(
    r"https://github\.com/Knuckles-Team/[A-Za-z0-9_.-]+/(?:commit|pull|actions|issues)/[^\s]+\Z"
)


class StatusUncomputable(Exception):
    """The spec-status generator could not compute a repository's status.

    A tooling fault is reported as this typed finding and fails the render;
    it never becomes UNKNOWN for a whole repository, so the workflow keeps
    the last deployed page instead of publishing a guess.
    """

    def __init__(self, repo: str, reason: str) -> None:
        super().__init__(f"status-uncomputable: {repo}: {reason}")
        self.repo = repo
        self.reason = reason


def git(repo: Path, *args: str) -> str:
    process = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return process.stdout


def on_main(repo: Path, commit: str) -> bool:
    """True when the commit is an ancestor of the fetched default branch."""
    return (
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "merge-base",
                "--is-ancestor",
                commit,
                "refs/remotes/origin/main",
            ],
            check=False,
            capture_output=True,
        ).returncode
        == 0
    )


def read_status_documents(repo: Path, head: str) -> dict[str, dict]:
    """Schema version 2 status documents at ``head``, computed at read time.

    The map comes from ``generate_at`` in the pipelines repository: it clones
    the source into a throwaway directory and never writes the source. The
    import stays inside the function so test collection and ``--help`` never
    need the pipelines package. A path key with no spec directory is absent.
    """
    from pipelines_hooks.specs.generator import generate_at

    return generate_at(str(repo), head)


@functools.cache
def generator_commit() -> str:
    """The pipelines checkout HEAD the status documents were computed with.

    Empty when the generator package is not importable or its checkout
    carries no Git metadata; the page then states only the computed head.
    """
    try:
        import pipelines_hooks

        root = Path(pipelines_hooks.__file__).resolve().parents[1]
        return git(root, "rev-parse", "HEAD").strip()
    except (ImportError, OSError, TypeError, subprocess.CalledProcessError):
        return ""


def committed_specs(
    repo: Path, owner_repo: str
) -> tuple[tuple[str, str], list[dict[str, Any]]]:
    """Read HEAD blobs only, so dirty worktrees cannot create false claims.

    The manifests are computed at read time by the pipelines generator at
    the repository's HEAD; a committed status.json is never read. A spec
    directory without requirements rows produces no document and stays off
    the page. The revision names the computed head and the generator
    commit used, so every claim on the page carries its evidence.
    """
    revision = git(repo, "rev-parse", "HEAD").strip()
    try:
        documents = read_status_documents(repo, revision)
    except Exception as error:
        # read_status_documents only imports and invokes the generator; every
        # failure there (missing package, shallow history, git errors) is a
        # tooling fault, reported as a typed finding instead of a traceback.
        raise StatusUncomputable(owner_repo, str(error)) from error
    rows: list[dict[str, Any]] = []
    for key in sorted(documents):
        slug = Path(key).parent.name
        if slug.startswith("_"):
            continue
        document = documents[key]
        row = evaluate_status(owner_repo, slug, key, document)
        row["requirements"] = requirement_rows(
            owner_repo, document, valid_evidence, lambda sha: on_main(repo, sha)
        )
        if document.get("schema_version") == 2:
            demote_v2(row)
        rows.append(row)
    return (revision, generator_commit()), rows


def demote_v2(row: dict[str, Any]) -> None:
    """A spec-level LANDED or VERIFIED claim must survive its own rows."""
    if row["delivery"] not in {"LANDED", "VERIFIED"}:
        return
    failed = [item for item in row["requirements"] if item["state"] == "UNKNOWN"]
    if failed:
        row["delivery"] = "UNKNOWN"
        row["problem"] = (
            f"{len(failed)} requirement claim(s) lack proof: {failed[0]['problem']}"
        )
    elif row["delivery"] == "VERIFIED":
        row["acceptance"] = "ACCEPTED"


def valid_evidence(item: Any) -> bool:
    return (
        isinstance(item, dict)
        and item.get("kind")
        in {
            "merged_head",
            "implementation",
            "branch",
            "pr",
            "test",
            "consumer",
            "release",
            "decision",
        }
        and item.get("result") in {"passed", "failed"}
        and isinstance(item.get("commit"), str)
        and SHA.fullmatch(item["commit"]) is not None
        and isinstance(item.get("url"), str)
        and PUBLIC_URL.fullmatch(item["url"]) is not None
    )


def evaluate_status_v2(row: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    spec_id = manifest.get("spec_id")
    ids = manifest.get("requirement_ids")
    if not isinstance(spec_id, str) or not spec_id.strip():
        row["problem"] = "Missing spec_id"
        return row
    row["spec_id"] = spec_id
    if not isinstance(ids, list) or not all(isinstance(v, str) for v in ids):
        row["problem"] = "Invalid requirement_ids"
        return row
    row["requirement_ids"] = ids
    if manifest.get("delivery_state") not in V2_DELIVERY:
        row["problem"] = "Unsupported spec delivery_state"
        return row
    row["delivery"] = manifest["delivery_state"]
    return row


def evaluate_status(
    repo: str,
    slug: str,
    spec_path: str,
    manifest: dict[str, Any] | None,
    problem: str = "",
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "repo": repo,
        "slug": slug,
        "spec_path": spec_path,
        "spec_id": slug,
        "requirement_ids": [],
        "delivery": "UNKNOWN",
        "acceptance": "NOT_AUDITED",
        "evidence": [],
        "requirements": [],
        "problem": problem,
    }
    if manifest is None:
        return row
    version = manifest.get("schema_version")
    if version not in {1, 2} or manifest.get("owner_repo") != repo:
        row["problem"] = "Unsupported schema version or owner mismatch"
        return row
    if version == 2:
        return evaluate_status_v2(row, manifest)
    spec_id = manifest.get("spec_id")
    requirement_ids = manifest.get("requirement_ids")
    delivery = manifest.get("delivery_state")
    acceptance = manifest.get("acceptance_state")
    evidence = manifest.get("evidence")
    if not isinstance(spec_id, str) or not spec_id.strip():
        row["problem"] = "Missing spec_id"
        return row
    row["spec_id"] = spec_id
    if not isinstance(requirement_ids, list) or not all(
        isinstance(v, str) for v in requirement_ids
    ):
        row["problem"] = "Invalid requirement_ids"
        return row
    row["requirement_ids"] = requirement_ids
    if (
        delivery not in V1_DELIVERY
        or acceptance not in ACCEPTANCE
        or not isinstance(evidence, list)
    ):
        row["problem"] = "Unknown state or malformed evidence array"
        return row
    if not all(valid_evidence(item) for item in evidence):
        row["problem"] = "Evidence needs a public URL, full commit SHA, kind and result"
        return row
    row["evidence"] = evidence
    passed = [item for item in evidence if item["result"] == "passed"]
    merged = [
        item
        for item in passed
        if item["kind"] == "merged_head"
        and item["url"]
        == f"https://github.com/Knuckles-Team/{repo}/commit/{item['commit']}"
    ]
    merged_shas = {item["commit"] for item in merged}
    if delivery in {"LANDED", "CLOSED"} and not merged:
        row["problem"] = (
            "Landed or closed claim lacks an exact public merged-head commit"
        )
        delivery = "UNKNOWN"
    elif delivery in {"BUILDING", "BUILT"} and not any(
        item["kind"] in {"implementation", "branch", "pr", "merged_head"}
        for item in passed
    ):
        row["problem"] = "Build claim lacks public implementation evidence"
        delivery = "UNKNOWN"
    elif delivery in {"DEFERRED", "REJECTED"} and not any(
        item["kind"] == "decision" for item in passed
    ):
        row["problem"] = "Disposition lacks a public decision record"
        delivery = "UNKNOWN"
    row["delivery"] = delivery
    if acceptance == "ACCEPTED":
        kinds = {item["kind"] for item in passed if item["commit"] in merged_shas}
        if (
            delivery not in {"LANDED", "CLOSED"}
            or "test" not in kinds
            or not ({"consumer", "release"} & kinds)
        ):
            row["problem"] = (
                "Acceptance lacks merged-head test and consumer or release proof"
            )
            acceptance = "NOT_AUDITED"
    elif acceptance == "FAILED" and not any(
        item["kind"] == "test" and item["result"] == "failed" for item in evidence
    ):
        row["problem"] = "Failed acceptance lacks a public failed test result"
        acceptance = "NOT_AUDITED"
    row["acceptance"] = acceptance
    return row


def breakdown(done: dict[str, int]) -> str:
    return (
        f"SPECIFIED {done['specified']} · LANDED {done['landed']} · "
        f"VERIFIED {done['verified']} · RETIRED {done['retired']}"
        + (f" · UNKNOWN {done['unknown']}" if done["unknown"] else "")
    )


def open_count(row: dict[str, Any]) -> int:
    """How many requirements of a specification are still open."""
    return sum(
        1
        for item in row["requirements"]
        if item["state"] not in {"LANDED", "VERIFIED", "CLOSED", "RETIRED"}
    )


def progress_cell(row: dict[str, Any]) -> str:
    """Delivered count, percentage, and the requirements still open."""
    done = progress(row["requirements"])
    remaining = "".join(
        f"<li><code>{escape(item['id'])}</code> {escape(item['state'])}"
        f"{' — ' + escape(item['title']) if item['title'] else ''}"
        f"{' (' + escape(item['problem']) + ')' if item['problem'] else ''}</li>"
        for item in row["requirements"]
        if item["state"] not in {"LANDED", "VERIFIED", "CLOSED", "RETIRED"}
    )
    detail = (
        f"<details><summary>{done['total'] - done['delivered']} open</summary>"
        f"<ul>{remaining}</ul></details>"
        if remaining
        else ""
    )
    return (
        f'<progress max="{done["total"] or 1}" value="{done["delivered"]}"></progress> '
        f"{done['delivered']}/{done['total']} ({done['percent']}%)"
        f"<br><small>{breakdown(done)}</small>{detail}"
    )


def repo_summary(rows: list[dict[str, Any]]) -> str:
    """One line per repository plus the organization total."""
    lines = []
    everything: list[dict[str, str]] = []
    for repo in REPOS:
        owned = [
            item for row in rows if row["repo"] == repo for item in row["requirements"]
        ]
        if not owned:
            continue
        everything.extend(owned)
        done = progress(owned)
        lines.append(
            f'<tr><td data-label="Repository">{escape(repo)}</td>'
            f'<td data-label="Specified">{done["specified"]}</td>'
            f'<td data-label="Landed">{done["landed"]}</td>'
            f'<td data-label="Verified">{done["verified"]}</td>'
            f'<td data-label="Retired">{done["retired"]}</td>'
            f'<td data-label="Unknown">{done["unknown"]}</td>'
            f'<td data-label="Delivered (landed + verified)">{done["delivered"]}</td>'
            f'<td data-label="Active requirements">{done["total"]}</td>'
            f'<td data-label="Complete">{done["percent"]}%</td></tr>'
        )
    done = progress(everything)
    lines.append(
        f'<tr><th data-label="Repository">All repositories</th>'
        f'<th data-label="Specified">{done["specified"]}</th>'
        f'<th data-label="Landed">{done["landed"]}</th>'
        f'<th data-label="Verified">{done["verified"]}</th>'
        f'<th data-label="Retired">{done["retired"]}</th>'
        f'<th data-label="Unknown">{done["unknown"]}</th>'
        f'<th data-label="Delivered (landed + verified)">{done["delivered"]}</th>'
        f'<th data-label="Active requirements">{done["total"]}</th>'
        f'<th data-label="Complete">{done["percent"]}%</th></tr>'
    )
    return (
        "<table><thead><tr><th>Repository</th><th>Specified</th><th>Landed</th><th>Verified</th>"
        "<th>Retired</th><th>Unknown</th><th>Delivered (landed + verified)</th>"
        "<th>Active requirements</th><th>Complete</th></tr></thead>"
        f"<tbody>{''.join(lines)}</tbody></table>"
    )


def committed_register() -> list[dict[str, Any]]:
    """The committed duplicate-authority register entries; absent means empty."""
    path = (
        Path(__file__).resolve().parents[1]
        / "specs/crossrepo-authority-governance/authority-register.json"
    )
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    entries = document.get("entries") if isinstance(document, dict) else None
    if not isinstance(entries, list):
        return []
    return [entry for entry in entries if isinstance(entry, dict)]


def render(
    revisions: dict[str, str | tuple[str, str]],
    rows: list[dict[str, Any]],
    source_time: str = "unknown",
    register: list[dict[str, Any]] | None = None,
    token_block: str | None = None,
) -> str:
    delivery_counts = Counter(row["delivery"] for row in rows)
    acceptance_counts = Counter(row["acceptance"] for row in rows)
    block = token_block if token_block is not None else default_token_block()

    def badge(state: str) -> str:
        return f'<span class="badge {escape(state.lower())}">{escape(state.replace("_", " "))}</span>'

    body: list[str] = []
    for row in sorted(rows, key=lambda value: (value["repo"], value["spec_id"])):
        repo = escape(row["repo"])
        spec_url = f"https://github.com/Knuckles-Team/{repo}/blob/main/{escape(row['spec_path'])}"
        proof = " ".join(
            f'<a href="{escape(item["url"], quote=True)}">{escape(item["kind"])}</a>'
            for item in row["evidence"]
        )
        issue = (
            f'<span class="issue">{escape(row["problem"])}</span>'
            if row["problem"]
            else ""
        )
        body.append(
            f'<tr data-repo="{repo}" data-delivery="{escape(row["delivery"])}" data-acceptance="{escape(row["acceptance"])}" data-open="{open_count(row)}">'
            f'<td data-label="Specification"><a href="{spec_url}">{escape(row["spec_id"])}</a></td>'
            f'<td data-label="Owner">{repo}</td>'
            f'<td data-label="Delivery">{badge(row["delivery"])}</td>'
            f'<td data-label="Acceptance">{badge(row["acceptance"])}</td>'
            f'<td data-label="Requirements delivered">{progress_cell(row)}</td>'
            f'<td data-label="Public evidence / issue">{proof}{issue}</td></tr>'
        )

    def revision_item(repo: str, revision: str | tuple[str, str]) -> str:
        head, generator = revision if isinstance(revision, tuple) else (revision, "")
        item = (
            f'<li><a href="https://github.com/Knuckles-Team/{escape(repo)}'
            f'/commit/{escape(head[:12])}">{escape(repo)} @ {escape(head[:12])}</a>'
        )
        if generator:
            item += (
                " computed with "
                f'<a href="https://github.com/Knuckles-Team/pipelines/commit/'
                f'{escape(generator[:12])}">generator {escape(generator[:12])}</a>'
            )
        return f"{item}</li>"

    source_rows = "".join(
        revision_item(repo, revision) for repo, revision in revisions.items()
    )
    count_text = ", ".join(
        f"{state}: {delivery_counts[state]}"
        for state in sorted(DELIVERY)
        if delivery_counts[state]
    )
    accept_text = ", ".join(
        f"{state}: {acceptance_counts[state]}"
        for state in sorted(ACCEPTANCE)
        if acceptance_counts[state]
    )
    register_section = ""
    if register is not None:
        register_section = (
            "<h2>Authority register</h2>"
            "<p>Cross-repository duplicate-authority decisions from the "
            "organization register. An entry with no authority yet is shown "
            "as unresolved and never as accepted.</p>"
            f"{register_summary(register)}"
        )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Arbora public specification status</title>
<style>
{block}
:root {{ color-scheme: light dark; }}
:root[data-theme=dark] {{ color-scheme: dark; }}
@media (prefers-color-scheme:dark) {{ :root:not([data-theme=light]) {{ color-scheme: dark; }} }}
* {{ box-sizing: border-box; }}
body {{ margin: 0 auto; max-width: 100rem; padding: var(--space-6) var(--space-4); background: var(--background); color: var(--foreground); font-family: system-ui, sans-serif; font-size: var(--text-body); line-height: var(--text-body-leading); }}
h1 {{ font-size: var(--text-display); line-height: var(--text-display-leading); margin: 0 0 var(--space-4); }}
h2 {{ font-size: var(--text-heading); line-height: var(--text-heading-leading); margin: var(--space-8) 0 var(--space-3); }}
p {{ max-width: var(--measure-reading); }}
a {{ color: var(--status-info); text-underline-offset: 2px; }}
a:hover {{ color: var(--ring); }}
a:focus-visible {{ outline: 3px solid var(--ring); outline-offset: 2px; border-radius: var(--radius-control); }}
table {{ width: 100%; border-collapse: collapse; margin: var(--space-3) 0; }}
th,td {{ padding: var(--space-2) var(--space-3); border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }}
th {{ position: sticky; top: 0; background: var(--card); font-size: var(--text-ui); }}
.badge {{ border: 1px solid var(--border); border-radius: var(--radius-control); padding: 0 var(--space-1); white-space: nowrap; }}
.accepted,.landed,.closed {{ border-color: var(--status-success); }}
.verified {{ border-color: var(--status-success); }}
.failed,.rejected {{ border-color: var(--destructive); }}
.issue {{ display: block; color: var(--destructive); }}
progress {{ width: 6rem; accent-color: var(--primary); }}
details ul {{ margin: var(--space-1) 0; padding-left: var(--space-4); }}
summary {{ min-height: var(--target-comfortable); padding-block: var(--space-2); }}
label {{ display: inline-block; margin: var(--space-1) var(--space-4) var(--space-1) 0; }}
input,select {{ font: inherit; padding: var(--space-1) var(--space-2); min-height: var(--target-comfortable); border: 1px solid var(--border); border-radius: var(--radius-control); background: var(--card); color: var(--foreground); }}
input:focus-visible,select:focus-visible {{ outline: 3px solid var(--ring); outline-offset: 2px; }}
@media(min-width:1500px) {{ body {{ max-width: 120rem; }} }}
@media(max-width:760px) {{
table thead {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }}
table tbody, table tr, table td, table tbody th {{ display: block; }}
table tr {{ border: 1px solid var(--border); border-radius: var(--radius-control); background: var(--card); padding: var(--space-3); margin-bottom: var(--space-3); box-shadow: var(--elevation-1); }}
table td, table tbody th {{ border: 0; padding: var(--space-1) 0; }}
table td::before, table tbody th::before {{ content: attr(data-label); display: block; font-size: var(--text-meta); line-height: var(--text-meta-leading); color: var(--muted-foreground); }}
label {{ display: block; margin: var(--space-2) 0; }}
input,select {{ width: 100%; }}
input[type=checkbox] {{ width: auto; min-height: 0; }}
}}
</style></head><body>
<main><p><a href="./">Arbora ecosystem</a> · <a href="https://github.com/Knuckles-Team/.github/blob/main/CONTRIBUTING.md">Contribute</a></p><h1>Arbora public specification status</h1>
<p>Snapshot through {escape(source_time)} from the committed <code>specs/</code> revisions listed below in the public repositories. The repository specs and linked CI results are the evidence; source presence alone cannot establish completion.</p>
<p><strong>{len(rows)} specs</strong> · Delivery: {escape(count_text)} · Acceptance: {escape(accept_text)}</p>
<h2>Requirement delivery</h2>
<p>A requirement counts as delivered (LANDED or VERIFIED) only when its status entry cites an implementing commit in <code>landed_in</code> that is on the owner repository's default branch; VERIFIED also needs <code>verified_by</code> test ids. RETIRED requirements are closed and leave the percentage. Everything else is still open, whatever its label.</p>
{repo_summary(rows)}
<h2>Specifications</h2>
<p>To find work ready for contributors, open a specification's remaining requirements below. Each linked owner spec supplies its design, tasks, test contract, and a <code>requirements.md</code> that defines every ID.</p>
<details><summary>State legend and evidence rules</summary>
<p><strong>Delivery (schema version 2):</strong> SPECIFIED = build contract published, not built; LANDED = at least one <code>landed_in</code> commit is on the owner's default branch; VERIFIED = landed and at least one <code>verified_by</code> test id is recorded; RETIRED = closed without delivery, excluded from the percentage. Percent delivered = (LANDED + VERIFIED) / (all requirements minus RETIRED). A claim whose evidence fails (for example a commit not on the default branch) is shown as UNKNOWN with the reason and does not count. Older version 1 manifests (BUILDING, BUILT, CLOSED, DEFERRED, REJECTED, merged-head evidence) are still read.</p>
<p><strong>Acceptance:</strong> NOT AUDITED = no verified acceptance decision; PENDING = review is open; ACCEPTED = merged-head tests plus consumer or release proof at the same commit (version 1) or a spec whose requirements are all proven and VERIFIED (version 2); FAILED = linked failed test. Delivery and acceptance are independent.</p>
<p>This report validates the shape of public evidence and exact commit references. Human reviewers must still evaluate whether linked tests satisfy every requirement.</p></details>
<label>Search <input id="search" type="search" placeholder="Spec, repo, requirement"></label>
<label>Repository <select id="repo"><option value="">All</option>{"".join(f'<option value="{escape(repo)}">{escape(repo)}</option>' for repo in REPOS)}</select></label>
<label>Delivery <select id="delivery"><option value="">All</option>{"".join(f"<option>{escape(s)}</option>" for s in sorted(DELIVERY))}</select></label>
<label>Acceptance <select id="acceptance"><option value="">All</option>{"".join(f"<option>{escape(s)}</option>" for s in sorted(ACCEPTANCE))}</select></label>
<label><input id="open" type="checkbox"> Only specifications with open requirements</label>
<p id="visible" aria-live="polite"></p>
<table><thead><tr><th>Specification</th><th>Owner</th><th>Delivery</th><th>Acceptance</th><th>Requirements delivered</th><th>Public evidence / issue</th></tr></thead><tbody>{"".join(body)}</tbody></table>
{register_section}
<details><summary>Source revisions</summary><ul>{source_rows}</ul></details></main>
<script>
const controls = ['search','repo','delivery','acceptance'].map(id => document.getElementById(id));
const openOnly = document.getElementById('open');
if (new URLSearchParams(location.search).get('open') === '1' || location.hash === '#open') openOnly.checked = true;
function filter() {{ let count = 0; for (const row of document.querySelectorAll('tbody tr')) {{
  const show = row.textContent.toLowerCase().includes(controls[0].value.toLowerCase()) &&
    (!controls[1].value || row.dataset.repo === controls[1].value) &&
    (!controls[2].value || row.dataset.delivery === controls[2].value) &&
    (!controls[3].value || row.dataset.acceptance === controls[3].value) &&
    (!openOnly.checked || Number(row.dataset.open) > 0);
  row.hidden = !show; if (show) count++;
}} document.getElementById('visible').textContent = `${{count}} matching specs`; }}
controls.concat([openOnly]).forEach(control => control.addEventListener('input', filter)); filter();
</script></body></html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--checkouts-root",
        type=Path,
        help="Directory containing the public repository checkouts",
    )
    parser.add_argument(
        "--repo",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="Explicit public checkout; repeat for each repository",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="HTML output path (for the organization hub: site/spec-status.html)",
    )
    parser.add_argument(
        "--token-css",
        type=Path,
        help="Render with a provided token CSS file; the default fetches the "
        "pinned design-token package and verifies it against the lock",
    )
    args = parser.parse_args()
    paths: dict[str, Path] = {}
    if args.checkouts_root:
        paths = {name: args.checkouts_root / name for name in REPOS}
    for item in args.repo:
        if "=" not in item:
            parser.error("--repo must be NAME=PATH")
        name, path = item.split("=", 1)
        if name not in REPOS:
            parser.error(f"unknown repository {name}")
        paths[name] = Path(path)
    if not paths:
        parser.error("provide --checkouts-root or at least one --repo NAME=PATH")
    revisions: dict[str, tuple[str, str]] = {}
    source_times: list[datetime] = []
    rows: list[dict[str, Any]] = []
    for name in REPOS:
        if name not in paths:
            continue
        path = paths[name]
        if not (path / ".git").exists():
            parser.error(f"not a Git checkout: {path}")
        try:
            revision, found = committed_specs(path, name)
        except StatusUncomputable as finding:
            print(f"error: {finding}", file=sys.stderr)
            return 1
        revisions[name] = revision
        source_times.append(
            datetime.fromisoformat(
                git(path, "show", "-s", "--format=%cI", "HEAD").strip()
            )
        )
        rows.extend(found)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    source_time = max(source_times).astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
    token_block = args.token_css.read_text(encoding="utf-8") if args.token_css else None
    args.output.write_text(
        render(
            revisions,
            rows,
            source_time,
            register=committed_register(),
            token_block=token_block,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {args.output}: {len(rows)} committed public specs", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
