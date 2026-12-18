"""Report claims must be derived from committed public spec metadata."""

import subprocess
from pathlib import Path

import pytest

from scripts.public_spec_report import committed_specs, evaluate_status, render
from tests.theme_fixture import FIXTURE_TOKEN_BLOCK

SHA = "a" * 40
REPO = "arbora"


@pytest.fixture(autouse=True)
def _fixture_token_block(monkeypatch):
    """Keep the render tests network-free: the block comes from the fixture."""
    import scripts.public_spec_report as report

    monkeypatch.setattr(report, "default_token_block", lambda: FIXTURE_TOKEN_BLOCK)


def status(**changes):
    base = {
        "schema_version": 1,
        "spec_id": "GRAPHOS-001",
        "owner_repo": REPO,
        "requirement_ids": ["GRAPHOS-R001"],
        "delivery_state": "SPECIFIED",
        "acceptance_state": "NOT_AUDITED",
        "evidence": [],
    }
    base.update(changes)
    return base


def proof(kind, commit=SHA):
    return {
        "kind": kind,
        "url": f"https://github.com/Knuckles-Team/{REPO}/commit/{commit}",
        "commit": commit,
        "result": "passed",
    }


def test_no_manifest_or_unproven_landing_is_unknown():
    row = evaluate_status(REPO, "one", "specs/one/spec.md", None)
    assert (row["delivery"], row["acceptance"]) == ("UNKNOWN", "NOT_AUDITED")
    row = evaluate_status(
        REPO, "one", "specs/one/spec.md", status(delivery_state="LANDED")
    )
    assert row["delivery"] == "UNKNOWN"
    assert "merged-head" in row["problem"]


def test_acceptance_requires_matching_merged_head_test_and_consumer_or_release():
    row = evaluate_status(
        REPO,
        "one",
        "specs/one/spec.md",
        status(
            delivery_state="LANDED",
            acceptance_state="ACCEPTED",
            evidence=[proof("merged_head"), proof("test")],
        ),
    )
    assert (row["delivery"], row["acceptance"]) == ("LANDED", "NOT_AUDITED")
    row = evaluate_status(
        REPO,
        "one",
        "specs/one/spec.md",
        status(
            delivery_state="LANDED",
            acceptance_state="ACCEPTED",
            evidence=[proof("merged_head"), proof("test"), proof("consumer")],
        ),
    )
    assert (row["delivery"], row["acceptance"]) == ("LANDED", "ACCEPTED")


def test_report_escapes_spec_metadata():
    row = evaluate_status(
        REPO, "one", "specs/one/spec.md", status(spec_id="<script>alert(1)</script>")
    )
    page = render({REPO: SHA}, [row])
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "<script>alert(1)</script>" not in page


def test_uncommitted_manifest_cannot_advance_status(tmp_path: Path):
    # Migrated for read-time status: the fixture carries requirements rows and
    # no committed manifest, and a dirty status.json must not advance the
    # computed state.
    repo = git_source_fixture(tmp_path, land=False)
    (repo / "specs/s/status.json").write_text(
        '{"schema_version": 2, "delivery_state": "VERIFIED"}', encoding="utf-8"
    )
    _, rows = committed_specs(repo, REPO)
    assert len(rows) == 1
    assert (rows[0]["delivery"], rows[0]["acceptance"]) == ("SPECIFIED", "NOT_AUDITED")


def v2_manifest(**changes):
    base = {
        "schema_version": 2,
        "spec_id": "S-001",
        "owner_repo": REPO,
        "delivery_state": "VERIFIED",
        "requirement_ids": ["S-R001", "S-R002"],
        "requirements": [
            {
                "id": "S-R001",
                "title": "a",
                "delivery_state": "VERIFIED",
                "landed_in": ["abc1234"],
                "verified_by": ["tests/t.py::a"],
            },
            {
                "id": "S-R002",
                "title": "b",
                "delivery_state": "RETIRED",
                "landed_in": [],
                "verified_by": [],
            },
        ],
    }
    base.update(changes)
    return base


def test_v2_manifest_is_read_natively():
    row = evaluate_status(REPO, "s", "specs/s/spec.md", v2_manifest())
    assert (row["delivery"], row["problem"]) == ("VERIFIED", "")
    assert (
        evaluate_status(
            REPO, "s", "specs/s/spec.md", v2_manifest(delivery_state="BUILT")
        )["delivery"]
        == "UNKNOWN"
    )


