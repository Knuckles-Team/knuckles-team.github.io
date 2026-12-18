"""The organization site builds the canonical architecture explorer (SITE-FRONT-R010)."""

from pathlib import Path

import pytest

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/pages.yml"


@pytest.mark.spec("SITE-FRONT-R010")
def test_site_workflow_builds_the_explorer_on_a_schedule():
    text = WORKFLOW.read_text()
    assert "cron: '7,37 * * * *'" in text
    assert "repository_dispatch:\n    types: [specs-changed]" in text
    assert "repository: Knuckles-Team/pipelines\n          ref: main" in text
    assert "scripts/architecture_explorer\n" in text
    build = text.index("architecture_explorer/build.py --mode github")
    assert "--page hub/build/canopy/index.html" in text[build:]
    assert "--canopy hub/build/canopy" in text
    assert (
        build
        < text.index("python3 hub/scripts/build_site.py")
        < text.index("Upload Pages artifact")
    )
    assert "--output hub/build/status.html" in text


def test_architecture_sparse_checkout_covers_imports_before_network_build():
    """SITE-FRONT-R010: validate the generator's complete sparse import closure."""
    text = WORKFLOW.read_text()
    checkout = text.split(
        "      - name: Checkout architecture explorer generator\n", 1
    )[1]
    sparse = checkout.split("          sparse-checkout: |\n", 1)[1].split(
        "      - name:", 1
    )[0]
    assert [line.strip() for line in sparse.splitlines()] == [
        "scripts/__init__.py",
        "scripts/architecture_explorer",
        "scripts/pages_tokens.py",
        "scripts/pages-tokens.lock.json",
        "scripts/site_shell.py",
        "scripts/site_links.py",
        "templates/mkdocs-theme",
        "pipelines_hooks",
        "releases",
        ".specify/templates",
    ]
    smoke = "      - name: Validate architecture explorer imports\n"
    assert smoke in text
    assert (
        'PYTHONPATH=generator python3 -c "from scripts.architecture_explorer.story_render import prepare_models"'
        in text
    )
    assert (
        'PYTHONPATH=generator python3 -c "from pipelines_hooks.specs.plan_conformance import template_text"'
        in text
    )
    assert (
        'PYTHONPATH=generator python3 -c "from scripts.pages_tokens import load_lock; load_lock()"'
        in text
    )
    assert text.index(smoke) < text.index("      - name: Build architecture explorer\n")


def test_workflow_checks_out_releases_for_the_explorer():
    """SITE-FRONT-R010: the explorer build reads release manifests from releases/ and fails without it."""
    text = WORKFLOW.read_text()
    checkout = text.split(
        "      - name: Checkout architecture explorer generator\n", 1
    )[1]
    sparse = checkout.split("          sparse-checkout: |\n", 1)[1].split(
        "      - name:", 1
    )[0]
    entries = [line.strip() for line in sparse.splitlines()]
    assert "releases" in entries
    assert ".specify/templates" in entries


@pytest.mark.spec("SITE-FRONT-R009")
def test_canonical_build_requires_same_capture_source_chart_before_upload():
    """SITE-FRONT-R010: the actual canonical caller must opt in, not only reusable Pages."""
    text = WORKFLOW.read_text()
    build = text.split("      - name: Build architecture explorer\n", 1)[1].split(
        "      - name:", 1
    )[0]
    assert "GITHUB_TOKEN: ${{ github.token }}" in build
    assert "--mode github" in build
    assert (
        "--source-families generator/scripts/architecture_explorer/source-families.json"
        in build
    )
    assert "--page hub/build/canopy/index.html" in build
    assert "set -euo pipefail" in build
    assert "continue-on-error" not in build and "||" not in build
    assert "--redirect" not in build and "snapshot" not in build
    install = "python3 -m pip install --disable-pip-version-check networkx==3.6.1"
    assert install in text
    assert text.index(install) < text.index(
        "      - name: Validate architecture explorer imports\n"
    )
    assert text.index("      - name: Build architecture explorer\n") < text.index(
        "      - name: Upload Pages artifact\n"
    )


# spec: SITE-FRONT-R009
def test_render_step_follows_the_generator_checkout_and_sets_pythonpath():
    """The render imports the generator package, and the hub clone is full depth."""
    text = WORKFLOW.read_text()
    checkout = "      - name: Checkout architecture explorer generator\n"
    render = "      - name: Render from public committed specs\n"
    assert text.index(checkout) < text.index(render)
    render_block = text.split(render, 1)[1].split("      - name:", 1)[0]
    assert "          PYTHONPATH: generator:org/scripts\n" in render_block
    hub = text.split("      - name: Checkout the front site\n", 1)[1].split(
        "      - name:", 1
    )[0]
    assert "          fetch-depth: 0\n" in hub


# spec: SITE-FRONT-R009
def test_workflow_verifies_the_export_files_before_upload():
    """The Pages upload only happens after the export files prove their shape."""
    text = WORKFLOW.read_text()
    build = "      - name: Build architecture explorer\n"
    verify = "      - name: Verify export\n"
    upload = "      - name: Upload Pages artifact\n"
    assert text.index(build) < text.index(verify) < text.index(upload)
    block = text.split(verify, 1)[1].split("      - name:", 1)[0]
    assert "set -euo pipefail" in block
    assert "hub/build/site/architecture/export/rows.json" in block
    assert "hub/build/site/architecture/export/rows.md" in block
    assert "row_count" in block
