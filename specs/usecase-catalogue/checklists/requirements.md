# ORG-CATALOGUE: Requirements Checklist

Governing spec: [spec.md](../spec.md). Rows: [requirements.md](../requirements.md).

## Requirement Coverage

- [x] CHK001 `ORG-CATALOGUE-R001` Use cases are checked data, not prose. Verified by `use-cases/tests/test_verify.py::test_graph_rules_reject_cycles_and_unapproved_acts`.
- [x] CHK002 `ORG-CATALOGUE-R002` Every named connector, tool, agent, record class and engine feature is real. Verified by `use-cases/tests/test_verify.py::test_invented_names_are_rejected`.
- [x] CHK003 `ORG-CATALOGUE-R003` Joins are one of three proven kinds. Verified by `use-cases/tests/test_verify.py::test_joins_need_a_shared_core_class`.
- [x] CHK004 `ORG-CATALOGUE-R004` Availability is computed, never written. Verified by `use-cases/tests/test_verify.py::test_availability_is_the_weakest_step`, `use-cases/tests/test_verify.py::test_an_operation_only_on_main_needs_the_next_release_and_cannot_claim_more` and `use-cases/tests/test_verify.py::test_an_operation_in_neither_dump_is_refused_and_a_missing_dump_is_named`.
- [x] CHK005 `ORG-CATALOGUE-R005` Approval rules are quoted from where they are written. Verified by `use-cases/tests/test_verify.py::test_an_unquoted_approval_rule_is_rejected`.
- [x] CHK006 `ORG-CATALOGUE-R006` The page builds into one self-contained file and keeps the old anchors. Verified by `use-cases/tests/test_build.py::test_the_build_is_one_file_and_refuses_violations`.
- [x] CHK007 `ORG-CATALOGUE-R007` The index and the detail page explain themselves to a stranger. Verified by `use-cases/tests/test_page_browser.py::test_detail_sections_come_in_order`.
- [x] CHK008 `ORG-CATALOGUE-R008` The flow is drawn as the true dependency graph. Verified by `use-cases/tests/test_page_browser.py::test_wires_match_dependencies_and_layout_holds`.
- [x] CHK009 `ORG-CATALOGUE-R009` The publication builds from fetched sources and stops on violation. Verified by `use-cases/tests/test_build.py::test_the_build_is_one_file_and_refuses_violations` and `tests/test_use_case_publication.py::test_the_use_case_build_runs_before_the_site_is_published`.
- [x] CHK010 `ORG-CATALOGUE-R010` Standing jobs are listed beside questions. Verified by `use-cases/tests/test_page_browser.py::test_standing_jobs_are_listed_beside_questions`.
- [x] CHK011 `ORG-CATALOGUE-R011` The agents directory is generated from the shipped prompts. Verified by `use-cases/tests/test_build.py::test_the_agents_directory_comes_from_the_prompts`.
- [x] CHK012 `ORG-CATALOGUE-R012` The data splits into files and the index scales. Verified by `use-cases/tests/test_verify.py::test_data_files_merge_and_conflicts_fail`.
- [x] CHK013 `ORG-CATALOGUE-R013` Every step is something that can really run. Verified by `use-cases/tests/test_verify.py::test_an_agent_must_list_the_tool_of_its_step`.
- [x] CHK014 `ORG-CATALOGUE-R014` A step can be a served arbora operation. Verified by `use-cases/tests/test_verify.py::test_an_operation_step_is_checked_against_the_served_operations`.
- [x] CHK015 `ORG-CATALOGUE-R015` The build publishes the use cases as one versioned catalogue document and its JSON Schema. Verified by `use-cases/tests/test_build.py::test_the_build_publishes_one_versioned_catalogue`.
- [x] CHK016 `ORG-CATALOGUE-R016` Each core case names the core use case it serves, and a step can be one of arbora's standard door lists. Verified by `use-cases/tests/test_verify.py::test_an_owner_case_names_the_core_use_case_it_serves`.
- [x] CHK017 `ORG-CATALOGUE-R017` Availability is one closed enum with one meet function and the data stores none. Verified by `use-cases/tests/test_verify.py::test_the_meet_of_every_pair_of_availabilities_is_the_weaker`.
- [x] CHK018 `ORG-CATALOGUE-R018` Whether a step asks is computed from its declared effect. Verified by `use-cases/tests/test_verify.py::test_asks_follows_the_declared_effect_of_each_step`.
