# Register seam: wger-agent

Provider: wger-agent CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.2
Consumer: root-site ORG-CATALOGUE-R032.1
Provider: wger-agent CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.3
Consumer: root-site ORG-CATALOGUE-R032.2
Provider: wger-agent CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.4
Consumer: root-site ORG-CATALOGUE-R032.4
Provider: wger-agent CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.4
Consumer: root-site ORG-CATALOGUE-R033.5
Provider: wger-agent CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.5
Consumer: root-site ORG-CATALOGUE-R032.3
Provider: wger-agent CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.5
Consumer: root-site ORG-CATALOGUE-R032.5
Provider: wger-agent CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.5
Consumer: root-site ORG-CATALOGUE-R032.6
Provider: wger-agent CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.6
Consumer: root-site ORG-CATALOGUE-R032.1
Provider: wger-agent CONN-WGER-AGENT-CONNECTOR-CONTENT-R025.6
Consumer: root-site ORG-CATALOGUE-R032.5

## Wire shape

The connector serves the tools that its rows name. Each result is typed, and each write previews first and runs on its approved values.

## Refusal codes

Each provider row states its codes. The verifier adds `TOOL_UNKNOWN`, `AGENT_LACKS_TOOL` and `PLANNED_ROW`.

## Authoritative types

The provider rows own the types. The catalogue holds no copy; it checks the names against the fetched trees.

## Test vectors

`use-cases/tests/test_register.py::test_a_case_with_a_planned_part_is_planned_until_the_part_is_on_main` (planned) and one test per case in the same file.
