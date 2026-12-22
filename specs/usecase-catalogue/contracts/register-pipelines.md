# Register seam: pipelines

Provider: pipelines PIPE-GATES-R134
Consumer: root-site ORG-CATALOGUE-R023
Provider: pipelines PIPE-RELEASE-R036.1
Consumer: root-site ORG-CATALOGUE-R039.1
Provider: pipelines PIPE-RELEASE-R036.1
Consumer: root-site ORG-CATALOGUE-R039.3
Provider: pipelines PIPE-RELEASE-R036.2
Consumer: root-site ORG-CATALOGUE-R039.4
Provider: pipelines PIPE-RELEASE-R036.3
Consumer: root-site ORG-CATALOGUE-R039.5
Provider: pipelines PIPE-RELEASE-R036.4
Consumer: root-site ORG-CATALOGUE-R039.3

## Wire shape

The gate `connector-agent-coverage` proves on each connector push that every served tool has an agent. The catalogue does not repeat that check. A release case reads the scope files, the readiness table and the notes that the release scripts write.

## Refusal codes

None. The catalogue reports `coverage unknown` for a connector with no table.

## Authoritative types

The provider rows own the types. The catalogue holds no copy; it checks the names against the fetched trees.

## Test vectors

`use-cases/tests/test_register.py::test_a_case_with_a_planned_part_is_planned_until_the_part_is_on_main` (planned) and one test per case in the same file.
