#!/usr/bin/env python3
"""Write the operations a tree of arbora serves: id, effect and scopes.

Run it with an interpreter that has arbora's dependencies installed, pointing
at the tree to read; the list comes from arbora's own registry factory, so it
is the list the product serves and not a second copy of it.

    python3 dump_operations.py --tree <arbora checkout> --out operations.json
    python3 dump_operations.py --root <sources> --which release   # <sources>/arbora/operations-release.json
    python3 dump_operations.py --root <sources> --which main      # <sources>/arbora/operations-main.json

Run it once for the released tree and once for main, each in an environment
that has that tree's arbora and dependencies, so a case is checked against the
set its availability names.
"""

import argparse
import json
import sys
from pathlib import Path


def spare_awaited_host_rules(factory) -> None:
    """Let main's host-only rule name operations of an engine that is not published yet.

    The registry refuses a rule that names no operation. For main the newest published
    engine stands in, so the rule holds for the operations that this engine has.
    """
    apply = getattr(factory, "_with_host_rule", None)
    if apply is None:
        return
    rule = factory.HOST_ONLY

    def spared(ops):
        ops = list(ops)
        factory.HOST_ONLY = rule & {op.id for op in ops}
        return apply(ops)

    factory._with_host_rule = spared


def note_held_back(factory, held_back: set[str]) -> None:
    """Collect the operations that main declares and marks as not offered yet."""
    offered = getattr(factory, "_offered", None)
    if offered is None:
        return

    def noted(module, op):
        if answer := offered(module, op):
            return answer
        held_back.add(op.id)
        return answer

    factory._offered = noted


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tree", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--root", type=Path, help="the fetched sources")
    parser.add_argument("--which", choices=("release", "main"))
    args = parser.parse_args()
    if args.root and args.which:
        args.tree = args.tree or args.root / "arbora" / args.which
        args.out = args.out or args.root / "arbora" / f"operations-{args.which}.json"
    if not args.tree or not args.out:
        parser.error("give --tree and --out, or --root and --which")
    sys.path.insert(0, str(args.tree))
    from arbora.api.ops import get_registry, registry_factory

    # An operation whose scope the pinned engine does not know yet is served
    # without that scope (and refuses until it is known); the declaration is the
    # truth about which scope it needs, so read the scopes before that rebinding.
    # The main branch can declare scopes of an engine that is not published yet, so for main
    # every declared scope counts as awaited; a release has to match its published engine.
    declared: dict[str, tuple[set[str], str]] = {}
    # An older release has no rebinding to read around: its declared scopes are served as declared.
    original = getattr(registry_factory, "apply_pending_scopes", None)

    def capture(curated, catalog_scopes, pending=None):
        curated = list(curated)
        for op in curated:
            handler = str(getattr(op.binding, "handler", "") or "")
            declared[op.id] = ({str(s) for s in op.scopes}, handler)
        if args.which == "main":
            pending = frozenset().union(
                *(op.scopes | op.executor_scopes for op in curated)
            )
        return original(curated, catalog_scopes, pending)

    if original is not None:
        registry_factory.apply_pending_scopes = capture
    held_back: set[str] = set()
    if args.which == "main":
        spare_awaited_host_rules(registry_factory)
        note_held_back(registry_factory, held_back)
    ops = {}
    for op in get_registry():
        scopes, handler = declared.get(op.id) or (
            {str(s) for s in op.scopes},
            str(getattr(op.binding, "handler", "") or ""),
        )
        ops[op.id] = {
            "effect": str(op.effect.value),
            "scopes": sorted(scopes),
            "handler": handler,
        }
    if args.which == "main":
        # Declared on main and not offered by this composition: a planned part, not an unknown one.
        for op_id in sorted((declared.keys() | held_back) - ops.keys()):
            ops[op_id] = {"awaited": True}
    args.out.write_text(
        json.dumps(ops, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    awaited = sum("awaited" in op for op in ops.values())
    print(f"{len(ops) - awaited} operations, {awaited} awaited -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
