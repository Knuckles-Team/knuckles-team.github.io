# Register seam: mealie-mcp

Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.2
Consumer: root-site ORG-CATALOGUE-R031.1
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.2
Consumer: root-site ORG-CATALOGUE-R033.3
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.3
Consumer: root-site ORG-CATALOGUE-R031.1
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.3
Consumer: root-site ORG-CATALOGUE-R031.6
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.3
Consumer: root-site ORG-CATALOGUE-R033.3
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.4
Consumer: root-site ORG-CATALOGUE-R033.5
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.5
Consumer: root-site ORG-CATALOGUE-R031.2
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.5
Consumer: root-site ORG-CATALOGUE-R032.2
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.5
Consumer: root-site ORG-CATALOGUE-R032.3
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.5
Consumer: root-site ORG-CATALOGUE-R033.2
Provider: mealie-mcp CONN-MEALIE-MCP-CONNECTOR-CONTENT-R026.6
Consumer: root-site ORG-CATALOGUE-R032.2

## Wire shape

The connector serves the tools that its rows name. Each result is typed, and each write previews first and runs on its approved values.

## Refusal codes

Each provider row states its codes. The verifier adds `TOOL_UNKNOWN`, `AGENT_LACKS_TOOL` and `PLANNED_ROW`.

## Authoritative types

The provider rows own the types. The catalogue holds no copy; it checks the names against the fetched trees.

## Test vectors

`use-cases/tests/test_register.py::test_a_case_with_a_planned_part_is_planned_until_the_part_is_on_main` (planned) and one test per case in the same file.
