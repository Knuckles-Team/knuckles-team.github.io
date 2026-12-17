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
