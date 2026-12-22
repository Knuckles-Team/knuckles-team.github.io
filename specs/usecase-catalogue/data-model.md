# ORG-CATALOGUE — Data model

Governing spec: [spec.md](spec.md).

## Register entry (`use-cases/data/register.json`, new)

| Field | Type | Rule |
|---|---|---|
| `number` | text, `UC-<letter><digit>` | unique (`REGISTER_DUPLICATE`) |
| `case` | text | the identifier of exactly one written case, or not written yet |
| `row` | text | a leaf row of this specification (`REGISTER_ROW`) |
| `links` | list of link numbers | each is a key of the `links` map; an empty list means that the case waits for nothing |

The same file holds `links`: a map from link number to `capability`, `owner` and `rows`. `owner` is the repository, or the planned row prefix while the repository does not exist. `rows` is empty until the owner has a row for the capability.

The same file holds `guards`: a map from connector to the guards that its cases need (`ORG-CATALOGUE-R024`).

The same file holds `core_repositories`, the list below.

## Core repositories

The cases of `ORG-CATALOGUE-R039.1` and `ORG-CATALOGUE-R039.3` read one list, `core_repositories`. It holds `medulla`, `arbora`, `scion-sdk`, `meristem`, `overstory`, `arbora-city`, `arbora-ide`, `axil`, `tuig`, `understory`, `pipelines`, `universal-skills`, `repository-manager` and `skill-graphs`. No row and no case holds a second list. Each name exists in the workspace manifest that `repository-manager` packages; a name that is not there fails the test of `ORG-CATALOGUE-R039.3`.

## Steps of a required case

A step that reads or writes names what runs it. It is one tool of one connector, one operation that arbora serves, or one served method of the engine with its rule or stored query. A step that names only the engine is not complete. A step that explains, compares or drafts text names its agent and no tool. An agent names a tool only when its served prompt lists the tool (`ORG-CATALOGUE-R013`). A name that is not served yet is in a row that the case cites.

## Links that a case waits for

A link names a capability that another repository must serve. That repository owns the rows. A link is met when it names at least one row and each of its rows is on main of the owner. A case becomes data only when each of its links is met. Until then the page and the coverage report show it as `not available yet` with the missing link (`ORG-CATALOGUE-R025`).

| Link | Capability | Owner | Agents of the owner | Cases |
|---|---|---|---|---|
| L-1 | Stores, farms and markets; offers with unit price and dates; product claims with their certification or label record | planned repository, prefix `CONN-CORNUCOPIA-CONNECTOR-` | `cornucopia-sourcing-analyst` and `cornucopia-deal-finder`, both read-only | UC-D1, UC-D2, UC-D3, UC-D4, UC-D5, UC-D6, UC-W2, UC-W3, UC-W6, UC-G3 |
| L-2 | Pantry stock with location, date and minimum; stock writes; the shopping list | planned repository, prefix `CONN-GROCY-CONNECTOR-` | `grocy-pantry-analyst` (read-only), `grocy-pantry-keeper`, `grocy-shopping-list-keeper` | UC-D1, UC-D4, UC-W2, UC-G1, UC-G2, UC-G3, UC-G4, UC-G5, UC-I3 |
| L-3 | Household items, places and consumables with a minimum | planned repository, prefix `CONN-QUARTERMASTER-CONNECTOR-` | `quartermaster-inventory-analyst` (read-only) | UC-I1, UC-I3 |
| L-4 | Parts, stock, supplier prices, projects and parts lists; a purchase list by supplier | planned repository, prefix `CONN-QUARTERMASTER-CONNECTOR-` | `quartermaster-inventory-analyst` (read-only) | UC-I2, UC-I3 |
| L-5 | Assets with serial, tag, purchase and warranty; checkouts | planned repository, prefix `CONN-QUARTERMASTER-CONNECTOR-` | `quartermaster-inventory-analyst` (read-only) | UC-I1, UC-I4 |
| L-6 | Companies from open map data and public registers, with source and collection date | planned repository, prefix `CONN-PROSPECTOR-CONNECTOR-` | `prospector-scout` (read-only) | UC-O1, UC-O2 |
| L-7 | The capability `host.join`: open the join of one worker, start its agent, wait until it is ready, end the credential, and let the host leave | `container-manager-mcp` (`CONN-CONTAINER-MANAGER-MCP-R038`); `systems-manager` starts the agent (`CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021`); `arbora` runs the steps in order (`ARBORA-DEPLOY-R612.3`) | none: one operation of `arbora` runs the steps | UC-X4, UC-X6 |
| L-8 | Status of the remote reach of a host, installation of the client, access and the screen session | planned repository, prefix `CONN-FARHAND-CONNECTOR-` | `reach-analyst` (read-only), `reach-keeper`, `screen-operator` | UC-X4, UC-X5 |

L-3, L-4 and L-5 are three capabilities of one connector. A case that waits for one of them does not wait for the others.

## Case record

The record of `ORG-CATALOGUE-R001` gains two optional fields. `from_draft` holds the identifier of the draft it replaces (`ORG-CATALOGUE-R022`). `guards` is a list of `finance`, `health`, `outreach` and `private` (`ORG-CATALOGUE-R024`).

## Draft

The file in the connector's wheel, `<package>/prompts/derived/_use_cases.json`, is `{"drafts_version": 1, "coverage_sha256": "...", "use_cases": [...]}`. Its schema belongs to the connector builder. The catalogue reads it and adds the prefix `<connector>.` to each identifier (`ORG-CATALOGUE-R021`).

## Coverage report (`catalogue/coverage.json`, new)

| Field | Content |
|---|---|
| `register` | each entry with its case, its row and its computed availability, `not written yet`, or `not available yet` with each open link |
| `connectors` | per connector: tool groups, agents, drafts published, drafts omitted with code, groups and agents with no case |
| `totals` | the counts that the page shows |

No record holds a status. Every value is computed on each build.
