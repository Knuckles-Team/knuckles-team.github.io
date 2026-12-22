# Register seam: systems-manager

Consumer: root-site ORG-CATALOGUE-R037.5
Consumer: root-site ORG-CATALOGUE-R037.5
Consumer: root-site ORG-CATALOGUE-R037.5
Consumer: root-site ORG-CATALOGUE-R037.1
Consumer: root-site ORG-CATALOGUE-R037.4
Consumer: root-site ORG-CATALOGUE-R037.6
Consumer: root-site ORG-CATALOGUE-R037.5
Consumer: root-site ORG-CATALOGUE-R037.4
Consumer: root-site ORG-CATALOGUE-R037.6
Provider: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001
Consumer: root-site ORG-CATALOGUE-R037.5

## Wire shape

The host tools give the preflight facts, wake a sleeping host and run one consented screen session with state ids. A screen session returns no stored screen content.

## Refusal codes

Each provider row states its codes. The verifier adds `TOOL_UNKNOWN` and `PLANNED_ROW`.

## Authoritative types

The provider rows own the types. The catalogue holds no copy; it checks the names against the fetched trees.

## Test vectors

`use-cases/tests/test_register.py::test_a_case_with_a_planned_part_is_planned_until_the_part_is_on_main` (planned) and one test per case in the same file.
