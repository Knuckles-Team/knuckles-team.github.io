# Register seam: twenty-mcp

Provider: twenty-mcp CONN-TWENTY-MCP-R004.1
Consumer: root-site ORG-CATALOGUE-R036.1
Provider: twenty-mcp CONN-TWENTY-MCP-R004.2
Consumer: root-site ORG-CATALOGUE-R036.1
Provider: twenty-mcp CONN-TWENTY-MCP-R004.2
Consumer: root-site ORG-CATALOGUE-R036.2
Provider: twenty-mcp CONN-TWENTY-MCP-R004.3
Consumer: root-site ORG-CATALOGUE-R036.3
Provider: twenty-mcp CONN-TWENTY-MCP-R004.4
Consumer: root-site ORG-CATALOGUE-R036.3
Provider: twenty-mcp CONN-TWENTY-MCP-R004.5
Consumer: root-site ORG-CATALOGUE-R036.4
Provider: twenty-mcp CONN-TWENTY-MCP-R004.6
Consumer: root-site ORG-CATALOGUE-R036.1

## Wire shape

The connector serves the tools that its rows name. Each result is typed, and each write previews first and runs on its approved values.

## Refusal codes

Each provider row states its codes. The verifier adds `TOOL_UNKNOWN`, `AGENT_LACKS_TOOL` and `PLANNED_ROW`.

## Authoritative types

The provider rows own the types. The catalogue holds no copy; it checks the names against the fetched trees.

## Test vectors

`use-cases/tests/test_register.py::test_a_case_with_a_planned_part_is_planned_until_the_part_is_on_main` (planned) and one test per case in the same file.
