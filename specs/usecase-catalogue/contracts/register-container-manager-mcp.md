# Register seam: container-manager-mcp

Provider: container-manager-mcp CONN-CONTAINER-MANAGER-MCP-R038.1
Consumer: root-site ORG-CATALOGUE-R037.4
Provider: container-manager-mcp CONN-CONTAINER-MANAGER-MCP-R038.2
Consumer: root-site ORG-CATALOGUE-R037.4
Provider: container-manager-mcp CONN-CONTAINER-MANAGER-MCP-R038.3
Consumer: root-site ORG-CATALOGUE-R037.4
Provider: container-manager-mcp CONN-CONTAINER-MANAGER-MCP-R038.1
Consumer: root-site ORG-CATALOGUE-R037.6
Provider: container-manager-mcp CONN-CONTAINER-MANAGER-MCP-R038.2
Consumer: root-site ORG-CATALOGUE-R037.6
Provider: container-manager-mcp CONN-CONTAINER-MANAGER-MCP-R038.3
Consumer: root-site ORG-CATALOGUE-R037.6

## Wire shape

`node_join_open` opens the join of one named worker, `node_join_close` waits until the node is ready and ends the credential, and `node_leave` lets a host leave. The case names the capability `host.join`, and the credential is a reference.

## Refusal codes

The provider codes pass through unchanged. The case adds `SUBSTRATE_UNDECLARED` and `SUBSTRATE_AMBIGUOUS`, which stop it before any call.

## Authoritative types

The provider rows own the types. The catalogue holds no copy; it checks the names against the fetched trees.

## Test vectors

`use-cases/tests/test_register.py::test_case_add_a_host` (planned).
