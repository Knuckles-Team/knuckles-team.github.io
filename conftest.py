"""Make the repository importable under a bare ``pytest`` entry point.

``python -m pytest`` (the documented check and the CI command) puts the working
directory on ``sys.path``; the bare ``pytest`` entry point — which the
``tests-fast`` pre-push hook runs through ``uv run --frozen pytest`` — does
not, so ``from scripts.public_spec_report import ...`` fails there even though
the identical import succeeds under ``python -m pytest``. This conftest
restores the equivalence for every entry point. Nothing here changes what a
test asserts.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The pipelines checkout (git-only, never a package) supplies the shared shell, the link check, the explorer model and
# the spec-status generator `pipelines_hooks`. It is resolved the same way on every entry point, with no reliance on a
# sibling directory: PIPELINES_ROOT names a checkout when set (CI does); otherwise a shallow clone of main is kept in the
# user cache and refreshed once per run. When neither works the run stops and says to set PIPELINES_ROOT.
import os
import subprocess
import tempfile

PIPELINES_URL = "https://github.com/Knuckles-Team/pipelines"


def _is_checkout(path: Path) -> bool:
    return (path / "scripts/site_shell.py").is_file()


def _git(*args: str, cwd: Path | None = None) -> None:
    # A git hook exports GIT_DIR and GIT_INDEX_FILE; they would point these commands at this repository.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=300,
    )


def resolve_pipelines() -> Path:
    named = os.environ.get("PIPELINES_ROOT")
    if named:
        if not _is_checkout(Path(named)):
            raise RuntimeError(f"PIPELINES_ROOT={named} is not a pipelines checkout")
        return Path(named)
    cache = (
        Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
        / "org-hub"
        / "pipelines"
    )
    try:
        if (cache / ".git").is_dir():
            _git("fetch", "--depth", "1", "origin", "main", cwd=cache)
            _git("reset", "--hard", "FETCH_HEAD", cwd=cache)
        else:
            cache.parent.mkdir(parents=True, exist_ok=True)
            _git("clone", "--depth", "1", "--branch", "main", PIPELINES_URL, str(cache))
    except (OSError, subprocess.SubprocessError) as error:
        if not _is_checkout(cache):
            raise RuntimeError(
                f"PIPELINES_ROOT is not set and the pipelines clone could not be fetched ({error}); "
                "set PIPELINES_ROOT to a pipelines checkout"
            ) from error
    if not _is_checkout(cache):
        raise RuntimeError(
            "PIPELINES_ROOT is not set and the cached pipelines clone is incomplete; set PIPELINES_ROOT to a checkout"
        )
    return cache


try:
    PIPELINES = resolve_pipelines()
except RuntimeError as error:
    import pytest as _pytest

    _pytest.exit(str(error), returncode=2)
os.environ["PIPELINES_ROOT"] = str(PIPELINES)

# The checkout's own `scripts` package must not shadow this one, so only `pipelines_hooks` is exposed, through a
# directory that holds nothing else.
try:
    import pipelines_hooks  # noqa: F401  (already on the path, as in CI)
except ModuleNotFoundError:
    assert (PIPELINES / "pipelines_hooks").is_dir(), (
        f"{PIPELINES} has no pipelines_hooks; put it on PYTHONPATH"
    )
    _bridge = Path(tempfile.mkdtemp(prefix="pipelines-hooks-"))
    (_bridge / "pipelines_hooks").symlink_to((PIPELINES / "pipelines_hooks").resolve())
    sys.path.append(str(_bridge))
    os.environ["PYTHONPATH"] = os.pathsep.join(
        filter(None, [str(_bridge), os.environ.get("PYTHONPATH", "")])
    )


import pytest


@pytest.fixture
def pipelines_checkout() -> Path:
    """The pipelines checkout the page builders read; a test that needs it fails, never skips, without it."""
    return PIPELINES
