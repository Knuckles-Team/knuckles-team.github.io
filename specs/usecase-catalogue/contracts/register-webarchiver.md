# Register seam: webarchiver

Provider: webarchiver CONN-WEBARCHIVER-WEB-SOURCE-R020.1
Consumer: root-site ORG-CATALOGUE-R031.2
Provider: webarchiver CONN-WEBARCHIVER-WEB-SOURCE-R020.2
Consumer: root-site ORG-CATALOGUE-R036.2
Provider: webarchiver CONN-WEBARCHIVER-WEB-SOURCE-R020.3
Consumer: root-site ORG-CATALOGUE-R036.2

## Wire shape

The connector serves the tools that its rows name. Each result is typed, and each write previews first and runs on its approved values.

## Refusal codes

Each provider row states its codes. The verifier adds `TOOL_UNKNOWN`, `AGENT_LACKS_TOOL` and `PLANNED_ROW`.

## Authoritative types

The provider rows own the types. The catalogue holds no copy; it checks the names against the fetched trees.

## Test vectors

`use-cases/tests/test_register.py::test_a_case_with_a_planned_part_is_planned_until_the_part_is_on_main` (planned) and one test per case in the same file.
