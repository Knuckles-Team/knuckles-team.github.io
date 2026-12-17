#!/usr/bin/env python3
"""Write the operations a tree of arbora serves: id, effect and scopes.

Run it with an interpreter that has arbora's dependencies installed, pointing
at the tree to read; the list comes from arbora's own registry factory, so it
is the list the product serves and not a second copy of it.

    python3 dump_operations.py --tree <arbora checkout> --out operations.json
"""

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tree", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.tree))
    from arbora.api.ops import get_registry, registry_factory

    # An operation whose scope the pinned engine does not know yet is served
    # without that scope (and refuses until it is known); the declaration is the
    # truth about which scope it needs, so read the scopes before that rebinding.
    declared: dict[str, set[str]] = {}
    original = registry_factory.apply_pending_scopes

    def capture(curated, catalog_scopes, pending=None):
        curated = list(curated)
        for op in curated:
            declared[op.id] = {str(s) for s in op.scopes}
        return original(curated, catalog_scopes, pending)

    registry_factory.apply_pending_scopes = capture
    ops = {}
    for op in get_registry():
        scopes = declared.get(op.id) or {str(s) for s in op.scopes}
        handler = str(getattr(op.binding, "handler", "") or "")
        ops[op.id] = {
            "effect": str(op.effect.value),
            "scopes": sorted(scopes),
            "handler": handler,
        }
    args.out.write_text(
        json.dumps(ops, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"{len(ops)} operations -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