REQUIREMENTS = (
    "# S requirements\n"
    "\n"
    "| ID | Requirement | Verification |\n"
    "|---|---|---|\n"
    "| `S-R001` | **first row** | x |\n"
    "| `S-R002` | **RETIRED: replaced** | x |\n"
)


def git_source_fixture(tmp_path: Path, land: bool = True, bind: bool = False) -> Path:
    """A real temporary repository: specs, origin, a landing trailer, no status.json."""
    repo = tmp_path / "source"
    (repo / "specs" / "s").mkdir(parents=True)

    def run(*a):
        return subprocess.run(
            ["git", "-C", str(repo), *a], check=True, capture_output=True
        )

    run("init", "-q", "-b", "main")
    run("config", "user.email", "t@example.com")
    run("config", "user.name", "Test")
    (repo / "specs/s/requirements.md").write_text(REQUIREMENTS, encoding="utf-8")
    (repo / "specs/s/spec.md").write_text("# S — Fixture spec\n", encoding="utf-8")
    run("add", "--", "specs/s")
    run("commit", "-qm", "spec")
    run("remote", "add", "origin", f"https://github.com/Knuckles-Team/{REPO}.git")
    if land:
        (repo / "tool.py").write_text("VALUE = 1\n", encoding="utf-8")
        run("add", "--", "tool.py")
        run("commit", "-qm", "land first row", "-m", "Spec: S-R001")
    if bind:
        (repo / "tests").mkdir()
        (repo / "tests/test_s.py").write_text(
            "# spec: S-R001\ndef test_first_row():\n    assert True\n", encoding="utf-8"
        )
        run("add", "--", "tests/test_s.py")
        run("commit", "-qm", "bind first row test")
    run("update-ref", "refs/remotes/origin/main", "HEAD")
    return repo


def head_of(repo: Path) -> str:
    process = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return process.stdout.strip()


# spec: ORG-FRONT-R009.1
def test_status_documents_are_generated_from_the_head_commit(tmp_path: Path):
    """The seam returns the pipelines generator map for one commit, unchanged."""
    from pipelines_hooks.specs.generator import generate_at

    from scripts.public_spec_report import read_status_documents

    repo = git_source_fixture(tmp_path)
    head = head_of(repo)
    documents = read_status_documents(repo, head)
    assert documents == generate_at(str(repo), head)
    assert set(documents) == {"specs/s/status.json"}
    document = documents["specs/s/status.json"]
    assert document["schema_version"] == 2
    assert document["owner_repo"] == REPO
    assert document["spec_id"] == "S"


def test_v2_committed_specs_counts_verified_and_demotes_off_main(tmp_path: Path):
    # Migrated for read-time status: the same claims now come from a landing
    # trailer and a bound test in the fixture's own history, and the off-main
    # demotion comes from a landing commit left off the default branch.
    from scripts.requirement_progress import progress

    _, rows = committed_specs(git_source_fixture(tmp_path, bind=True), REPO)
    assert rows[0]["delivery"] == "VERIFIED" and rows[0]["acceptance"] == "ACCEPTED"
    done = progress(rows[0]["requirements"])
    assert (done["verified"], done["retired"], done["percent"]) == (1, 1, 100)
    page = render({REPO: SHA}, rows)
    assert "VERIFIED 1" in page and "RETIRED 1" in page and "1/1 (100%)" in page

    other = tmp_path / "other"
    repo = git_source_fixture(other)
    subprocess.run(
        ["git", "-C", str(repo), "update-ref", "refs/remotes/origin/main", "HEAD~1"],
        check=True,
        capture_output=True,
    )
    _, rows = committed_specs(repo, REPO)
    assert rows[0]["delivery"] == "UNKNOWN" and "default branch" in rows[0]["problem"]


# spec: ORG-FRONT-R009.2
def test_spec_without_a_committed_manifest_is_evaluated_from_generated_status(
    tmp_path: Path,
):
    repo = git_source_fixture(tmp_path)
    assert not (repo / "specs/s/status.json").exists()
    _, rows = committed_specs(repo, REPO)
    assert len(rows) == 1
    assert rows[0]["delivery"] == "LANDED"
    assert rows[0]["problem"] == ""
    states = {item["id"]: item["state"] for item in rows[0]["requirements"]}
    assert states == {"S-R001": "LANDED", "S-R002": "RETIRED"}


