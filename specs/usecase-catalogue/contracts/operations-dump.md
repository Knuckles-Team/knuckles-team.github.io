# Operations dump seam

Provider: arbora ARBORA-FLEET-R099.1
Consumer: root-site ORG-CATALOGUE-R014
Consumer: root-site ORG-CATALOGUE-R018


## Wire shape

- `use-cases/tools/dump_operations.py` imports the registry of the fetched arbora tree and writes one JSON object per tree, release and main.
- Each key is an operation id; each value holds `effect`, `scopes` and `handler`.
- The dump of main holds every declared operation with its declared scopes and handler, also when the published engine does not know a scope yet; the dump of a release stops at such a scope.
- The effect is one of `read`, `write`, `admin` or `destructive`, and it decides whether a step asks a person.

## Refusal codes

- A missing dump fails the build with `OPERATION_DUMP`.
- An id in neither dump fails with `OPERATION_UNKNOWN`.
- A step that names another effect or scope fails with `OPERATION_EFFECT` or `OPERATION_SCOPE`.

## Owner rows

- ORG-CATALOGUE-R014 reads the dump and checks each operation step against it.
- ORG-CATALOGUE-R018 computes whether a step asks from the dumped effect.

## Authoritative types

- An operation entry is `{effect, scopes, handler}`; `effect` is the closed set `read`, `write`, `admin`, `destructive`.
- The authority is arbora's registry as imported by `use-cases/tools/dump_operations.py`.

## Test vectors

- `use-cases/tests/test_verify.py::test_an_operation_step_is_checked_against_the_served_operations` runs a case against a dump holding `read` and `write` operations.
- `use-cases/tests/test_verify.py::test_asks_follows_the_declared_effect_of_each_step` maps each effect class to asking or not.
