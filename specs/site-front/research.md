# SITE-FRONT — Research

## Resolved unknowns

- **Cause of UNKNOWN.** `committed_specs` at `scripts/public_spec_report.py:104` looks for `specs/<dir>/status.json` in `git ls-tree`. Repositories compute status at read time and commit no such file. Every family gets `No committed status.json` (line 129) and the state UNKNOWN. The live page shows 78 such rows.
- **Why Canopy is fine.** `GitReader.statuses` and `GitHubReader.statuses` in the pipelines `scripts/architecture_explorer/sources.py` call `generate_at`, which clones at the head and computes status.
- **Generator access.** The workflow already checks out `pipelines_hooks/specs` in sparse cone mode, so `generator.py` is present. The generator needs full history.
- **Missing release manifests.** The same checkout omits `releases/`, so the live Canopy lists no release bundles and marks every row unscheduled.

## Formal-verification seam (G4)

- The export generator's differential oracle and the per-row proof state consume
  the status-lattice rules filed as the P5/P6 formal rows in the pipelines
  `connector-spec-delivery` family (PIPE-CONNSPEC-R191 and PIPE-CONNSPEC-R192,
  on that repository's `oc/lean-specs` branch). The requirements rows cite the
  lattice in prose: the cross-repository ID index resolves row IDs only from
  default branches, so a contract naming a branch-only row would be flagged as
  an undefined row. The contract seam follows when those rows land on main.

## Open questions

none