# spec: ORG-FRONT-R009.4
@pytest.mark.spec("SITE-FRONT-R007")
def test_a_shallow_checkout_fails_the_render_with_status_uncomputable(
    tmp_path: Path, monkeypatch, capsys
):
    """A shallow source clone is a tooling fault, never a whole-repo UNKNOWN."""
    import sys

    import pytest

    from scripts import public_spec_report as report

    repo = git_source_fixture(tmp_path)
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "--depth", "1", f"file://{repo}", str(shallow)],
        check=True,
        capture_output=True,
    )
    with pytest.raises(report.StatusUncomputable) as raised:
        report.committed_specs(shallow, REPO)
    assert "status-uncomputable" in str(raised.value)
    assert REPO in str(raised.value)
    monkeypatch.setattr(report, "REPOS", (REPO,))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "public_spec_report.py",
            "--repo",
            f"{REPO}={shallow}",
            "--output",
            str(tmp_path / "page.html"),
        ],
    )
    assert report.main() == 1
    assert "status-uncomputable" in capsys.readouterr().err
    assert not (tmp_path / "page.html").exists()


# spec: ORG-FRONT-R009.5
def test_page_states_computed_head_and_generator_commit_and_no_missing_manifest_text(
    tmp_path: Path,
):
    from scripts.public_spec_report import generator_commit

    repo = git_source_fixture(tmp_path)
    revision, _ = committed_specs(repo, REPO)
    assert isinstance(revision, tuple)
    assert revision[0] == head_of(repo)
    assert revision[1] == generator_commit()

    generator = "b" * 40
    page = render({REPO: (SHA, generator)}, [])
    assert f"{REPO} @ {SHA[:12]}" in page
    assert generator[:12] in page
    assert "Missing or unsupported status metadata" not in page
    # A bare revision string keeps rendering for callers that carry no generator.
    page = render({REPO: SHA}, [])
    assert f"{REPO} @ {SHA[:12]}" in page


# spec: ORG-FRONT-R009.6
def test_cli_renders_landed_state_for_a_repository_without_committed_status(
    tmp_path: Path,
):
    import sys

    root = Path(__file__).resolve().parents[1]
    repo = git_source_fixture(tmp_path)
    out = tmp_path / "page.html"
    token_css = tmp_path / "tokens.css"
    token_css.write_text(FIXTURE_TOKEN_BLOCK, encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "scripts/public_spec_report.py",
            "--repo",
            f"{REPO}={repo}",
            "--token-css",
            str(token_css),
            "--output",
            str(out),
        ],
        capture_output=True,
        text=True,
        cwd=root,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    page = out.read_text(encoding="utf-8")
    assert 'data-delivery="LANDED"' in page
    assert "No committed status.json" not in page


def test_every_reported_repo_is_checked_out_by_the_pages_workflow():
    """A repo in REPOS but not checked out (or the reverse) drops off the page."""
    from scripts.public_spec_report import REPOS

    assert "axil" in REPOS
    workflow = Path(".github/workflows/pages.yml").read_text()
    for name in REPOS:
        if name in {".github", "knuckles-team.github.io"}:
            continue
        assert f"repository: Knuckles-Team/{name}\n" in workflow, name


def test_renamed_repositories_keep_the_workflow_checkout_paths():
    """Canonical report owners resolve to the existing checkout locations."""
    from scripts.public_spec_report import REPOS, SPEC_DELIVERY_PAGES

    renamed = {
        "epistemic-graph": "medulla",
        "agent-utilities": "meristem",
        "agent-connector-sdk": "scion-sdk",
        "agent-webui": "overstory",
        "agent-terminal-ui": "tuig",
        "geniusbot": "axil",
    }
    workflow = Path(".github/workflows/pages.yml").read_text()
    for old, new in renamed.items():
        assert new in REPOS and new in SPEC_DELIVERY_PAGES
        assert old not in REPOS and old not in SPEC_DELIVERY_PAGES
        assert (
            f"repository: Knuckles-Team/{new}\n          path: sources/{old}\n"
            in workflow
        )
        assert f"--repo {new}=sources/{old} " in workflow


# spec: SITE-FRONT-R008
def test_the_status_page_can_show_only_specs_with_open_requirements(tmp_path: Path):
    _, rows = committed_specs(git_source_fixture(tmp_path, bind=True), REPO)
    page = render({REPO: SHA}, rows)
    assert 'data-open="0"' in page
    assert 'id="open"' in page and "get('open') === '1'" in page
