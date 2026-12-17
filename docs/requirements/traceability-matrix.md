# Requirements traceability matrix

All 18 requirements are approved at the product level and have individual specifications. A dash indicates a pending implementation or test reference. Granular entries follow the [documentation standard](README.md).

| Requirement ID | Requirement title | Specification document | Requirement approval status | Documentation status | Implementation status | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R01 | Data Source Selection | [R01 specification](R01-data-source-selection.md) | Approved | Documented | In Progress | [Data Sources](../../app/main.py) · [Selection service](../../src/diffiq/services/dataset_selection.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [UI tests](../../tests/integration/test_app.py) · [Excel tests](../../tests/integration/test_excel_selection.py) | Not Tested |
| R02 | Data Ingestion and Parsing | [R02 specification](R02-data-ingestion-and-parsing.md) | Approved | Documented | In Progress | [Data Sources](../../app/main.py) · [Ingestion service](../../src/diffiq/services/dataset_ingestion.py) · [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R03 | Data Preview and Profiling | [R03 specification](R03-data-preview-and-profiling.md) | Approved | Documented | Implemented | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) · [Schema inference](../../src/diffiq/domain/schema_inference.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Not Tested |
| R04 | Comparison Modes | [R04 specification](R04-comparison-modes.md) | Approved | Documented | In Progress | [Mode policy](../../src/diffiq/domain/comparison.py) · [Setup service](../../src/diffiq/services/comparison_setup.py) · [Comparison Setup](../../app/main.py) | [Comparison tests](../../tests/integration/test_comparison_setup.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R05 | Schema Comparison | [R05 specification](R05-schema-comparison.md) | Approved | Documented | In Progress | [Comparison Setup](../../app/main.py) · [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R06 | Column Mapping | [R06 specification](R06-column-mapping.md) | Approved | Documented | In Progress | [Comparison Setup](../../app/main.py) · [Mapping](../../src/diffiq/domain/mapping.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |
| R07 | Key Selection and Validation | [R07 specification](R07-key-selection-and-validation.md) | Approved | Documented | In Progress | [Comparison Setup](../../app/main.py) · [Key analysis](../../src/diffiq/services/key_analysis.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |
| R08 | Duplicate Handling | [R08 specification](R08-duplicate-handling.md) | Approved | Documented | In Progress | [Original diagnostics and preview](../../src/diffiq/services/duplicate_analysis.py) | [Scoped evidence](#r08-duplicate-handling-evidence) | Not Tested |
| R09 | Data Normalization | [R09 specification](R09-data-normalization.md) | Approved | Documented | In Progress | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) | [Scoped evidence](#r09-normalization-evidence) | Not Tested |
| R10 | Comparison Rules and Tolerances | [R10 specification](R10-comparison-rules-and-tolerances.md) | Approved | Documented | In Progress | [Comparison evaluation](../../src/diffiq/domain/comparison_evaluation.py) | [Scoped evidence](#r10-comparison-rule-evidence) | Not Tested |
| R11 | Reconciliation Engine | [R11 specification](R11-reconciliation-engine.md) | Approved | Documented | In Progress | [Admission](../../src/diffiq/services/comparison_setup.py) · [Preparation](../../src/diffiq/domain/reconciliation_preparation.py) · [Execution and publication](../../src/diffiq/services/comparison_setup.py) | [Scoped evidence](#r11-application-and-lifecycle-evidence) | Not Tested |
| R12 | Results Dashboard | [R12 specification](R12-results-dashboard.md) | Approved | Documented | In Progress | [Dashboard](../../app/results_dashboard.py) | [Scoped evidence](#r12-dashboard-and-acceptance-evidence) | Not Tested |
| R13 | Detailed Mismatch Analysis | [R13 specification](R13-detailed-mismatch-analysis.md) | Approved | Documented | Implemented | [Investigation](../../app/investigation_ui.py) · [Queries](../../src/diffiq/services/investigation_queries.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R14 | Report Generation and Export | [R14 specification](R14-report-generation-and-export.md) | Approved | Documented | In Progress | [Export & Reporting](../architecture/reporting-workflow.md) | [Scoped checks](#r14-integrated-workflow-evidence) | Not Tested |
| R15 | Configuration Persistence | [R15 specification](R15-configuration-persistence.md) | Approved | Documented | Not Started | — | — | Not Tested |
| R16 | Performance and Scalability | [R16 specification](R16-performance-and-scalability.md) | Approved | Documented | Not Started | — | — | Not Tested |
| R17 | Security and Data Privacy | [R17 specification](R17-security-and-data-privacy.md) | Approved | Documented | Not Started | — | — | Not Tested |
| R18 | UI/UX Design | [R18 specification](R18-ui-ux-design.md) | Approved | Documented | Not Started | — | — | Not Tested |

## Decision 49 traceability

[Decision 49](open-decisions.md#decision-49--original-and-prepared-key-diagnostics) applies to R07-FR-002–003, R07-AC-002–003 and downstream preparation under R07-FR-004 and R11.

## Decisions 50–53 traceability

| Decision | Applicable specifications |
| --- | --- |
| [50](open-decisions.md#decision-50--independent-preparation-roles) | R06-BR-002/005, R06-AC-004, R08-FR-002/004, R08-AC-002/004 |
| [51](open-decisions.md#decision-51--typed-excel-errors-in-deduplication) | R08-FR-001/003, R08-BR-002/003/006, R08-AC-001/006/009, R09-AC-008, R11-BR-003 |
| [52](open-decisions.md#decision-52--missing-deduplication-key-components) | R08-FR-002, R08-BR-002/003, R08-AC-003/006, R09-FR-005 |
| [53](open-decisions.md#decision-53--null-equality-in-identical-first-matching) | R08-BR-006, R08-AC-009, R10-FR-007, R11-FR-004 |

## Decisions 54–58 traceability

| Decision | Applicable specifications |
| --- | --- |
| [54](open-decisions.md#decision-54--global-activation-and-overrides) | R09-FR-001/005/008, R09-NFR-001, R09-BR-001/002, R09-AC-002/005/009, R08-FR-003 |
| [55](open-decisions.md#decision-55--unicode-whitespace-and-transformation-order) | R09-FR-002/005/006, R09-BR-001/002, R09-AC-001/005/006 |
| [56](open-decisions.md#decision-56--exact-numeric-conversion) | R09-FR-003, R09-BR-002/004/005, R09-AC-003/007/009 |
| [57](open-decisions.md#decision-57--temporal-conversion) | R09-FR-004, R09-BR-003, R09-AC-004/009 |
| [58](open-decisions.md#decision-58--boolean-conversion) | R09-FR-006, R09-BR-002, R09-AC-006 |

## Decisions 59–61 traceability

| Decision | Applicable specifications |
| --- | --- |
| [59](open-decisions.md#decision-59--configurable-rounding-convention-scale-and-carry) | R10-FR-005/009, R10-BR-003–006, R10-AC-006/009/010 |
| [60](open-decisions.md#decision-60--domain-specific-temporal-semantics) | R10-FR-006, R10-BR-006, R10-AC-007/009 |
| [61](open-decisions.md#decision-61--exact-tolerance-parameter-bounds) | R10-FR-002–004/006, R10-BR-002/006, R10-AC-002–005/007/010 |

## M-03 approved resolutions

| Decision | Existing specification references | Implementation evidence |
| --- | --- | --- |
| [46](open-decisions.md#decision-46--missing-expected-worksheet) | R15-FR-006–009, R15-BR-003, R15-AC-003–004 | R15 import pending |
| [47](open-decisions.md#decision-47--changed-input-file-format) | R15-FR-006–009, R15-BR-005–006, R15-AC-003–005 | R15 remapping pending |
| [48](open-decisions.md#decision-48--inactive-mode-specific-and-format-specific-settings) | R04-FR-006, R04-BR-004–005, R04-AC-007, R15-FR-003–005, R15-FR-010, R15-AC-001, R15-AC-007 | R04 mode compatibility and future R15 round trip |

## Granular traceability

Each acceptance criterion links to the approved statement IDs it verifies. R01–R03 record implementation and acceptance evidence below. Later implementation and test references are pending.

### M-04 — Latest-result retention

[Decision 21](open-decisions.md#resolved-decisions) is traced through existing statements and acceptance criteria. Implementation and test references remain pending.

| Coverage | Approved statements | Acceptance criteria |
| --- | --- | --- |
| Input replacement and reparsing | R02-BR-005 | [R02-AC-014](R02-data-ingestion-and-parsing.md#acceptance-criteria) |
| Provenance, new success and failed attempt | R11-FR-011, R11-BR-009 | [R11-AC-012](R11-reconciliation-engine.md#acceptance-criteria) |
| Stale-result export | R14-BR-001 | [R14-AC-012](R14-report-generation-and-export.md#acceptance-criteria) |
| Complete access, eviction and cleanup | R16-FR-007, R16-BR-005 | [R16-AC-007](R16-performance-and-scalability.md#acceptance-criteria) |
| Stale-result UX and view-only preferences | R18-BR-003, R11-BR-009, R16-FR-007 | [R18-AC-010](R18-ui-ux-design.md#acceptance-criteria) |

### M-06 and L-02 — Clearing and report metric status

[Decisions 22 and 23](open-decisions.md#resolved-decisions) reuse existing requirement IDs. Implementation and runtime verification remain pending.

| Coverage | Approved statements | Acceptance criteria |
| --- | --- | --- |
| Application guard, active ownership and cleanup | R16-FR-007, R16-BR-005, R17-BR-006 | [R16-AC-007](R16-performance-and-scalability.md#acceptance-criteria) · [R17-AC-009](R17-security-and-data-privacy.md#acceptance-criteria) |
| UI availability, explanation and confirmation | R18-FR-013, R16-FR-007 | [R18-AC-010](R18-ui-ux-design.md#acceptance-criteria) |
| Metric states, scope and presentation | R11-BR-007, R12-BR-008, R14-BR-004 | [R12-AC-009](R12-results-dashboard.md#acceptance-criteria) · [R14-AC-009](R14-report-generation-and-export.md#acceptance-criteria) |

### M-02 — Empty datasets and formula caches

[Decision 26](open-decisions.md#m-02-resolution) traces to existing statements and criteria. Future checks do not change implementation or verification status.

| Coverage | Approved statements | Acceptance criteria |
| --- | --- | --- |
| Selection, blank input and valid header-only ingestion | R01-NFR-001, R02-FR-011, R02-BR-001, R02-BR-004 | R01-AC-007, R02-AC-010 |
| Header-only schema and unavailable inference evidence | R03-BR-005, R05-BR-001, R07-FR-003 | R03-AC-008, R05-AC-005, R07-AC-003 |
| Zero-record outcomes and acceptance | R11-BR-007, R11-BR-008, R12-BR-003, R12-BR-004, R14-BR-004 | R11-AC-010, R12-AC-007, R12-AC-009, R14-AC-009 |
| Passive workbook modes, cache blocker and recovery | R02-FR-008, R02-FR-012, R17-FR-005, R18-FR-015 | R02-AC-011, R02-AC-012, R17-AC-003, R18-AC-012 |

### R02 product decision coverage

[Decisions 27–41](open-decisions.md#r02-product-decision-resolution) map to approved specification and acceptance IDs. Existing R01 selection and scoped R02 headless evidence are listed separately from integrated acceptance.

| Decision | Statements | Verification |
| --- | --- | --- |
| 27 — D1 | R02-BR-002 | R02-AC-001 |
| 28 — D2 | R02-FR-014 | R02-AC-017 |
| 29 — D3 | R02-FR-015 | R02-AC-018 |
| 30 — D4 | R02-FR-008, R02-FR-012, R17-FR-004 | R02-AC-011, R02-AC-012, R17-AC-003 |
| 31 — D5 | R01-FR-002, R02-FR-002, R02-FR-011, R17-FR-003 | R01-AC-002, R02-AC-010, R17-AC-002 |
| 32 — D6 | R02-FR-003, R02-FR-010, R02-BR-005 | R02-AC-003, R02-AC-014 |
| 33 — D7.1 | R02-FR-004, R02-BR-007 | R02-AC-009, R02-AC-010 |
| 34 — D7.2 | R02-BR-002, R02-BR-003, R03-BR-004, R09-BR-002 | R02-AC-008 |
| 35 — D8 | R02-FR-005, R02-FR-010, R02-BR-005, R15-FR-007, R18-FR-002 | R02-AC-014, R05-AC-006, R15-AC-003, R18-AC-002, R18-AC-010 |
| 36 — D9 | R02-FR-001, R02-FR-002, R02-FR-012, R02-BR-001, R02-BR-007 | R02-AC-005, R02-AC-006, R02-AC-010 |
| 37 — D10 | R02-FR-009, R02-FR-013, R13-FR-007, R14-FR-003 | R02-AC-013, R02-AC-016, R13-AC-006, R14-AC-002 |
| 38 — D11 | R02-FR-014, R03-FR-004, R07-BR-003, R08-BR-006, R09-BR-002, R10-BR-003, R11-BR-003, R11-BR-007, R12-BR-004, R13-FR-007, R14-FR-003, R15-FR-002 | R02-AC-017, R03-AC-008, R06-AC-004, R07-AC-004, R08-AC-009, R09-AC-008, R10-AC-008, R11-AC-008, R11-AC-010, R12-AC-007, R13-AC-006, R14-AC-002, R15-AC-001 |
| 39 — D12 | R02-BR-003, R02-BR-007, R02-FR-009 | R02-AC-006, R02-AC-013 |
| 40 — D14 | R01-FR-002, R02-FR-011, R17-FR-003 | R02-AC-010, R17-AC-002 |
| 41 — D13 | R02-FR-001, R02-FR-014 | R02-AC-005, R02-AC-017 |

### R01 — [Data Source Selection](R01-data-source-selection.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R01-FR-001 | Functional requirement | Dataset selection | — | [Selection service](../../src/diffiq/services/dataset_selection.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) | Not Tested |
| R01-FR-002 | Functional requirement | Supported formats | — | [Excel inspector](../../src/diffiq/ingestion/excel.py) · [Delimited inspector](../../src/diffiq/ingestion/delimited.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [Excel tests](../../tests/integration/test_excel_selection.py) | Not Tested |
| R01-FR-003 | Functional requirement | Format pairing | — | [Selection service](../../src/diffiq/services/dataset_selection.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) | Not Tested |
| R01-FR-004 | Functional requirement | Independent configuration | — | [Selection service](../../src/diffiq/services/dataset_selection.py) · [Data Sources](../../app/main.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-FR-005 | Functional requirement | Worksheet listing | — | [Excel inspector](../../src/diffiq/ingestion/excel.py) | [Excel tests](../../tests/integration/test_excel_selection.py) | Not Tested |
| R01-FR-006 | Functional requirement | Worksheet selection | — | [Selection service](../../src/diffiq/services/dataset_selection.py) · [Data Sources](../../app/main.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-FR-007 | Functional requirement | Dataset replacement | — | [Selection service](../../src/diffiq/services/dataset_selection.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-FR-008 | Functional requirement | Unsupported format | — | [Selection service](../../src/diffiq/services/dataset_selection.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) | Not Tested |
| R01-FR-009 | Functional requirement | Invalid input | — | [Selection service](../../src/diffiq/services/dataset_selection.py) · [Excel inspector](../../src/diffiq/ingestion/excel.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [Excel tests](../../tests/integration/test_excel_selection.py) | Not Tested |
| R01-NFR-001 | Non-functional requirement | Input limits | — | [Selection service](../../src/diffiq/services/dataset_selection.py) · [Excel inspector](../../src/diffiq/ingestion/excel.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [Excel tests](../../tests/integration/test_excel_selection.py) | Not Tested |
| R01-BR-001 | Business rule | Explicit execution | — | [Data Sources](../../app/main.py) | [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-BR-002 | Business rule | Replacement state | — | [Selection service](../../src/diffiq/services/dataset_selection.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) | Not Tested |
| R01-BR-003 | Business rule | Execution prerequisites | — | [Data Sources](../../app/main.py) | [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-AC-001 | Acceptance criterion | Excel preparation | R01-FR-001, R01-FR-002, R01-FR-005, R01-FR-006 | [Excel inspector](../../src/diffiq/ingestion/excel.py) · [Data Sources](../../app/main.py) | [Excel tests](../../tests/integration/test_excel_selection.py) · [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-AC-002 | Acceptance criterion | Delimited preparation | R01-FR-001, R01-FR-002, R01-FR-003, R01-FR-004 | [Selection service](../../src/diffiq/services/dataset_selection.py) · [Delimited inspector](../../src/diffiq/ingestion/delimited.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-AC-003 | Acceptance criterion | Cross-format preparation | R01-FR-002, R01-FR-003 | [Selection service](../../src/diffiq/services/dataset_selection.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-AC-004 | Acceptance criterion | Invalid and unsupported inputs | R01-FR-008, R01-FR-009 | [Selection service](../../src/diffiq/services/dataset_selection.py) · [Excel inspector](../../src/diffiq/ingestion/excel.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [Excel tests](../../tests/integration/test_excel_selection.py) | Not Tested |
| R01-AC-005 | Acceptance criterion | Execution gating | R01-BR-001, R01-BR-003 | [Data Sources](../../app/main.py) | [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-AC-006 | Acceptance criterion | Replacement | R01-FR-007, R01-BR-002 | [Selection service](../../src/diffiq/services/dataset_selection.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [UI tests](../../tests/integration/test_app.py) | Not Tested |
| R01-AC-007 | Acceptance criterion | Input-limit enforcement | R01-NFR-001 | [Selection service](../../src/diffiq/services/dataset_selection.py) · [Excel inspector](../../src/diffiq/ingestion/excel.py) | [Selection tests](../../tests/unit/test_dataset_selection.py) · [Excel tests](../../tests/integration/test_excel_selection.py) | Not Tested |

#### R01 selection evidence

The R01 requirement remains In Progress. The results below distinguish completed checks from downstream obligations. [Streamlit tests](../../tests/integration/test_app.py) · [Selection tests](../../tests/unit/test_dataset_selection.py) · [Excel selection tests](../../tests/integration/test_excel_selection.py)

| Criterion | Result | Evidence and remaining verification |
| --- | --- | --- |
| R01-AC-001 | Passed | Excel preparation with sole and explicit worksheet selection, worksheet changes and side independence. Selection tests cover workbook order, visibility, chart exclusion and absent eligible sheets. |
| R01-AC-002 | Passed | CSV and TSV preparation, independent settings, and automatic and manual delimiter selection. Automated cases cover same-format pairing, all extensions and case, wide encoding admission and binary rejection. |
| R01-AC-003 | Partial | Excel and delimited datasets prepare independently in both orientations. A reconciliation execution consuming the pair remains pending under R11. |
| R01-AC-004 | Passed | Invalid, unsupported and inaccessible inputs and worksheet rejection are covered at the selection service and UI boundaries. |
| R01-AC-005 | Partial | Missing and failed inputs keep preparation blocked. Upload and rerun start no parsing or execution. Verify the future R11 Run command with both orientations and failed ingestion. |
| R01-AC-006 | Partial | Replacement, removal and worksheet changes invalidate the affected preparation, preserving the opposite side. R03 verifies preview and profile invalidation. R05 verifies schema invalidation and refresh after input replacement. Retained results, configured comparison rules and downstream configuration remain pending. |
| R01-AC-007 | Passed | Selection byte and actual archive expansion, unsafe inputs, ownership and cleanup limits passed at the configured boundaries. Deployment capacity remains separate. |

### R02 — [Data Ingestion and Parsing](R02-data-ingestion-and-parsing.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R02-FR-001 | Functional requirement | Excel parsing settings | — | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-002 | Functional requirement | Delimited parsing settings | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) | Not Tested |
| R02-FR-003 | Functional requirement | Delimiter review and override | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) | Not Tested |
| R02-FR-004 | Functional requirement | Quoted fields | — | [Tokenizer](../../src/diffiq/ingestion/delimited_records.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) | Not Tested |
| R02-FR-005 | Functional requirement | Independent parsing | — | [Ingestion service](../../src/diffiq/services/dataset_ingestion.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-006 | Functional requirement | Generated names | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-007 | Functional requirement | Ambiguous names | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-008 | Functional requirement | Formula modes | — | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-009 | Functional requirement | Record traceability | — | [Dataset contracts](../../src/diffiq/domain/dataset.py) · [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-010 | Functional requirement | Reparsing | — | [Ingestion service](../../src/diffiq/services/dataset_ingestion.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-011 | Functional requirement | Parsing validation | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Decoder](../../src/diffiq/ingestion/text_encoding.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-012 | Functional requirement | Missing formula cache reporting | — | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-013 | Functional requirement | Malformed record diagnostics and retry | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Decoder](../../src/diffiq/ingestion/text_encoding.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-014 | Functional requirement | Excel error policy | — | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-FR-015 | Functional requirement | Merged ranges | — | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-NFR-001 | Non-functional requirement | Header row usability | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-NFR-002 | Non-functional requirement | Resource and security validation | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Session resources](../../src/diffiq/infrastructure/session_resources.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-BR-001 | Business rule | Column boundaries and retention | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-BR-002 | Business rule | Original value fidelity | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-BR-003 | Business rule | Null and text distinctions | — | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-BR-004 | Business rule | Original data integrity | — | [Ingestion service](../../src/diffiq/services/dataset_ingestion.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-BR-005 | Business rule | Dependent state | — | [Ingestion service](../../src/diffiq/services/dataset_ingestion.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-BR-006 | Business rule | Passive workbook ingestion | — | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-BR-007 | Business rule | Lossless error handling | — | [Tokenizer](../../src/diffiq/ingestion/delimited_records.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-001 | Acceptance criterion | Default Excel parsing | R02-FR-001, R02-BR-002 | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-002 | Acceptance criterion | Default CSV and TSV parsing | R02-FR-002, R02-FR-003 | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) | Not Tested |
| R02-AC-003 | Acceptance criterion | Delimiter review and override | R02-FR-002, R02-FR-003 | [Streamlit tests](../../tests/integration/test_app.py) · [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) | Passed |
| R02-AC-004 | Acceptance criterion | Independent parsing | R02-FR-005 | [Ingestion service](../../src/diffiq/services/dataset_ingestion.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-005 | Acceptance criterion | Header positioning and headerless data | R02-FR-001, R02-FR-002, R02-FR-006, R02-NFR-001 | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-006 | Acceptance criterion | Footer and empty row controls | R02-FR-001, R02-FR-002, R02-FR-012 | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-007 | Acceptance criterion | Column retention and naming | R02-FR-006, R02-FR-007, R02-BR-001 | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-008 | Acceptance criterion | Delimited value fidelity | R02-BR-002, R02-BR-003 | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) | Not Tested |
| R02-AC-009 | Acceptance criterion | Quoted field parsing | R02-FR-002, R02-FR-004, R02-BR-007 | [Tokenizer](../../src/diffiq/ingestion/delimited_records.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) | Not Tested |
| R02-AC-010 | Acceptance criterion | Invalid input handling | R02-FR-011, R02-BR-007 | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Decoder](../../src/diffiq/ingestion/text_encoding.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-011 | Acceptance criterion | Formula modes | R02-FR-008, R02-BR-006 | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-012 | Acceptance criterion | Missing cache | R02-FR-012 | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-013 | Acceptance criterion | Original record lineage | R02-FR-009, R02-BR-004 | [Dataset contracts](../../src/diffiq/domain/dataset.py) · [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-014 | Acceptance criterion | Configuration changes | R02-FR-005, R02-FR-010, R02-BR-004, R02-BR-005 | [Ingestion service](../../src/diffiq/services/dataset_ingestion.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-015 | Acceptance criterion | Limit violations | R02-NFR-002 | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Session resources](../../src/diffiq/infrastructure/session_resources.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-016 | Acceptance criterion | Malformed record diagnostics and retry | R02-FR-013, R02-BR-007 | [Delimited adapter](../../src/diffiq/ingestion/delimited_parser.py) · [Decoder](../../src/diffiq/ingestion/text_encoding.py) · [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Delimited tests](../../tests/unit/test_delimited_ingestion.py) · [Ingestion lifecycle tests](../../tests/integration/test_dataset_ingestion.py) · [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-017 | Acceptance criterion | Excel error ingestion | R02-FR-014, R02-FR-012 | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |
| R02-AC-018 | Acceptance criterion | Merged range ingestion | R02-FR-015, R02-FR-006, R02-FR-007 | [Excel adapter](../../src/diffiq/ingestion/excel_parser.py) | [Excel tests](../../tests/integration/test_excel_ingestion.py) | Not Tested |

#### R02 headless implementation evidence

These observations are scoped to the headless adapters and application service. Integrated R02 acceptance stays Not Tested. UI, profiling, reconciliation, retained-result and hosted performance verification remain pending.

| Criteria | Observed headless verification |
| --- | --- |
| R02-AC-002–004 | Content-based CSV/TSV detection, manual/custom and single-column settings, ambiguous sample review and per-side settings isolation. |
| R02-AC-005–009 | Original logical position, positional footer, physical-blank marker and null-only filtering, generated and duplicate labels, quoted/unquoted empty distinctions, strict grammar and original text. |
| R02-AC-010, R02-AC-015–016 | Strict BOM-aware decoding and no fallback, decoded NUL rejection, valid header-only and blank rejection cases, malformed diagnostics and position, actual parser bounds, retry and lease cleanup. |
| R02-AC-013–014 | Original logical records and physical spans, ingested positions, independent drafts, apply/retry, stale-completion rejection and immutable dataset versions. |

| Criteria | Observed headless Excel verification |
| --- | --- |
| R02-AC-001, R02-AC-005–007 | Exact worksheet selection, native fidelity and format/epoch evidence, positional header and footer, null-only rows, original positions, duplicate labels and header-only schema. |
| R02-AC-011–012 | Passive cached and formula-text modes, stale-cache warning, qualified formula forms, and distinct missing, indeterminate, empty-string and genuine null states. |
| R02-AC-017–018 | Default rejection and optional preservation of typed data-cell errors, blocking typed headers under Decision 41, literal lookalike labels, preserved merge ranges and nulls, and blocking inconsistent non-anchor storage. |
| R02-AC-010, R02-AC-013–016 | Exact Strict/Transitional worksheet alignment, actual-coordinate and XML resource bounds, actionable diagnostics, headless cross-format lifecycle and stale worksheet completion fencing. |

[R02 delimited tests](../../tests/unit/test_delimited_ingestion.py) · [R02 application lifecycle tests](../../tests/integration/test_dataset_ingestion.py)

#### R02 integrated acceptance

Streamlit controls were verified in a local Edge browser with real file uploads and user interactions. The [Streamlit test harness](../../tests/integration/test_app.py) separately covers state and rendered output. The [delimited parser](../../tests/unit/test_delimited_ingestion.py), [Excel adapter](../../tests/integration/test_excel_ingestion.py) and [ingestion lifecycle](../../tests/integration/test_dataset_ingestion.py) suites supply value-level, ownership, resource and concurrency evidence. Full R02 acceptance remains Not Tested while the partial criteria below remain open.

| Criterion | Result | Evidence and remaining verification |
| --- | --- | --- |
| R02-AC-001 | Passed | Browser default Excel ingestion with populated and empty rows. Adapter tests verify native numeric and mixed kinds, lexical precision, format and epoch evidence. |
| R02-AC-002 | Passed | CSV and TSV automatic detection, final row and empty-row behavior covered by the browser, Streamlit harness and parser tests. |
| R02-AC-003 | Passed | Browser ambiguity and manual/custom recovery, and parser tests for manual precedence, single-column mode and metadata passed. R03 tests verify parsed columns and values after manual and custom overrides. |
| R02-AC-004 | Passed | Browser and integration tests cover independent settings and datasets before and after applying a change. |
| R02-AC-005 | Passed | Positional headers and headerless parsing in both adapters, with stable original positions and generated labels. |
| R02-AC-006 | Passed | Streamlit footer edits and parser cases for original positional scope, both empty-row options, multiline records, typed values and Decision 39. |
| R02-AC-007 | Partial | Retained header-only columns, original naming positions and duplicate and generated collisions pass in adapter tests. R03 verifies distinct preview/profile columns despite duplicate labels. R05 verifies schema ambiguity reporting. R06 mapping consumption remains pending. |
| R02-AC-008 | Passed | Delimited tests verify exact text, whitespace, leading zeros, literal tokens, nulls, quoted empty fields and strict widths. |
| R02-AC-009 | Passed | Tokenizer tests cover configurable grammar, escaped and multiline fields, and malformed input rejection. |
| R02-AC-010 | Partial | Browser malformed and header-only inputs, blocked preparation, and adapter tests for encodings, BOM, NUL, blank files, strict structure and original retention. R11 checks block execution on unavailable or unapplied inputs. See the application lifecycle evidence. |
| R02-AC-011 | Passed | Browser formula-text selection and cached-mode status. Adapter tests and independent Excel fixtures verify qualified formula types and passive reading. |
| R02-AC-012 | Passed | Browser cache failure, cell location, retry and formula-text recovery. Raw cache tests distinguish missing, empty, indeterminate and genuine blank cells. |
| R02-AC-013 | Partial | Exact original logical, physical and worksheet locators, scoped IDs and re-ingestion versions are verified. R03 verifies location display and retained lineage. Carry the evidence through R11, R13 and R14. |
| R02-AC-014 | Partial | Explicit browser actions, discard, side isolation, and readiness transitions. Lifecycle tests verify stale completions, duplicate active requests and failed versions. R03 verifies preview and profile lifecycle. R05 verifies schema draft preservation and invalidation. Mapping and retained-result freshness remain pending. |
| R02-AC-015 | Partial | Existing tests exercise actual expansion, sparse coordinates, parsing caps, ownership and lease cleanup. Measure peak re-ingestion and concurrent resource capacity under R16. |
| R02-AC-016 | Partial | Browser width diagnostics and retry, plus tested location and correction cases. Verify restored reconciliation eligibility through the R11 execution path. |
| R02-AC-017 | Passed | Browser default reject and opt-in preserve on a typed Excel data error. Adapter tests cover cached and native errors, literal lookalikes and Decision 41 header recovery. |
| R02-AC-018 | Passed | Adapter tests cover merged metadata, original stored anchors, absent members and rejection of inconsistent non-anchor storage. |

### R03 — [Data Preview and Profiling](R03-data-preview-and-profiling.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R03-FR-001 | Functional requirement | Automatic basic profiling | — | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-FR-002 | Functional requirement | Configurable preview | — | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-FR-003 | Functional requirement | On-demand detailed profiling | — | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-FR-004 | Functional requirement | Detailed statistics | — | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-FR-005 | Functional requirement | Statistics presentation | — | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-FR-006 | Functional requirement | Profiling prerequisites and failure | — | [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-NFR-001 | Non-functional requirement | Resource-aware profiling | — | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-BR-001 | Business rule | Preview order | — | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-BR-002 | Business rule | Preview and execution independence | — | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Not Tested |
| R03-BR-003 | Business rule | Statistics population | — | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-BR-004 | Business rule | Original record integrity | — | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-BR-005 | Business rule | Informational type inference | — | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) · [Schema inference](../../src/diffiq/domain/schema_inference.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Not Tested |
| R03-BR-006 | Business rule | Profiling invalidation | — | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-AC-001 | Acceptance criterion | Automatic basic profiles | R03-FR-001 | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-AC-002 | Acceptance criterion | Independent previews | R03-FR-001, R03-FR-002, R03-BR-001 | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-AC-003 | Acceptance criterion | Preview effect on processing | R03-FR-002, R03-BR-002, R03-BR-003, R03-BR-004 | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Not Tested |
| R03-AC-004 | Acceptance criterion | On-demand profiling | R03-FR-001, R03-FR-003 | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-AC-005 | Acceptance criterion | Null, distinct, and sample statistics | R03-FR-004, R03-FR-005, R03-BR-003 | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-AC-006 | Acceptance criterion | Exact duplicate statistics | R03-FR-004, R03-FR-005, R03-BR-003 | [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-AC-007 | Acceptance criterion | Type-appropriate statistics | R03-FR-004, R03-FR-005 | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-AC-008 | Acceptance criterion | Informational inference and preservation | R03-FR-004, R03-BR-004, R03-BR-005 | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) · [Schema inference](../../src/diffiq/domain/schema_inference.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Not Tested |
| R03-AC-009 | Acceptance criterion | Parsing changes | R03-BR-003, R03-BR-006 | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-AC-010 | Acceptance criterion | Failure handling | R03-FR-006, R03-BR-004 | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |
| R03-AC-011 | Acceptance criterion | Profiling resource limits | R03-NFR-001, R03-FR-006 | [Data Sources](../../app/main.py) · [Profiling service](../../src/diffiq/services/dataset_profiling.py) · [Statistics](../../src/diffiq/domain/profiling.py) | [Streamlit tests](../../tests/integration/test_app.py) · [Profiling tests](../../tests/integration/test_dataset_profiling.py) | Passed |


#### R03 preview and profiling evidence

Decisions [42–45](open-decisions.md#r03-product-decision-resolution) verify the interpretation of R03-FR-004–005 and R03-BR-003–005 through AC-005–008. Requirement-level verification stays Not Tested where downstream assertions remain open.

| Criterion | Evidence status | Observed scope or remaining assertion |
| --- | --- | --- |
| R03-AC-001 | Passed | Excel and delimited browser and Streamlit previews show independent metadata, parsed columns and dimensions. |
| R03-AC-002 | Passed | Ordered 100-row default, smaller complete dataset and configurable per-side rows. Duplicate labels retain distinct columns. |
| R03-AC-003 | Partial | Changing preview size leaves both versions and stored statistics intact. Execute the full-dataset assertion under R11 when the Run workflow exists. |
| R03-AC-004 | Passed | Detailed profiling starts on demand for the selected side only. |
| R03-AC-005 | Passed | Full-population null, error, distinct and sample statistics checked with known denominators. |
| R03-AC-006 | Passed | Exact duplicate excess includes records beyond the preview. Error rows and physically blank rows follow Decisions 44 and 45. |
| R03-AC-007 | Passed | Exact numeric bounds, text lengths, defined zero and unavailable statistics verified. |
| R03-AC-008 | Partial | Core inference works without profiles, original values and coordinates survive, typed Excel errors stay separate, and header-only evidence stays unavailable. Verify preservation of configured comparison types when that workflow exists. |
| R03-AC-009 | Passed | Drafts preserve the current result, apply invalidates the affected side, fresh profiling uses the new version, and stale completion cannot publish. |
| R03-AC-010 | Passed | Missing ingestion is rejected and an induced profiling failure is sanitized. The parsed dataset survives. |
| R03-AC-011 | Passed | Operations over the configured profiling limit reject explicitly while preserving the dataset. Hosted resource qualification remains an R16 obligation. |

### R04 — [Comparison Modes](R04-comparison-modes.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R04-FR-001 | Functional requirement | Mode selection | — | [Mode policy](../../src/diffiq/domain/comparison.py) · [Comparison Setup](../../app/main.py) | [Comparison tests](../../tests/integration/test_comparison_setup.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R04-FR-002 | Functional requirement | Key-based pairing and results | — | — | — | Not Tested |
| R04-FR-003 | Functional requirement | Positional pairing and results | — | — | — | Not Tested |
| R04-FR-004 | Functional requirement | Positional alignment warning | — | [Comparison Setup](../../app/main.py) | [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R04-FR-005 | Functional requirement | Keyless occurrence matching | — | — | — | Not Tested |
| R04-FR-006 | Functional requirement | Mode validation | — | [Mode policy](../../src/diffiq/domain/comparison.py) · [Setup service](../../src/diffiq/services/comparison_setup.py) | [Comparison tests](../../tests/integration/test_comparison_setup.py) | Not Tested |
| R04-BR-001 | Business rule | Exact reconciliation keys | — | — | — | Not Tested |
| R04-BR-002 | Business rule | Positional duplicates and lineage | — | — | — | Not Tested |
| R04-BR-003 | Business rule | Multiset, attribution, and surplus | — | — | — | Not Tested |
| R04-BR-004 | Business rule | Keyless rule restrictions | — | [Mode policy](../../src/diffiq/domain/comparison.py) | [Comparison tests](../../tests/integration/test_comparison_setup.py) | Not Tested |
| R04-BR-005 | Business rule | Mode changes | — | [Setup service](../../src/diffiq/services/comparison_setup.py) | [Comparison tests](../../tests/integration/test_comparison_setup.py) · [Streamlit tests](../../tests/integration/test_app.py) | Passed |
| R04-AC-001 | Acceptance criterion | Key-based outcomes and order | R04-FR-001, R04-FR-002, R04-BR-001 | — | — | Not Tested |
| R04-AC-002 | Acceptance criterion | Exact key matching | R04-FR-002, R04-BR-001, R07-BR-003, R11-BR-003 | — | — | Not Tested |
| R04-AC-003 | Acceptance criterion | Positional pairing and excess records | R04-FR-001, R04-FR-003, R11-FR-005 | — | — | Not Tested |
| R04-AC-004 | Acceptance criterion | Positional warning and lineage | R04-FR-003, R04-FR-004, R04-BR-002 | [Comparison Setup](../../app/main.py) | [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R04-AC-005 | Acceptance criterion | Keyless multiset | R04-FR-001, R04-FR-005, R04-BR-003, R04-BR-004, R11-FR-006, R11-BR-003, R11-BR-006 | — | — | Not Tested |
| R04-AC-006 | Acceptance criterion | Net keyless surplus | R04-FR-005, R04-BR-003 | — | — | Not Tested |
| R04-AC-007 | Acceptance criterion | Mode validation and readiness | R04-FR-001, R04-BR-001, R04-BR-004, R04-BR-005, R04-FR-006 | [Mode policy](../../src/diffiq/domain/comparison.py) · [Setup service](../../src/diffiq/services/comparison_setup.py) · [Comparison Setup](../../app/main.py) | [Comparison tests](../../tests/integration/test_comparison_setup.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |


#### R04 Comparison Setup evidence

| Scope | Evidence status | Observed behavior or remaining work |
| --- | --- | --- |
| FR-001 | Partial | Three typed modes selectable with a key-based default. Execution support remains in R11. |
| FR-002, FR-003, FR-005 | Open | Keyed, positional and keyless matching and classifications depend on R05–R11. |
| FR-004 | Partial | Comparison Setup explains the alignment risk in row-position mode. Verify applicability once real preprocessing is available. |
| FR-006 | Partial | Mode-specific preliminary policy verified with explicit prerequisite facts. Integrated validators remain downstream. |
| BR-001–003 | Open | Key equality, duplicate/position lineage, and occurrence attribution require preprocessing and execution evidence. |
| BR-004 | Partial | Keyless incompatibilities block without modifying the supplied facts. Verify real rules and keyless signatures under R10 and R11. |
| BR-005 | Passed | Mode changes invalidate prior validation. Same-mode selection and ordinary reruns keep the revision. |
| AC-001 | Open | Default and keyed selection are verified. Pairing, shuffle, classifications and composite keys remain open. |
| AC-002 | Open | Normalization, exact key matching, key errors and continuation dispositions require downstream execution. |
| AC-003 | Open | Row-position selection is verified. Pairing, excess records and alignment after conversion errors remain open. |
| AC-004 | Partial | The visible position warning was verified. Actual preprocessing, conditional warnings and original lineage remain open. |
| AC-005 | Open | Keyless selection is verified. Multiset counts, rounding, null cases, signature errors and attribution require downstream execution. |
| AC-006 | Open | Keyless guidance explains occurrence surplus. Result counts and mode-specific output applicability require R11. |
| AC-007 | Partial | Tested preliminary mode rules, stale settings and dataset evidence, dormant keyed facts, blockers for prohibited keyless settings, and pending facts in Streamlit and Edge. Integrated mappings, keys, rules and execution admission remain open. |

### R05 — [Schema Comparison](R05-schema-comparison.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R05-FR-001 | Functional requirement | Structural comparison | — | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) · [Comparison Setup](../../app/main.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R05-FR-002 | Functional requirement | Column name matching | — | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) · [Comparison Setup](../../app/main.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Passed |
| R05-FR-003 | Functional requirement | Schema policies | — | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) · [Comparison Setup](../../app/main.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R05-FR-004 | Functional requirement | Revalidation | — | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R05-BR-001 | Business rule | Informational differences | — | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Passed |
| R05-BR-002 | Business rule | Strict exclusions and type compatibility | — | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R05-BR-003 | Business rule | Flexible policy | — | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R05-AC-001 | Acceptance criterion | Schema report | R05-FR-001 | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) · [Comparison Setup](../../app/main.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Passed |
| R05-AC-002 | Acceptance criterion | Case policy and ambiguity | R05-FR-001, R05-FR-002, R05-FR-004 | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) · [Comparison Setup](../../app/main.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Passed |
| R05-AC-003 | Acceptance criterion | Order and Strict type compatibility | R05-FR-001, R05-BR-001, R05-BR-002, R11-BR-002 | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R05-AC-004 | Acceptance criterion | Strict exclusions, mapping, and blocking | R05-FR-001, R05-FR-003, R05-FR-004, R05-BR-002 | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R05-AC-005 | Acceptance criterion | Flexible mapping and warnings | R05-FR-003, R05-BR-003 | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) · [Comparison Setup](../../app/main.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |
| R05-AC-006 | Acceptance criterion | Invalidation and empty comparison scope | R05-FR-004, R05-BR-002, R05-BR-003 | [Schema core](../../src/diffiq/domain/schema.py) · [Schema service](../../src/diffiq/services/schema_comparison.py) · [Comparison Setup](../../app/main.py) | [Schema tests](../../tests/integration/test_schema_comparison.py) · [Streamlit tests](../../tests/integration/test_app.py) | Not Tested |


#### R05 schema comparison evidence

| Scope | Evidence status | Observed behavior or remaining work |
| --- | --- | --- |
| FR-001 | Partial | Original columns, counts, unique common names, side-only columns, ambiguity, inferred kinds and order have evidence. Explicit exclusions require R06. |
| FR-002 | Passed | Default case-insensitive and exact case modes, retained original labels, duplicate and case-fold groups and generated-label collisions verified. |
| FR-003–004 | Partial | Flexible and Strict initial policy, version changes, revalidation and draft behavior verified. Mapping and integrated execution remain pending. |
| BR-001 | Passed | Order and inferred type differences are informational. Header-only, mixed and unavailable type evidence stays distinct. |
| BR-002–003 | Partial | Strict blocks unresolved structural differences and Flexible reports them. Mapping/exclusion resolution and applicable conversions require R06, R09 and R11. |
| AC-001 | Passed | Verified identical and different schemas, counts, original labels, and both sides of unmatched columns. |
| AC-002 | Passed | Verified original case, both case modes, duplicate labels, and case-fold ambiguities without choosing a candidate. |
| AC-003 | Partial | Informational order and inferred type differences preserve original values. Explicit conversions, preparation and execution require R06, R09 and R11. |
| AC-004 | Partial | Strict blocks initial unresolved structural differences. Explicit resolution and execution with remaining valid scope require R06 and R11. |
| AC-005 | Partial | Flexible defaults, informational type warnings and unavailable inference in header-only schemas verified. Mapping validation and execution require R06 and R11. |
| AC-006 | Partial | Case/policy refresh, unchanged draft evidence, and replacement and re-ingestion invalidation verified. Mapping revalidation and empty-scope admission require R06 and R11. |

### R06 — [Column Mapping](R06-column-mapping.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R06-FR-001 | Functional requirement | Automatic suggestions | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Passed |
| R06-FR-002 | Functional requirement | Manual mapping | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Passed |
| R06-FR-003 | Functional requirement | Explicit exclusions and column roles | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |
| R06-FR-004 | Functional requirement | Type information and warnings | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |
| R06-FR-005 | Functional requirement | Mapping validation and revalidation | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |
| R06-BR-001 | Business rule | One-to-one mapping | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Passed |
| R06-BR-002 | Business rule | Excluded column visibility | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |
| R06-BR-003 | Business rule | Explicit conversion | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |
| R06-BR-004 | Business rule | User mapping preservation | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Passed |
| R06-BR-005 | Business rule | Independent key and comparison roles | — | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |
| R06-AC-001 | Acceptance criterion | Automatic suggestions | R06-FR-001 | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Passed |
| R06-AC-002 | Acceptance criterion | Manual mapping lifecycle | R06-FR-002 | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Passed |
| R06-AC-003 | Acceptance criterion | Nonunique and invalid pairs | R06-FR-005, R06-BR-001 | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Passed |
| R06-AC-004 | Acceptance criterion | Exclusion visibility and key roles | R06-FR-003, R06-BR-002, R06-BR-005 | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |
| R06-AC-005 | Acceptance criterion | Type warnings and conversion | R06-FR-004, R06-BR-003 | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |
| R06-AC-006 | Acceptance criterion | Revalidation and comparison readiness | R06-FR-005, R06-BR-004, R06-BR-005 | [Mapping](../../src/diffiq/domain/mapping.py) · [Comparison Setup](../../app/main.py) | [Mapping tests](../../tests/integration/test_column_mapping.py) | Not Tested |

### R07 — [Key Selection and Validation](R07-key-selection-and-validation.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R07-FR-001 | Functional requirement | Key selection and lineage | — | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |
| R07-FR-002 | Functional requirement | Key recommendations | — | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Passed |
| R07-FR-003 | Functional requirement | Key validation and statistics | — | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |
| R07-FR-004 | Functional requirement | Post-processing validation | — | — | — | Not Tested |
| R07-FR-005 | Functional requirement | Invalid key reporting | — | — | — | Not Tested |
| R07-BR-001 | Business rule | Key requirements by mode | — | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |
| R07-BR-002 | Business rule | Recommendation approval | — | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Passed |
| R07-BR-003 | Business rule | Composite nulls | — | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |
| R07-BR-004 | Business rule | Exact normalized equality | — | — | — | Not Tested |
| R07-BR-005 | Business rule | Strict invalid keys | — | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |
| R07-BR-006 | Business rule | Exclude and report invalid keys | — | — | — | Not Tested |
| R07-AC-001 | Acceptance criterion | Single, composite, and excluded keys | R07-FR-001, R07-FR-003, R07-BR-004 | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |
| R07-AC-002 | Acceptance criterion | Recommendations | R07-FR-002, R07-BR-002 | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Passed |
| R07-AC-003 | Acceptance criterion | Key statistics | R07-FR-003, R07-BR-003 | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |
| R07-AC-004 | Acceptance criterion | Composite nulls and policies | R07-FR-003, R07-FR-005, R07-BR-003, R07-BR-005, R07-BR-006, R11-BR-006 | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |
| R07-AC-005 | Acceptance criterion | Collisions and duplicate handling | R07-FR-004, R07-BR-004 | — | — | Not Tested |
| R07-AC-006 | Acceptance criterion | Mode and tolerance restrictions | R07-FR-001, R07-BR-001, R07-BR-004 | [Key analysis](../../src/diffiq/services/key_analysis.py) · [Comparison Setup](../../app/main.py) | [Key tests](../../tests/integration/test_key_analysis.py) | Not Tested |


#### R06 column mapping evidence

| Criterion | Status | Evidence or remaining dependency |
| --- | --- | --- |
| AC-001 | Passed | Visible suggestions, case settings, ambiguity and explicit activation. |
| AC-002 | Passed | Manual create, override, edit and remove by identity. |
| AC-003 | Passed | Conflicting, invalid, stale and ambiguous name-only bindings rejected. |
| AC-004 | Partial | Exclusions, original visibility, retained key role and empty-scope blocker. Execution, statistics and original details remain downstream. |
| AC-005 | Partial | Inferred types and warnings retained. Conversion and preparation require R09/R11. |
| AC-006 | Partial | Revalidation after case setting, replacement and re-ingestion verified. Actual admission requires R11. |

#### R07 original key evidence

| Criterion | Status | Evidence or remaining dependency |
| --- | --- | --- |
| AC-001 | Partial | Explicit ordered keys, invalid mapping rejection and excluded pair retention. Matching and investigation remain downstream. |
| AC-002 | Passed | Bounded two-sided single and composite recommendations, exact original diagnostics and explicit acceptance. |
| AC-003 | Partial | Original counts and stage labels verified. Prepared conversion and compatibility remain downstream. |
| AC-004 | Partial | Null/error diagnostics, union accounting and policies verified. Final classification requires R09/R11. |
| AC-005 | Partial | R09 verifies pre-removal collisions. Final surviving-key validation and residual policy require R11. |
| AC-006 | Partial | Mode applicability and dormant settings verified. Exact normalized matching requires R10/R11. |

R05-AC-004–006 gain preliminary mapping/exclusion, revalidation and empty-scope evidence. R04-AC-007 gains actual mapping and key selection evidence. R01-AC-006 and R02-AC-007/013/014 gain version-bound mapping evidence where applicable. Dependent execution and prepared assertions remain open.

[Execution admission tests](../../tests/integration/test_execution_admission.py) now verify the R07-AC-003 preliminary key check for a known incompatible ordinary-excluded active key, pending compatible explicit conversion, composite keys and current versions. [Preparation tests](../../tests/integration/test_reconciliation_preparation.py) add actual-domain, post-deduplication collision and distinct key-error evidence for R07-AC-003–005. Key matching and full statistics remain pending.

### R08 — [Duplicate Handling](R08-duplicate-handling.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R08-FR-001 | Functional requirement | Duplicate detection | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-FR-002 | Functional requirement | Deduplication configuration | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-FR-003 | Functional requirement | Independent deduplication preview | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-FR-004 | Functional requirement | Deduplication strategies | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-FR-005 | Functional requirement | Ordering ties | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-FR-006 | Functional requirement | Deduplication audit | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-FR-007 | Functional requirement | Residual duplicate policies | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-FR-008 | Functional requirement | Duplicate exclusions | — | — | — | Not Tested |
| R08-BR-001 | Business rule | Working records and original lineage | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-BR-002 | Business rule | Duplicate basis | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-BR-003 | Business rule | Validation before removal | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-BR-004 | Business rule | Unresolved ties | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-BR-005 | Business rule | Strict residual duplicates | — | — | — | Not Tested |
| R08-BR-006 | Business rule | Exact identical-first and residual matching | — | — | — | Not Tested |
| R08-BR-007 | Business rule | Mode applicability | — | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-AC-001 | Acceptance criterion | Duplicate detection and counts | R08-FR-001 | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Passed |
| R08-AC-002 | Acceptance criterion | Independent opt-in and preview | R08-FR-002, R08-FR-003, R08-BR-001 | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-AC-003 | Acceptance criterion | Deduplication basis and ingested order | R08-FR-002, R08-FR-004, R08-BR-002 | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Passed |
| R08-AC-004 | Acceptance criterion | Order, direction, and nulls | R08-FR-004 | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Passed |
| R08-AC-005 | Acceptance criterion | Tie policies | R08-FR-005, R08-BR-004 | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-AC-006 | Acceptance criterion | Invalid deduplication inputs | R08-BR-003, R11-FR-003 | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |
| R08-AC-007 | Acceptance criterion | Audit completeness and preservation | R08-FR-006, R08-BR-001 | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Passed |
| R08-AC-008 | Acceptance criterion | Strict and cross-dataset exclusion | R08-FR-007, R08-FR-008, R08-BR-005 | — | — | Not Tested |
| R08-AC-009 | Acceptance criterion | Exact identical-first and residuals | R08-FR-007, R08-BR-006, R10-BR-004 | — | — | Not Tested |
| R08-AC-010 | Acceptance criterion | Mode behaviour | R08-FR-002, R08-BR-007 | [Foundation](../../src/diffiq/domain/deduplication.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Duplicate tests](../../tests/integration/test_duplicate_analysis.py) | Not Tested |

#### R08 duplicate handling evidence

Scope includes native input preparation, exact original diagnostics and session-owned prospective audit. Headless checks cover full-population counts and work rejection, and [AppTest](../../tests/integration/test_app.py) covers settings, preview and mode transitions.

| Criterion | Status | Evidence or remaining dependency |
| --- | --- | --- |
| AC-001 | Passed | Exact original groups and Decision 49 reconciliation-key counts verified independently, including the 2 groups / 5 affected / 3 excess fixture and typed error exclusions. |
| AC-002 | Partial | Independent opt-in, single/composite keys, unchanged originals, revision fencing and audit verified. Actual normalized preview is verified. R11 execution revalidation remains. |
| AC-003 | Passed | Original grouping and ingested first/last survivors verified. Actual normalized-only grouping and collision evidence verified with R09. |
| AC-004 | Passed | Native timestamp and numeric ordering, combined precedence, both directions and both null placements verified. Typed conversion of raw text remains in R09. |
| AC-005 | Partial | All tie policies and failed order group preservation verified at preparation. R11 reconciliation and Strict acceptance remain. |
| AC-006 | Partial | Native missing/error inputs and supplied working conversion failures remain distinct, with whole-group order protection. Actual R09 conversion is verified. R11 continuation remains. |
| AC-007 | Passed | Two-sided prospective audit preserves original IDs and locators, strategy and ordering values, group and survivor references, and reasons. Authoritative publication remains in R11. |
| AC-008 | Open | R11 owns residual Strict and union-based cross-side exclusion. |
| AC-009 | Partial | Headless tests exercise exact normalized occurrences, singleton residual tolerance, unresolved groups, null policy and lineage order. |
| AC-010 | Partial | Optional preparation across modes, residual-policy dormancy and the alignment warning verified. Post-preparation positional pairing and keyless counts remain in R11. |

R01-AC-006 and R02-AC-007/013/014 gain side-local preview lifecycle, typed input and lineage evidence. R04-AC-004/007 gain alignment warning and mode-sensitive controls. R06-AC-004 gains independent handling of excluded mapped and unmatched preparation roles. R07-AC-003/005 retain the distinction between original diagnostics and prepared collision evidence.

### R09 — [Data Normalization](R09-data-normalization.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R09-FR-001 | Functional requirement | Normalization settings | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-FR-002 | Functional requirement | String operations | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-FR-003 | Functional requirement | Numeric conversions | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-FR-004 | Functional requirement | Temporal conversions | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-FR-005 | Functional requirement | Null representations | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-FR-006 | Functional requirement | Boolean conversion | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-FR-007 | Functional requirement | Conversion failure policy and retry | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-FR-008 | Functional requirement | Normalization traceability | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-FR-009 | Functional requirement | Key revalidation | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-NFR-001 | Non-functional requirement | Determinism | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-BR-001 | Business rule | Working values only | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-BR-002 | Business rule | Explicit normalization | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-BR-003 | Business rule | Ambiguous date input | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-BR-004 | Business rule | Strict conversion failures | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-BR-005 | Business rule | Reported conversion failures | — | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-AC-001 | Acceptance criterion | String operations and opt-in | R09-FR-002, R09-BR-001, R09-BR-002 | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Passed |
| R09-AC-002 | Acceptance criterion | Overrides, validation, and determinism | R09-FR-001, R09-NFR-001 | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Passed |
| R09-AC-003 | Acceptance criterion | Numeric formats | R09-FR-003, R09-BR-002 | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Passed |
| R09-AC-004 | Acceptance criterion | Temporal formats and ambiguity | R09-FR-004, R09-BR-003 | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Passed |
| R09-AC-005 | Acceptance criterion | Null representation control | R09-FR-005, R09-BR-001, R09-BR-002 | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-AC-006 | Acceptance criterion | Explicit Boolean conversion | R09-FR-006, R09-BR-002 | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Passed |
| R09-AC-007 | Acceptance criterion | Default Strict failures and retry | R09-FR-007, R09-BR-001, R09-BR-004 | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-AC-008 | Acceptance criterion | Report and continue | R09-FR-007, R09-FR-008, R09-BR-001, R09-BR-005, R11-BR-003 | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |
| R09-AC-009 | Acceptance criterion | Traceability, key collisions, and comparison stages | R09-FR-008, R09-FR-009, R09-BR-001, R09-BR-002, R08-BR-006 | [Typed preparation](../../src/diffiq/domain/normalization_prepare.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Settings and integration](../../tests/integration/test_normalization.py) · [Typed oracles](../../tests/integration/test_normalization_values.py) | Not Tested |

#### R09 normalization evidence

Headless verification covers independent settings and typed conversion oracles. [AppTest](../../tests/integration/test_app.py) exercises draft, apply, discard and normalizing preparation. These are setup and preparation checks. Matching, record dispositions, authoritative publication and reports remain downstream.

| Criterion | Status | Evidence or remaining dependency |
| --- | --- | --- |
| AC-001 | Passed | Opt-in Unicode, case, trimming and whitespace transformations and unchanged control columns. |
| AC-002 | Passed | Per-operation overrides, role activation, configuration rejection and deterministic reruns. |
| AC-003 | Passed | Exact numeric oracles, grouping, scientific opt-in, range and no inferred coercion. |
| AC-004 | Passed | Mixed unambiguous formats, explicit no-fallback parsing, timezone instant and date boundaries, DST and precision. |
| AC-005 | Partial | Genuine and derived null states, token settings and preserved originals verified. R10/R11 null match outcomes remain. |
| AC-006 | Passed | Explicit text and numeric token semantics, native Boolean preservation and overlap validation. |
| AC-007 | Partial | Strict preparation, actionable diagnostics and revision-bound retry verified. R11 owns authoritative admission and failure status. |
| AC-008 | Partial | Typed Excel errors, separate failures, and actual R08 failed-order/key preservation verified. R11 owns pairs, signatures, alignment and outcome accounting. |
| AC-009 | Partial | Pre-removal reconciliation and deduplication collisions, original versus prepared evidence, typed ordering, and actual Strict compatibility verified. R10/R11 own comparison and authoritative surviving-key decisions. |

R02-AC-008/013/014/017 and R03-AC-003/008 gain scoped original fidelity and typed error evidence. R05-AC-003 and R06-AC-004/005 gain actual Strict compatibility and independent-role preparation evidence. R07-AC-003–005 and R08-AC-002/003/005/006 gain normalized preparation evidence. Mode-specific alignment and final dispositions remain pending.

### R10 — [Comparison Rules and Tolerances](R10-comparison-rules-and-tolerances.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R10-FR-001 | Functional requirement | Comparison configuration | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-FR-002 | Functional requirement | Absolute tolerance | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-FR-003 | Functional requirement | Relative tolerance | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-FR-004 | Functional requirement | Combined tolerances | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-FR-005 | Functional requirement | Decimal rounding | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-FR-006 | Functional requirement | Temporal tolerance | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-FR-007 | Functional requirement | Null comparison settings | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-FR-008 | Functional requirement | Cell-level outcomes | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-FR-009 | Functional requirement | Rule explanations | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-BR-001 | Business rule | Original and normalized values | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-BR-002 | Business rule | Relative denominator and zero | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-BR-003 | Business rule | Nulls and errors | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-BR-004 | Business rule | Keys, comparison scope, and paired values | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-BR-005 | Business rule | Keyless restrictions | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-BR-006 | Business rule | Incompatible rules | — | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-AC-001 | Acceptance criterion | Exact and normalized outcomes | R10-FR-008, R10-BR-001 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Passed |
| R10-AC-002 | Acceptance criterion | Absolute tolerance boundary | R10-FR-002, R10-FR-008 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Passed |
| R10-AC-003 | Acceptance criterion | Relative boundary and sign | R10-FR-003, R10-BR-002 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Passed |
| R10-AC-004 | Acceptance criterion | Zero denominator | R10-FR-003, R10-BR-002 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Passed |
| R10-AC-005 | Acceptance criterion | Combined policies | R10-FR-002, R10-FR-003, R10-FR-004 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Passed |
| R10-AC-006 | Acceptance criterion | Decimal rounding | R10-FR-005, R10-FR-008, R10-BR-001 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Passed |
| R10-AC-007 | Acceptance criterion | Temporal tolerance | R10-FR-006, R10-BR-006 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Passed |
| R10-AC-008 | Acceptance criterion | Null and conversion outcomes | R10-FR-007, R10-FR-008, R10-BR-003, R10-BR-005 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-AC-009 | Acceptance criterion | Mode restrictions and comparison stages | R10-FR-001, R10-FR-005, R10-BR-004, R10-BR-005, R10-BR-006 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Not Tested |
| R10-AC-010 | Acceptance criterion | Overrides and explanations | R10-FR-001, R10-FR-009, R10-BR-001 | [Evaluation](../../src/diffiq/domain/comparison_evaluation.py) · [Setup](../../src/diffiq/services/comparison_setup.py) | [Exact oracles](../../tests/integration/test_comparison_evaluation.py) · [Prepared integration](../../tests/integration/test_comparison_probe.py) | Passed |

#### R10 comparison rule evidence

Headless and [AppTest](../../tests/integration/test_app.py) evidence covers settings and prescribed-cell evaluation. R11 owns record pairing and published outcomes.

| Criterion | Status | Evidence or remaining dependency |
| --- | --- | --- |
| AC-001 | Passed | Real R09 original equality, normalization-only equality and mismatch with competing configured rules. |
| AC-002 | Passed | Inclusive absolute boundary and just above. |
| AC-003 | Passed | Exact directional relative percentages, positive and negative values, repeating ratio and above boundary. |
| AC-004 | Passed | Zero source behavior and a nonzero source that rounds to zero. |
| AC-005 | Passed | ANY/ALL truth table and independent unrounded operands. |
| AC-006 | Passed | Both midpoint conventions, extreme scales and carry, and all three H-04 fixtures. |
| AC-007 | Passed | Actual offset conversion across DST, temporal domains, valid units, exact threshold precision, and incompatible cases. |
| AC-008 | Partial | Cell null/error precedence and deterministic signature inputs verified. R11 owns actual occurrence and paired record outcomes. |
| AC-009 | Partial | Applied mode restrictions and separate key, identical-first and keyless inputs verified. R11 owns matching and statistics. |
| AC-010 | Passed | Global and pair override application with repeatable, independently inspectable original, prepared and derived evidence. |

R04-AC-007 gains actual rule-mode validation. R06-AC-004 and R07-AC-006 gain separate ordinary and key role evidence. R08-AC-009 and R09-AC-005/008/009 gain comparator and prepared-stage evidence. Authoritative reconciliation and occurrence outcomes remain open.

### R11 — [Reconciliation Engine](R11-reconciliation-engine.md)

[Decision 62](open-decisions.md#decision-62--strict-handling-of-preserved-excel-errors) applies to R09-BR-004 and R11-FR-002, BR-003, AC-003 and AC-008. [Decision 63](open-decisions.md#decision-63--independent-execution-status-and-warnings) applies to R11-FR-010, BR-008–009, AC-006, AC-010 and AC-011.

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R11-FR-001 | Functional requirement | Configuration validation and snapshot | — | [Foundation](../../src/diffiq/services/comparison_setup.py) | [Tests](../../tests/integration/test_execution_admission.py) | Not Tested |
| R11-FR-002 | Functional requirement | Conversion processing | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-FR-003 | Functional requirement | Deduplication and key processing | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-FR-004 | Functional requirement | Key-based matching | — | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-FR-005 | Functional requirement | Row-position matching | — | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-FR-006 | Functional requirement | Keyless occurrence matching | — | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-FR-007 | Functional requirement | Cell outcomes and explanations | — | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-FR-008 | Functional requirement | Record classifications | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-FR-009 | Functional requirement | Reconciliation metrics | — | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-FR-010 | Functional requirement | Execution status | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-FR-011 | Functional requirement | Authoritative execution result | — | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-NFR-001 | Non-functional requirement | Determinism | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-NFR-002 | Non-functional requirement | Presentation independence | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-BR-001 | Business rule | Working data and original lineage | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-BR-002 | Business rule | Stage dependencies and validation gates | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-BR-003 | Business rule | Conversion handling by column role | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-BR-004 | Business rule | Matching safety and mode rules | — | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-BR-005 | Business rule | Paired classification precedence | — | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-BR-006 | Business rule | Stage-based primary outcome and eligibility | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-BR-007 | Business rule | Metric calculations and applicability | — | — | — | Not Tested |
| R11-BR-008 | Business rule | Status and severity independence | — | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Not Tested |
| R11-BR-009 | Business rule | One result across consumers | — | — | — | Not Tested |
| R11-AC-001 | Acceptance criterion | Configuration gate and snapshot | R11-FR-001, R11-BR-008 | [Foundation](../../src/diffiq/services/comparison_setup.py) | [Tests](../../tests/integration/test_execution_admission.py) | Not Tested |
| R11-AC-002 | Acceptance criterion | Processing sequence and Strict schema gate | R11-FR-003, R11-BR-002, R05-BR-002 | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Passed |
| R11-AC-003 | Acceptance criterion | Conversion policies | R11-FR-002, R11-BR-003, R11-BR-008 | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Passed |
| R11-AC-004 | Acceptance criterion | Deduplication and key policies | R11-FR-003, R11-BR-001, R11-BR-002, R11-BR-004 | [Foundation](../../src/diffiq/domain/reconciliation_preparation.py) | [Tests](../../tests/integration/test_reconciliation_preparation.py) | Passed |
| R11-AC-005 | Acceptance criterion | Key matching and identical-first | R11-FR-004, R11-NFR-001, R11-BR-004 | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Passed |
| R11-AC-006 | Acceptance criterion | Positional pairing | R11-FR-005, R11-BR-001 | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Passed |
| R11-AC-007 | Acceptance criterion | Keyless matching and equality | R11-FR-006, R11-NFR-001, R11-BR-004, R11-BR-007 | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-AC-008 | Acceptance criterion | Cell and paired outcomes | R11-FR-007, R11-FR-008, R11-BR-005, R10-BR-003 | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-AC-009 | Acceptance criterion | Primary accounting | R11-FR-008, R11-BR-001, R11-BR-006 | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Passed |
| R11-AC-010 | Acceptance criterion | Metric arithmetic and mode applicability | R11-FR-009, R11-BR-006, R11-BR-007 | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-AC-011 | Acceptance criterion | Statuses and independent verdict | R11-FR-010, R11-BR-008 | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |
| R11-AC-012 | Acceptance criterion | Result contract and independent consumers | R11-FR-011, R11-NFR-002, R11-BR-009 | [Headless engine](../../src/diffiq/domain/reconciliation.py) | [Headless tests](../../tests/integration/test_headless_reconciliation.py) · [Paired tests](../../tests/integration/test_paired_matching.py) | Not Tested |

#### R11 admission and preparation evidence

[Admission tests](../../tests/integration/test_execution_admission.py), [preparation tests](../../tests/integration/test_reconciliation_preparation.py) and [AppTest](../../tests/integration/test_app.py) exercise the headless foundation and the setup key-compatibility regression. The [headless matching increment](#r11-headless-reconciliation-evidence) extends this evidence. [Application lifecycle evidence](#r11-application-and-lifecycle-evidence) covers result publication. Full acceptance remains pending.

| R11 criterion | Scoped verification | Evidence and remaining dependency |
| --- | --- | --- |
| AC-001 | Partial | Admission checks current versions, explicit settings, drafts, mapping and key roles, work limits and one attempt slot. Effective settings are captured and pending data checks permit preparation. Acceptance configuration remains gated. |
| AC-002 | Partial | Headless stage tests distinguish exact-original and normalized-key deduplication, required Strict compatibility including failed conversion under continuation, actual type incompatibility, and invalid and duplicate key blockers. |
| AC-003 | Partial | Preparation checks both conversion policies, active preserved Excel errors with and without configured conversion, original traceability, and key and signature exclusions. Established pairs and other compared cells remain pending. |
| AC-004 | Partial | Preparation verifies independent deduplication inputs and audit, typed multi-column ordering, normalized composite collisions, continuing unresolved groups and surviving-key policies. Existing R08 tests still cover configured order and tie choices. Full mode workflows remain pending. |
| AC-006 | Partial | Preparation preserves surviving ingested order, retains ordinary conversion-error originals and warns when deduplication changes alignment. Positional pairs remain pending. |
| AC-007 | Partial | Preparation rejects incompatible active domains, separates usable nulls from failed signature inputs, and excludes only the affected originals under continuation. Keyless equality grouping and attribution remain pending. |
| AC-008 | Partial | Decision 62 is verified for Strict and continuing ordinary comparison, excluded-only, key and deduplication roles. Final paired outcomes and continuing side-only diagnostics remain pending. |
| AC-009 | Partial | Fixtures and a property test verify one preparation disposition per original, independent audit diagnostics, original-order determinism and preserved membership. Final match accounting remains pending. |
| AC-011 | Partial | Typed preparation validation and resource failures, stale work, and actionable warning evidence verified. Completed execution statuses and acceptance independence require downstream integration. |

#### R11 headless reconciliation evidence

[Paired fixtures](../../tests/integration/test_paired_matching.py) and [all-mode headless tests](../../tests/integration/test_headless_reconciliation.py) use admitted CSV/XLSX inputs, independent expected outcomes and a conservation and determinism property test. These results extend R04 mode behavior, R07 exact typed compatibility, R08 duplicate policies and R09–R10 conversion and comparison behavior. Existing aggregate verification states are retained.

| R11 criterion | Verified scope and remaining dependency |
| --- | --- |
| AC-005 | Headless single/composite typed keys including an ordinary-excluded native/converted Date component. Identical-first, null policy, unique approximated residual, ambiguity, multiplicity and side-only records exercised. |
| AC-006 | Positional tails, order after deduplication, alignment warning, original references, and stable later positions after earlier ordinary conversion errors. |
| AC-007 | Exact-first keyless contributors, collision-safe full tuples, post-dedup groups, normalization, rounding, original and induced nulls, surplus and failed signatures. |
| AC-008 | Eight cell outcomes, pair precedence, exact and normalized null context, unrounded difference, actual Excel error evidence, secondary diagnostics and strict preparation failure. |
| AC-009 | Exactly one primary disposition per original, complete eligible populations and immutable evidence. Independent property-based ledger checks across three modes and separate diagnostic cell and affected-record counts. |
| AC-010 | Raw mode-applicable counts, failed matching-input exclusions, retained error pairs and nine header-only mode/direction cases. Decision 64 resolves the metric policy. |
| AC-011 | Decision 63 status, conversion and ambiguity warnings, technical failure, stale matching and recovery. Acceptance evaluation remains pending. |
| AC-012 | Immutable headless result, pinned provenance, structured mode evidence and raw metric inputs. Application publication and prior-result retention are covered in the integrated increment. Actual R12–R14 consumers remain pending. |

#### R11 application and lifecycle evidence

[Integration tests](../../tests/integration/test_reconciliation_application.py) exercise all three Streamlit modes with actual CSV and XLSX ingestion. Local Edge verification exercises explicit execution, a blocked normalization draft, successful execution with warnings, a failed Strict key check that preserves the earlier result, ordinary differences, mode changes, stable navigation and confirmed clearing. Headless and application fixtures independently exercise stage gates, atomic replacement, stale fencing, isolation, resource eviction and bounded version-bound queries. This completes the five engineering checkpoints. R11 remains In Progress with full acceptance pending.

| R11 criterion | Status | Evidence and remaining work |
| --- | --- | --- |
| AC-001 | Partial | Admission checks, immutable settings, pending preparation, protected drafts, and explicit capacity rejection are verified. Acceptance configuration remains gated. |
| AC-002 | Passed | Preparation stage order, original exact versus normalized-key deduplication, required Strict conversions under continuation and applicable key and duplicate blockers are verified. |
| AC-003 | Passed | Strict and Report and continue, original typed errors versus nulls, retained pairs, key and signature conversion exclusions and version-bound diagnostics are verified across preparation and matching. |
| AC-004 | Passed | Independent deduplication, normalized key collisions, key policies, ties, and the combined failed normalized deduplication key and ordering group fixture are verified through the result and audit. |
| AC-005 | Passed | Composite and shuffled keys, excluded ordinary key mapping, exact-first duplicate attribution, approximate singleton residuals and ambiguity are verified. |
| AC-006 | Passed | Unequal tails, original positional lineage, warning after deduplication, and the second-position conversion-error case with later exact pairs are verified. |
| AC-007 | Partial | Exact-first contributors, full-tuple equality, rounding, valid nulls, mode restrictions and failed signatures are verified. Explicit permuted mixed-format occurrence attribution remains open. |
| AC-008 | Partial | All eight cell outcomes, pair precedence, rule evidence, original and induced nulls, and Strict preserved Excel errors are verified. Integrated Excel error coverage across every requested role remains open. |
| AC-009 | Passed | Original disposition conservation, secondary diagnostic counts, excluded and retained errors, duplicate outcomes, and a fully exact execution with separate unresolved deduplication evidence are verified. |
| AC-010 | Partial | Mode-aware raw counts and zero-input or all-excluded evidence are available. Calculated rates, metric value states and column conversion-error denominator follow Decision 64 and require implementation evidence. |
| AC-011 | Partial | Independent success, warnings, validation failure and technical failure are verified. Acceptance verdict independence still needs actual evaluation. |
| AC-012 | Partial | Atomic publication, retained-result replacement, capacity eviction, stale lookups, bounded evidence, pinned provenance and isolation are verified. Actual R12–R14 consumers, full format exports and acceptance evaluation remain pending. |

The new application tests extend R01-AC-003/005/006 and R02-AC-010/013/014/016 with CSV/XLSX execution, draft blocking, re-ingestion and retained lineage. Both cross-format directions and downstream lineage consumers still need their applicable acceptance checks. They also extend R04–R10 mode, schema, mapping, preparation and error behavior through explicit execution. The earlier requirement aggregates retain their existing statuses and consumer or capacity dependencies.

### R12 — [Results Dashboard](R12-results-dashboard.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R12-FR-001 | Functional requirement | Dashboard sections | — | — | — | Not Tested |
| R12-FR-002 | Functional requirement | Execution overview | — | — | — | Not Tested |
| R12-FR-003 | Functional requirement | Reconciliation summary | — | — | — | Not Tested |
| R12-FR-004 | Functional requirement | Record outcome visualizations | — | — | — | Not Tested |
| R12-FR-005 | Functional requirement | Schema comparison summary | — | — | — | Not Tested |
| R12-FR-006 | Functional requirement | Column statistics | — | — | — | Not Tested |
| R12-FR-007 | Functional requirement | Data quality and preprocessing summary | — | — | — | Not Tested |
| R12-FR-008 | Functional requirement | Acceptance configuration | — | — | — | Not Tested |
| R12-FR-009 | Functional requirement | Investigation navigation | — | — | — | Not Tested |
| R12-BR-001 | Business rule | Outcome chart counting | — | — | — | Not Tested |
| R12-BR-002 | Business rule | Column denominators and scope | — | — | — | Not Tested |
| R12-BR-003 | Business rule | Informational acceptance | — | — | — | Not Tested |
| R12-BR-004 | Business rule | Strict acceptance | — | — | — | Not Tested |
| R12-BR-005 | Business rule | Threshold acceptance | — | — | — | Not Tested |
| R12-BR-006 | Business rule | Acceptance verdict and execution status | — | — | — | Not Tested |
| R12-BR-007 | Business rule | Mode applicability | — | — | — | Not Tested |
| R12-BR-008 | Business rule | Authoritative metrics | — | — | — | Not Tested |
| R12-AC-001 | Acceptance criterion | Six sections and overview | R12-FR-001, R12-FR-002 | [Implementation](../../app/results_dashboard.py) | [Scoped tests](../../tests/integration/test_results_dashboard.py) | Not Tested |
| R12-AC-002 | Acceptance criterion | Authoritative summary | R12-FR-003, R12-BR-008, R11-BR-007 | [Implementation](../../src/diffiq/domain/result_metrics.py) | [Scoped tests](../../tests/integration/test_result_metrics.py) | Not Tested |
| R12-AC-003 | Acceptance criterion | Outcome chart and accountability | R12-FR-004, R12-BR-001 | [Implementation](../../app/results_dashboard.py) | [Scoped tests](../../tests/integration/test_results_dashboard.py) | Not Tested |
| R12-AC-004 | Acceptance criterion | Schema detail | R12-FR-005 | [Implementation](../../src/diffiq/domain/result_quality.py) | [Scoped tests](../../tests/integration/test_acceptance_evaluation.py) | Not Tested |
| R12-AC-005 | Acceptance criterion | Column statistics and denominator | R12-FR-006, R12-BR-002 | [Implementation](../../src/diffiq/domain/result_metrics.py) | [Scoped tests](../../tests/integration/test_result_metrics.py) | Not Tested |
| R12-AC-006 | Acceptance criterion | Preprocessing totals | R12-FR-007, R12-BR-005 | [Implementation](../../src/diffiq/domain/result_quality.py) | [Scoped tests](../../tests/integration/test_result_metrics.py) | Not Tested |
| R12-AC-007 | Acceptance criterion | Informational and Strict acceptance | R12-FR-008, R12-BR-003, R12-BR-004, R12-BR-006, R11-BR-008 | [Implementation](../../src/diffiq/domain/acceptance.py) | [Scoped tests](../../tests/integration/test_acceptance_evaluation.py) | Not Tested |
| R12-AC-008 | Acceptance criterion | Threshold criteria | R12-FR-008, R12-BR-005, R12-BR-006 | [Implementation](../../src/diffiq/domain/acceptance.py) | [Scoped tests](../../tests/integration/test_acceptance_evaluation.py) | Not Tested |
| R12-AC-009 | Acceptance criterion | Mode-aware sections and criteria | R12-FR-001, R12-BR-005, R12-BR-007 | [Implementation](../../app/results_dashboard.py) | [Scoped tests](../../tests/integration/test_results_dashboard.py) | Not Tested |
| R12-AC-010 | Acceptance criterion | Drill-down and filters | R12-FR-009, R12-BR-008 | [Implementation](../../src/diffiq/services/reconciliation_results.py) | [Scoped tests](../../tests/integration/test_results_dashboard.py) | Passed |

### R13 — [Detailed Mismatch Analysis](R13-detailed-mismatch-analysis.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R13-FR-001 | Functional requirement | Investigation categories | — | — | — | Not Tested |
| R13-FR-002 | Functional requirement | Record-centric comparison | — | — | — | Not Tested |
| R13-FR-003 | Functional requirement | Column-centric comparison | — | — | — | Not Tested |
| R13-FR-004 | Functional requirement | Side-only records | — | — | — | Not Tested |
| R13-FR-005 | Functional requirement | Invalid key details | — | — | — | Not Tested |
| R13-FR-006 | Functional requirement | Duplicate group details | — | — | — | Not Tested |
| R13-FR-007 | Functional requirement | Conversion error details | — | — | — | Not Tested |
| R13-FR-008 | Functional requirement | Deduplication audit view | — | — | — | Not Tested |
| R13-FR-009 | Functional requirement | Original record traceability | — | — | — | Not Tested |
| R13-FR-010 | Functional requirement | Filters, search, and sort | — | — | — | Not Tested |
| R13-FR-011 | Functional requirement | Pagination | — | — | — | Not Tested |
| R13-FR-012 | Functional requirement | Keyless occurrence groups | — | — | — | Not Tested |
| R13-BR-001 | Business rule | Numeric difference formulas | — | — | — | Not Tested |
| R13-BR-002 | Business rule | Temporal and categorical differences | — | — | — | Not Tested |
| R13-BR-003 | Business rule | Original references | — | — | — | Not Tested |
| R13-BR-004 | Business rule | Complete-result navigation | — | — | — | Not Tested |
| R13-BR-005 | Business rule | Mode restrictions | — | — | — | Not Tested |
| R13-BR-006 | Business rule | Read-only deterministic explanations | — | — | — | Not Tested |
| R13-AC-001 | Acceptance criterion | Categories and defaults | R13-FR-001, R13-BR-005 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R13-AC-002 | Acceptance criterion | Paired record inspection | R13-FR-002, R13-BR-006 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R13-AC-003 | Acceptance criterion | Column view and calculations | R13-FR-003, R13-BR-001, R13-BR-002 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R13-AC-004 | Acceptance criterion | Side-only records | R13-FR-004 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R13-AC-005 | Acceptance criterion | Invalid key and duplicate details | R13-FR-005, R13-FR-006 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R13-AC-006 | Acceptance criterion | Conversion and deduplication audits | R13-FR-007, R13-FR-008 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R13-AC-007 | Acceptance criterion | Original traceability | R13-FR-009, R13-BR-003, R14-BR-003 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R13-AC-008 | Acceptance criterion | Navigation over full result | R13-FR-010, R13-FR-011, R13-BR-004, R13-BR-005 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R13-AC-009 | Acceptance criterion | Mode-specific inspection | R13-FR-012, R13-BR-005 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |
| R13-AC-010 | Acceptance criterion | Pagination limits and immutability | R13-FR-011, R13-BR-004, R13-BR-006 | [Investigation](../../app/investigation_ui.py) | [Scoped evidence](#r13-mismatch-analysis-evidence) | Not Tested |

### R14 — [Report Generation and Export](R14-report-generation-and-export.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R14-FR-001 | Functional requirement | Formats and report types | — | — | — | Not Tested |
| R14-FR-002 | Functional requirement | Summary content | — | — | — | Not Tested |
| R14-FR-003 | Functional requirement | Detailed content | — | — | — | Not Tested |
| R14-FR-004 | Functional requirement | Discrepancy content | — | — | — | Not Tested |
| R14-FR-005 | Functional requirement | Custom content and scope | — | — | — | Not Tested |
| R14-FR-006 | Functional requirement | Wide and long data | — | — | — | Not Tested |
| R14-FR-007 | Functional requirement | Excel worksheets | — | — | — | Not Tested |
| R14-FR-008 | Functional requirement | Excel usability and capacity | — | — | — | Not Tested |
| R14-FR-009 | Functional requirement | CSV packages and manifest | — | — | — | Not Tested |
| R14-FR-010 | Functional requirement | JSON output | — | — | — | Not Tested |
| R14-FR-011 | Functional requirement | PDF summary | — | — | — | Not Tested |
| R14-FR-012 | Functional requirement | Offline HTML | — | — | — | Not Tested |
| R14-FR-013 | Functional requirement | Report metadata | — | — | — | Not Tested |
| R14-FR-014 | Functional requirement | On-demand lifecycle | — | — | — | Not Tested |
| R14-FR-015 | Functional requirement | Export navigation | — | [Design](../architecture/export-architecture.md#orchestration-and-adapter-contract) | — | Not Tested |
| R14-NFR-001 | Non-functional requirement | Resource and session controls | — | — | — | Not Tested |
| R14-NFR-002 | Non-functional requirement | Export security and privacy | — | — | — | Not Tested |
| R14-BR-001 | Business rule | Result and scope immutability | — | — | — | Not Tested |
| R14-BR-002 | Business rule | Discrepancy labels | — | — | — | Not Tested |
| R14-BR-003 | Business rule | Mandatory detailed traceability | — | — | — | Not Tested |
| R14-BR-004 | Business rule | Mode-aware content | — | — | — | Not Tested |
| R14-BR-005 | Business rule | Completeness and failures | — | — | — | Not Tested |
| R14-AC-001 | Acceptance criterion | Available formats and summary | R14-FR-001, R14-FR-002 | — | — | Not Tested |
| R14-AC-002 | Acceptance criterion | Complete and discrepancy exports | R14-FR-003, R14-FR-004, R14-BR-002 | — | — | Not Tested |
| R14-AC-003 | Acceptance criterion | Custom selection and mandatory traceability | R14-FR-005, R14-BR-003 | — | — | Not Tested |
| R14-AC-004 | Acceptance criterion | Filtered scope across pages | R14-FR-005, R14-BR-001, R14-BR-003, R13-FR-009 | — | — | Not Tested |
| R14-AC-005 | Acceptance criterion | Wide and long representations | R14-FR-006, R14-FR-010, R14-BR-003 | — | — | Not Tested |
| R14-AC-006 | Acceptance criterion | Dynamic protected Excel | R14-FR-007, R14-FR-008, R14-BR-004 | — | — | Not Tested |
| R14-AC-007 | Acceptance criterion | Excel limits | R14-FR-008, R14-NFR-001, R14-BR-005 | — | — | Not Tested |
| R14-AC-008 | Acceptance criterion | CSV files and ZIP manifest | R14-FR-009, R14-NFR-002 | — | — | Not Tested |
| R14-AC-009 | Acceptance criterion | JSON structure, metric status and scope | R14-FR-010, R11-BR-007, R14-BR-004 | — | — | Not Tested |
| R14-AC-010 | Acceptance criterion | PDF scope | R14-FR-011 | — | — | Not Tested |
| R14-AC-011 | Acceptance criterion | Offline and escaped HTML | R14-FR-012, R14-NFR-001, R14-NFR-002, R14-BR-005 | — | — | Not Tested |
| R14-AC-012 | Acceptance criterion | Metadata and time | R14-FR-013, R14-FR-014, R14-NFR-002, R14-BR-001 | — | — | Not Tested |
| R14-AC-013 | Acceptance criterion | Export lifecycle and failure | R14-FR-014, R14-NFR-001, R14-BR-005 | — | — | Not Tested |
| R14-AC-014 | Acceptance criterion | Mode applicability | R14-FR-003, R14-BR-003, R14-BR-004, R11-FR-006 | — | — | Not Tested |
| R14-AC-015 | Acceptance criterion | Navigation and generation | R14-FR-001, R14-FR-005, R14-FR-013, R14-FR-014, R14-FR-015, R14-NFR-001 | — | — | Not Tested |
| R14-AC-016 | Acceptance criterion | Scope preview and coverage | R14-FR-005, R14-FR-012, R14-BR-001, R14-BR-005, R14-NFR-001 | — | — | Not Tested |
| R14-AC-017 | Acceptance criterion | Authorized and atomic access | R14-FR-014, R14-NFR-001, R14-NFR-002, R14-BR-005 | — | — | Not Tested |

[Decision 67](open-decisions.md#decision-67--r14-export-and-reporting) governs this section. The [readiness review](../architecture/export-architecture.md#design-readiness) defines the implementation conditions. R14 is In Progress. Full acceptance remains Not Tested.

#### R14 common foundation evidence

| Acceptance scope | Executed foundation coverage | Still required |
| --- | --- | --- |
| R14-AC-003–005, R14-AC-014, R14-AC-016 | Exact selected values and pinned comparison evidence, full-scope ordering and limits, provisional Excel detail default, composite key and keyless contributor projection, and retained metric and verdict parity. | Verify each production writer's layouts, encodings and complete emitted scope. |
| R14-AC-012–013, R14-AC-017 | Allowlisted metadata, stale retained result, coverage parity, bounded candidate output, atomic publication, repeat retrieval, cross-session service denial, and clear and replacement invalidation. Local browser verification used the session delivery adapter with a controlled writer. | Verify real writer failures and integrity, hosted expiry, resource behavior, and the production workflow. |
| R14-AC-001, R14-AC-006–011, R14-AC-015 | Format and preset validation and the writer interface establish prerequisites. | Implement and verify production adapters and the Export & Reporting workflow. |

[Focused foundation tests](../../tests/integration/test_export_foundation.py)

#### R14 writer evidence

| Acceptance scope | Executed writer coverage | Remaining acceptance |
| --- | --- | --- |
| R14-AC-001–005, R14-AC-009, R14-AC-014, R14-AC-016 | Excel, CSV and JSON read-back for all three modes and Summary, Detailed and Discrepancy presets. Custom report fixtures exercise scoped and limited detail, independent lineage, stale pinning, retained error pairs, exact serialization, and defined, undefined and inapplicable metrics. | Full end-to-end navigation, broader parity fixtures and capacity qualification. |
| R14-AC-006–008 | Excel layout controls, native chart data, safe cells and controlled row splitting. CSV delimiter and encoding read-back, null encoding, formula escaping, raw acknowledgement, separate artifact access and ZIP byte parity and digests. | External reader interoperability and application-level control acceptance. |
| R14-AC-012–013, R14-AC-017 | Real candidate integrity and output-size failures, retained prior bundle, successful replacement, repeat retrieval and service-layer cross-session refusal. | Production browser revocation, lifecycle integration and hosted expiry. |
| R14-AC-010 | A4 PDF Summary and compatible Custom read-back, selected sections, verdict and KPI parity, repeated headers, page numbers, static vector chart preferences, wrapped text and safe markup. Poppler rendered representative pages for visual inspection. | Verify export controls and broaden font and extreme-width qualification. |
| R14-AC-011, R14-AC-014, R14-AC-016 | Standalone HTML read-back for all modes and presets, explicit metric states, bounded groups and contributors, filtered coverage, exact value and rule evidence, and inert adversarial text. Local Edge opened HTML files offline and verified chart hover, sorting, search, filters, pagination, traceability and narrow viewport overflow. | Complete production workflow and broader runtime, capacity and security qualification. |
| R14-AC-013, R14-AC-017 | HTML output-budget and integrity rejection preserved the previous bundle and authoritative result through the shared lifecycle. | Exercise generation and revocation through the complete report workflow. |
| R14-AC-015 | The writer registry exposes all five formats to the common generation service. | Export & Reporting workflow, contextual shortcuts and integrated acceptance. |

[Writer formats](../architecture/report-writer-formats.md) · [Structured writer tests](../../tests/integration/test_report_writers.py) · [Visual writer tests](../../tests/integration/test_visual_reports.py)

#### R14 integrated workflow evidence

The Streamlit workflow calls the shared export service for scope, coverage, generation and download authorization. Dashboard and investigation actions pass version-bound queries without pagination. See the [workflow guide](../architecture/reporting-workflow.md) and [Streamlit integration tests](../../tests/integration/test_export_ui.py).

Local Edge 159 downloaded production Excel, CSV, CSV ZIP, JSON, PDF and HTML artifacts from the running application. The keyed Summary workbook reopened independently and repeated downloads preserved its bytes. The row-position JSON identified its own inputs and execution. A keyed contextual JSON carried the filtered scope and Prepared values. Replaying each session's file reference in the other browser context reached the server and delivered no artifact bytes. Replaying the keyed workbook reference after a successful PDF replacement likewise delivered no bytes. An ordinary preview rerun did not resend a file.

The downloaded Detailed HTML opened offline without external requests or page errors. A stale row-position export carried its original execution ID, inputs, mode and acceptance after the draft changed to keyless. The subsequent keyless execution exported groups with six original contributors and no paired cells. The server delivered no bytes when the prior execution's file reference was replayed after that replacement.

A separate row-position fixture used 100 records per side with a 24,000-character value plus its row number. Detailed HTML exceeded the 4 MiB artifact budget and showed an actionable rejection. The previous 49,103-byte Summary HTML remained available and downloaded with identical bytes. After confirmed session clearing, replaying that reference reached the server and delivered no bytes.

| Requirement or rule | Implementation and verification scope |
| --- | --- |
| R14-FR-001–004 | The UI exposes compatible presets and formats. Existing writer tests verify Summary, Detailed and Discrepancy content and AppTest exercises generation with all five production formats. |
| R14-FR-005 | Partial. The workflow exposes sections, business columns, value representations, section filters and coverage. Independent optional technical column selection remains open. |
| R14-FR-006–008 | The report sections expose wide and long evidence. Excel adds record layout, chart and detail preferences. Structured read-back checks cover safety, values and bounded splitting. Default large-detail capacity remains open. |
| R14-FR-009–012 | CSV, JSON, PDF and HTML use the production writers with applicable preferences and bounded detail. Writer-specific read-back and offline evidence remain scoped to tested fixtures. |
| R14-FR-013–015 | The workflow displays pinned metadata, accepts validated settings, requires explicit preview and generation, and supports direct and contextual entry. Manual workflow acceptance remains open. |
| R14-NFR-001 | Shared admission, staging, replacement, ownership and cleanup have service and workflow evidence. Hosted expiry and peak resource use remain open. |
| R14-NFR-002 | Existing encoding and artifact checks cover tested inputs. The UI warns about sensitive data and requires raw CSV acknowledgement. Broader security qualification belongs to R17. |
| R14-BR-001–004 | Exports preserve pinned metrics, outcomes, contributor attribution and mandatory lineage in scoped writer and projection tests. Mode-specific controls use the same applicability contract. |
| R14-BR-005 | Failed writes and insufficient capacity reject incomplete candidates. Writer and service tests verify preserved published results and prior successful artifacts. |

| Criterion | Assessment | Evidence and open conditions |
| --- | --- | --- |
| R14-AC-001 | Scoped verification | Production Summary generation across all five formats is exercised in AppTest. Full cross-format product-owner review remains open. |
| R14-AC-002 | Scoped verification | Writer read-back checks detailed outcomes, discrepancies, prepared evidence, lossless differences and original lineage. Broader combinations of modes, rules and scopes remain open. |
| R14-AC-003 | Partial | Section and value selection feed the existing detail projection with mandatory lineage. Independent selection of optional technical fields has no current projection contract. |
| R14-AC-004 | Scoped verification | Foundation checks exercise page-independent filtered scope and stable ordering. Integration passes the investigation query without its page settings and verifies section-specific applicability. |
| R14-AC-005 | Scoped verification | Writers verify Excel layouts and selected wide and long sections with lineage. |
| R14-AC-006 | Scoped verification | Excel read-back verifies typed and protected cells, filters, layouts and mode-specific details. Broader spreadsheet-reader compatibility remains open. |
| R14-AC-007 | Partial | Tests exercise supported splitting and explicit capacity rejection. Default and peak loads remain a capacity condition. |
| R14-AC-008 | Scoped verification | AppTest generates CSV sections and a ZIP. Writer read-back verifies checksums and safe encodings. AppTest checks explicit raw acknowledgement. |
| R14-AC-009 | Scoped verification | Strict JSON read-back covers schema, precise values, lineage and metric states. The UI uses the existing versioned writer. |
| R14-AC-010 | Scoped verification | Production PDF generation and writer read-back exercise eligible configuration, layout and verdict. Embedded font coverage remains a documented limit. |
| R14-AC-011 | Scoped verification | Existing offline Edge checks and writer tests cover navigation, search, bounded tables and safe rendering. Wide values can still reach the per-artifact cap. |
| R14-AC-012 | Scoped verification | Writer and service checks verify pinned metadata, export timestamps and stale results. AppTest verifies stale-result warnings after input replacement. |
| R14-AC-013 | Scoped verification | The UI requires an explicit preview and generation. Service and writer tests verify failure, atomic publication and prior-bundle retention. |
| R14-AC-014 | Scoped verification | Writer tests exercise all modes and applicable occurrence versus paired detail. AppTest verifies an exact-groups handoff and its contributor count. |
| R14-AC-015 | Partial | The direct route, report controls, dashboard and originating investigation routes are implemented. AppTest verifies selected routes, reruns and reset after result replacement. Manual usability across all routes remains open. |
| R14-AC-016 | Scoped verification | The UI renders coverage from the projection and generation checks preview equality. Writer tests cover included rows and nested limits. |
| R14-AC-017 | Partial | Service, AppTest and local Edge checks cover replacement, clear, repeat authorization and refusal of obsolete artifacts. Hosted expiry, reconnect and cleanup qualification remain open. |

R14 remains **In Progress** and full product acceptance remains **Not Tested**. Finish the open customization and manual acceptance checks. R16 carries the measured Excel, CSV, JSON and HTML limits and unqualified peak writer and delivery memory. R17 carries hosted session and broader security verification. R18 continues to own the application-wide redesign.

### R15 — [Configuration Persistence](R15-configuration-persistence.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R15-FR-001 | Functional requirement | Portable JSON files | — | — | — | Not Tested |
| R15-FR-002 | Functional requirement | Ingestion and preparation settings | — | — | — | Not Tested |
| R15-FR-003 | Functional requirement | Comparison, schema, and key settings | — | — | — | Not Tested |
| R15-FR-004 | Functional requirement | Deduplication, normalization, and rules | — | — | — | Not Tested |
| R15-FR-005 | Functional requirement | Acceptance and presentation preferences | — | — | — | Not Tested |
| R15-FR-006 | Functional requirement | Configuration-first workflow | — | — | — | Not Tested |
| R15-FR-007 | Functional requirement | Dataset-first workflow | — | — | — | Not Tested |
| R15-FR-008 | Functional requirement | Compatibility statuses and validation stages | — | — | — | Not Tested |
| R15-FR-009 | Functional requirement | Import review and editing | — | — | — | Not Tested |
| R15-FR-010 | Functional requirement | Version metadata and migration | — | — | — | Not Tested |
| R15-FR-011 | Functional requirement | Draft files | — | — | — | Not Tested |
| R15-NFR-001 | Non-functional requirement | Declarative import security | — | — | — | Not Tested |
| R15-BR-001 | Business rule | Configuration data boundary | — | — | — | Not Tested |
| R15-BR-002 | Business rule | Confirmed complete replacement | — | — | — | Not Tested |
| R15-BR-003 | Business rule | Missing required inputs | — | — | — | Not Tested |
| R15-BR-004 | Business rule | Schema compatibility | — | — | — | Not Tested |
| R15-BR-005 | Business rule | Dataset instance changes | — | — | — | Not Tested |
| R15-BR-006 | Business rule | Execution eligibility | — | — | — | Not Tested |
| R15-BR-007 | Business rule | Configuration lifetime | — | — | — | Not Tested |
| R15-AC-001 | Acceptance criterion | JSON round trip | R15-FR-001, R15-FR-002, R15-FR-003, R15-FR-004, R15-FR-005, R15-FR-009 | — | — | Not Tested |
| R15-AC-002 | Acceptance criterion | Portable file contents | R15-FR-001, R15-BR-001 | — | — | Not Tested |
| R15-AC-003 | Acceptance criterion | Both import workflows | R15-FR-006, R15-FR-007, R15-BR-006 | — | — | Not Tested |
| R15-AC-004 | Acceptance criterion | Compatibility and field gaps | R15-FR-008, R15-BR-003, R15-BR-006, R11-BR-002 | — | — | Not Tested |
| R15-AC-005 | Acceptance criterion | Schema policy and reuse | R15-FR-008, R15-BR-004, R15-BR-005 | — | — | Not Tested |
| R15-AC-006 | Acceptance criterion | Replacement and editing | R15-FR-009, R15-BR-002 | — | — | Not Tested |
| R15-AC-007 | Acceptance criterion | Version and unsupported settings | R15-FR-010, R15-BR-006 | — | — | Not Tested |
| R15-AC-008 | Acceptance criterion | Draft and revalidation | R15-FR-011, R15-BR-006 | — | — | Not Tested |
| R15-AC-009 | Acceptance criterion | Session and immutable snapshot | R15-BR-007 | — | — | Not Tested |
| R15-AC-010 | Acceptance criterion | Untrusted configurations | R15-NFR-001 | — | — | Not Tested |

### R16 — [Performance and Scalability](R16-performance-and-scalability.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R16-FR-001 | Functional requirement | Resource checks | — | — | — | Not Tested |
| R16-FR-002 | Functional requirement | Efficient logical result | — | — | — | Not Tested |
| R16-FR-003 | Functional requirement | Lazy processing | — | — | — | Not Tested |
| R16-FR-004 | Functional requirement | Full-result navigation | — | — | — | Not Tested |
| R16-FR-005 | Functional requirement | Execution progress | — | — | — | Not Tested |
| R16-FR-006 | Functional requirement | Session concurrency | — | — | — | Not Tested |
| R16-FR-007 | Functional requirement | Cleanup and session clearing | — | — | — | Not Tested |
| R16-FR-008 | Functional requirement | Timeout and safe cancellation | — | — | — | Not Tested |
| R16-FR-009 | Functional requirement | Efficient report generation | — | — | — | Not Tested |
| R16-FR-010 | Functional requirement | Reproducible benchmarks | — | — | — | Not Tested |
| R16-FR-011 | Functional requirement | Benchmark measurements | — | — | — | Not Tested |
| R16-NFR-001 | Non-functional requirement | Processing approach | — | — | — | Not Tested |
| R16-NFR-002 | Non-functional requirement | Workload scope | — | — | — | Not Tested |
| R16-BR-001 | Business rule | Correctness across data boundaries | — | — | — | Not Tested |
| R16-BR-002 | Business rule | Combined limits and completeness | — | — | — | Not Tested |
| R16-BR-003 | Business rule | Explicit reconciliation execution | — | — | — | Not Tested |
| R16-BR-004 | Business rule | Acceptance state separation | — | — | — | Not Tested |
| R16-BR-005 | Business rule | Active resource protection | — | — | — | Not Tested |
| R16-BR-006 | Business rule | Failure integrity | — | — | — | Not Tested |
| R16-BR-007 | Business rule | Evidence for claims | — | — | — | Not Tested |
| R16-AC-001 | Acceptance criterion | Workload scope and classification | R16-NFR-002, R16-BR-007 | — | — | Not Tested |
| R16-AC-002 | Acceptance criterion | Stage checks and combined limits | R16-FR-001, R16-BR-002 | — | — | Not Tested |
| R16-AC-003 | Acceptance criterion | Working storage and deterministic matching | R16-FR-002, R16-NFR-001, R16-BR-001 | — | — | Not Tested |
| R16-AC-004 | Acceptance criterion | Lazy processing and explicit reruns | R16-FR-003, R16-BR-001, R16-BR-003 | — | — | Not Tested |
| R16-AC-005 | Acceptance criterion | Pagination and scope | R16-FR-004, R16-BR-001, R16-BR-002 | — | — | Not Tested |
| R16-AC-006 | Acceptance criterion | Progress and concurrency | R16-FR-005, R16-FR-006, R16-BR-005 | — | — | Not Tested |
| R16-AC-007 | Acceptance criterion | Cleanup and protection | R16-FR-007, R16-BR-005 | — | — | Not Tested |
| R16-AC-008 | Acceptance criterion | Timeout, failure and cancellation | R16-FR-008, R16-BR-006 | — | — | Not Tested |
| R16-AC-009 | Acceptance criterion | Export resource behavior | R16-FR-009, R16-BR-002, R16-BR-003 | — | — | Not Tested |
| R16-AC-010 | Acceptance criterion | Benchmark reproducibility | R16-FR-010, R16-FR-011, R16-BR-007 | — | — | Not Tested |
| R16-AC-011 | Acceptance criterion | Acceptance state separation | R16-BR-004 | — | — | Not Tested |

### R17 — [Security and Data Privacy](R17-security-and-data-privacy.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R17-FR-001 | Functional requirement | Access modes | — | — | — | Not Tested |
| R17-FR-002 | Functional requirement | Privacy communication | — | — | — | Not Tested |
| R17-FR-003 | Functional requirement | Upload validation | — | — | — | Not Tested |
| R17-FR-004 | Functional requirement | Safe workbook handling | — | — | — | Not Tested |
| R17-FR-005 | Functional requirement | Formula cache handling | — | — | — | Not Tested |
| R17-FR-006 | Functional requirement | Safe Excel and CSV exports | — | — | — | Not Tested |
| R17-FR-007 | Functional requirement | Safe HTML, PDF and JSON exports | — | — | — | Not Tested |
| R17-FR-008 | Functional requirement | Configuration validation | — | — | — | Not Tested |
| R17-FR-009 | Functional requirement | Session expiration and clearing | — | — | — | Not Tested |
| R17-FR-010 | Functional requirement | Operational diagnostics | — | — | — | Not Tested |
| R17-NFR-001 | Non-functional requirement | Hosted transport | — | — | — | Not Tested |
| R17-NFR-002 | Non-functional requirement | Session isolation | — | — | — | Not Tested |
| R17-NFR-003 | Non-functional requirement | Resource abuse controls | — | — | — | Not Tested |
| R17-NFR-004 | Non-functional requirement | Secure development | — | — | — | Not Tested |
| R17-BR-001 | Business rule | Session-scoped lifecycle | — | — | — | Not Tested |
| R17-BR-002 | Business rule | Accurate privacy claims | — | — | — | Not Tested |
| R17-BR-003 | Business rule | Upload containment | — | — | — | Not Tested |
| R17-BR-004 | Business rule | Sensitive logging controls | — | — | — | Not Tested |
| R17-BR-005 | Business rule | External service independence | — | — | — | Not Tested |
| R17-BR-006 | Business rule | Protect active operations | — | — | — | Not Tested |
| R17-BR-007 | Business rule | Authoritative export integrity | — | — | — | Not Tested |
| R17-AC-001 | Acceptance criterion | Access, HTTPS and notice | R17-FR-001, R17-FR-002, R17-NFR-001, R17-BR-002 | — | — | Not Tested |
| R17-AC-002 | Acceptance criterion | Upload validation and containment | R17-FR-003, R17-BR-003, R17-FR-010 | — | — | Not Tested |
| R17-AC-003 | Acceptance criterion | Workbook isolation and formula caches | R17-FR-004, R17-FR-005, R17-NFR-003 | — | — | Not Tested |
| R17-AC-004 | Acceptance criterion | Safe spreadsheet exports | R17-FR-006, R17-BR-007 | — | — | Not Tested |
| R17-AC-005 | Acceptance criterion | Safe offline and structured exports | R17-FR-007, R17-BR-007 | — | — | Not Tested |
| R17-AC-006 | Acceptance criterion | Declarative configuration import | R17-FR-008 | — | — | Not Tested |
| R17-AC-007 | Acceptance criterion | Isolation and busy capacity | R17-NFR-002, R17-NFR-003 | — | — | Not Tested |
| R17-AC-008 | Acceptance criterion | Logs, diagnostics and external services | R17-FR-010, R17-BR-004, R17-BR-005 | — | — | Not Tested |
| R17-AC-009 | Acceptance criterion | Session cleanup and active operations | R17-FR-009, R17-BR-001, R17-BR-006 | — | — | Not Tested |
| R17-AC-010 | Acceptance criterion | Release security evidence | R17-NFR-004 | — | — | Not Tested |

### R18 — [UI/UX Design](R18-ui-ux-design.md)

| Granular ID | Type | Summary | Verifies | Implementation references | Test references | Verification status |
| --- | --- | --- | --- | --- | --- | --- |
| R18-FR-001 | Functional requirement | Home and sample data | — | — | — | Not Tested |
| R18-FR-002 | Functional requirement | Data Sources step | — | — | — | Not Tested |
| R18-FR-003 | Functional requirement | Comparison Setup step | — | — | — | Not Tested |
| R18-FR-004 | Functional requirement | Rules step | — | — | — | Not Tested |
| R18-FR-005 | Functional requirement | Review and Validation step | — | — | — | Not Tested |
| R18-FR-006 | Functional requirement | Execute Reconciliation step | — | — | — | Not Tested |
| R18-FR-007 | Functional requirement | Workflow navigation | — | — | — | Not Tested |
| R18-FR-008 | Functional requirement | Configuration management | — | — | — | Not Tested |
| R18-FR-009 | Functional requirement | Independent result navigation | — | — | — | Not Tested |
| R18-FR-010 | Functional requirement | Results dashboard | — | — | — | Not Tested |
| R18-FR-011 | Functional requirement | Detailed investigation | — | — | — | Not Tested |
| R18-FR-012 | Functional requirement | Reports and exports | — | — | — | Not Tested |
| R18-FR-013 | Functional requirement | Workflow reset and reuse | — | — | — | Not Tested |
| R18-FR-014 | Functional requirement | Help and documentation links | — | — | — | Not Tested |
| R18-FR-015 | Functional requirement | Empty, warning and error states | — | — | — | Not Tested |
| R18-NFR-001 | Non-functional requirement | Progressive disclosure | — | — | — | Not Tested |
| R18-NFR-002 | Non-functional requirement | Responsive layout | — | — | — | Not Tested |
| R18-NFR-003 | Non-functional requirement | Accessible presentation | — | — | — | Not Tested |
| R18-NFR-004 | Non-functional requirement | Streamlit compatibility | — | — | — | Not Tested |
| R18-NFR-005 | Non-functional requirement | Visual design and themes | — | — | — | Not Tested |
| R18-BR-001 | Business rule | Approved defaults and explicit choices | — | — | — | Not Tested |
| R18-BR-002 | Business rule | Validation gate | — | — | — | Not Tested |
| R18-BR-003 | Business rule | Result validity and separate state | — | — | — | Not Tested |
| R18-BR-004 | Business rule | Synthetic examples and privacy guidance | — | — | — | Not Tested |
| R18-AC-001 | Acceptance criterion | Home and quick workflow | R18-FR-001, R18-FR-002, R18-FR-003, R18-FR-004, R18-FR-005, R18-FR-006, R18-NFR-001, R18-BR-001, R18-BR-004 | — | — | Not Tested |
| R18-AC-002 | Acceptance criterion | Data Sources defaults | R18-FR-002, R18-BR-001, R18-NFR-002 | — | — | Not Tested |
| R18-AC-003 | Acceptance criterion | Mode-aware Comparison and Rules | R18-FR-003, R18-FR-004, R18-BR-001 | — | — | Not Tested |
| R18-AC-004 | Acceptance criterion | Review, gates, and progress | R18-FR-005, R18-FR-006, R18-BR-002, R11-BR-002 | — | — | Not Tested |
| R18-AC-005 | Acceptance criterion | Backtracking and revalidation | R18-FR-007, R18-BR-002 | — | — | Not Tested |
| R18-AC-006 | Acceptance criterion | Configuration workflow | R18-FR-008 | — | — | Not Tested |
| R18-AC-007 | Acceptance criterion | Result navigation and dashboard | R18-FR-009, R18-FR-010 | — | — | Not Tested |
| R18-AC-008 | Acceptance criterion | Investigation tools | R18-FR-011, R18-NFR-003 | — | — | Not Tested |
| R18-AC-009 | Acceptance criterion | Report controls | R18-FR-012 | — | — | Not Tested |
| R18-AC-010 | Acceptance criterion | Stale results, reset and reuse | R18-FR-013, R18-BR-003, R11-BR-009, R16-FR-007 | — | — | Not Tested |
| R18-AC-011 | Acceptance criterion | Layout, accessibility, and framework | R18-NFR-002, R18-NFR-003, R18-NFR-004, R18-NFR-005 | — | — | Not Tested |
| R18-AC-012 | Acceptance criterion | Privacy, help and failure states | R18-FR-014, R18-FR-015, R18-BR-004 | — | — | Not Tested |

## Decision 64 traceability

[Decision 64](open-decisions.md#decision-64--column-outcomes-and-configurable-acceptance) closes M-01. Its denominator clause applies to R11-BR-007 and R12-BR-002 with verification under R11-AC-010 and R12-AC-005. Threshold clauses apply to R12-BR-005 and R12-AC-008–009. R14-BR-001 and R14-BR-004 preserve the stored verdict and metric states. R15-FR-005 and R15-AC-001 preserve optional and dormant settings.

## R12 dashboard and acceptance evidence

[R11 and R12 arithmetic](../../tests/integration/test_result_metrics.py), [acceptance and publication](../../tests/integration/test_acceptance_evaluation.py), [dashboard AppTest](../../tests/integration/test_results_dashboard.py), and [cross-format session workflows](../../tests/integration/test_reconciliation_application.py) provide scoped evidence. Local Edge rendered and executed the keyed, positional and keyless dashboards using synthetic CSV and XLSX inputs preloaded through the normal application ingestion and setup services. The browser verified outcome chart units, acceptance controls and verdicts, header-only results, stale snapshots, and retention after a failed retry. The requirement remains In Progress. The granular table retains Not Tested where complete acceptance has not been established.

| R12 acceptance | Observed scope and remaining verification |
| --- | --- |
| AC-001 | AppTest opens all six sections and shows the stored overview. Cross-format workflows exercise pinned worksheet and version data. Full metadata and configuration access acceptance remains scoped. |
| AC-002 | Independent worked and all-mode record rates, retained and overlapping errors, eligible and original coverage, and keyless exact-first counts are verified through the core. AppTest verifies the dashboard rate and visible states on representative results. Full worked fixture dashboard parity remains open. |
| AC-003 | AppTest verifies donut category values and independent bars for a small result. Worked counts and retained errors have independent aggregate tests. The large worked fixture and retained-error fixture still need explicit chart parity assertions. |
| AC-004 | Schema resolution, inferred conversion and explicit exclusion have integration tests. The full ambiguity, ordering and exclusion dashboard fixture remains open. |
| AC-005 | Ten-cell mixed distributions, an all-error column, valid cells in error pairs, and zero evaluated pairs are tested. AppTest exercises ranking. Full dashboard rendering of every primary cell outcome in the acceptance fixture remains open. |
| AC-006 | Primary accounting, staged quality and duplicate evidence, typed Excel roles, and overlapping secondary counts are independently checked. Full worked preprocessing dashboard parity remains open. |
| AC-007 | Core and publication tests exercise the three modes, independent verdict and status, header-only cases, retained errors, unresolved issues, permitted matches, and inactive Excel errors. Existing R10 tests cover rule precedence. The complete R12 acceptance fixture series remains open. |
| AC-008 | Tests cover exact threshold comparisons, all numeric bounds, Boolean policy, explicit zero, omissions, undefined evidence, simultaneous failures and the empty-policy verdict. AppTest verifies active edits and stored results. Full criterion-table acceptance across all threshold fixtures remains open. |
| AC-009 | Mode switches, dormant criterion restoration, keyless applicability, paired and column omissions, and explicit rate states have scoped core and AppTest evidence. |
| AC-010 | AppTest verifies navigation from the summary, outcome chart section and column table into the corresponding R13 view. R13 query checks verify full-relation filtering and stored metrics and verdict parity. |

R11-AC-001 gains typed acceptance admission, draft/apply and immutable settings evidence. R11-AC-008 gains denominator and dashboard outcome evidence. R11-AC-009 remains a conservation regression. R11-AC-010 gains exact arithmetic, state and quality aggregate evidence. R11-AC-011 gains execution-success and acceptance-failure independence and failed-attempt retention. R11-AC-012 gains the stored verdict and real dashboard consumer. End-to-end R13/R14 parity, filters, paging and detailed exports remain open.

## Default preparation resource regression

[Preparation resource tests](../../tests/integration/test_preparation_resources.py) generate two mixed-type synthetic Excel inputs with 25,000 rows and 11 columns each. The normal Streamlit execution path uses the default 256 MiB estimated-work budget and 2,000,000-component-cell cap. The independent oracle accounts for all 50,000 originals and expects 24,750 exact pairs, 250 mismatches confined to one of ten comparison columns, and 99.00% overall and paired dashboard rates. The seeded 1,000-, 10,000- and 25,000-row variants ran locally with the same production budgets. The 25,000-row admission estimate was 238,661,105 bytes. Admission estimates are separate from process working-set measurements.

| Criteria | Scoped verification |
| --- | --- |
| R09 typed preparation, R11-AC-002 | Unchanged Excel evidence retains the original typed payload, genuine null and preserved Excel-error states. Existing tests exercise Strict and Report and continue policies, duplicate handling and typed ordering. |
| R11-AC-001, R16-AC-002–003 | Byte boundaries admit work at the limit and reject work above it. Component limits, inactive Unicode rules, active transformations and full-original exact-record deduplication have focused checks. |
| R11-AC-009–012, R12-AC-002 and R12-AC-005 | The large keyed result checks original accounting, canonical rates, column mismatch totals, informational acceptance and dashboard parity. Small cases cover all three modes and preserve the published result on a budget rejection. |
| R16-AC-010 | Local synthetic comparisons cover one default keyed Excel workload family. Hosted and concurrent capacity, the broader benchmark matrix, and paired cell-classification optimization remain open. |

See the [resource model](../architecture/performance-and-scalability-design.md#reconciliation-work-estimates) for the two guard scopes. R11, R12 and R16 retain their existing overall verification status.

## R13 mismatch analysis evidence

The [investigation queries](../../src/diffiq/services/investigation_queries.py) and [detail projections](../../src/diffiq/services/investigation_evidence.py) use the latest retained result in its owning session. Read-only investigation is implemented. End-to-end acceptance retains the scoped status while downstream report checks remain outstanding.

| Acceptance | Observed scope and remaining checks |
| --- | --- |
| R13-AC-001–003 | [Dashboard AppTest](../../tests/integration/test_results_dashboard.py) opens the default paired view, selects details and changes the value view, then navigates from the dashboard to the column scope. [Detail oracles](../../tests/integration/test_investigation_evidence.py) and [paired engine tests](../../tests/integration/test_paired_matching.py) exercise stored cell outcomes, null and error precedence, exact unrounded differences, rounding and signed percentages. |
| R13-AC-004–006 | [Detail tests](../../tests/integration/test_investigation_evidence.py) exercise original references and bounded access to a wide side-only value, preserved Excel error code and cell address, and multiline logical and physical lineage. [Query tests](../../tests/integration/test_investigation_queries.py) verify excluded duplicate contributors, deduplication survivors and invalid-key scope. Staged engine fixtures supplement the consumer checks. |
| R13-AC-007 | Result scopes carry execution, mapping and original IDs independently of the display page. Pair, original and group contributor references come from the pinned result. Full detailed and filtered export verification remains under R14. |
| R13-AC-008–010 | [Query tests](../../tests/integration/test_investigation_queries.py) verify combined full-result filters and exact sorting, later pages, empty results, keyless attribution and original-reference search. [Resource regressions](../../tests/integration/test_preparation_resources.py) cover sparse and dense 25,000 × 11 results and a group with 50,000 originals. [Session tests](../../tests/integration/test_reconciliation_application.py) exercise failed retry, eviction and read authorization. |

The R13 consumer extends R11-AC-007–012 evidence for mode applicability, retained outcome and lineage projections, stored metric parity and lifecycle. R12-AC-010 gains actual navigation and filter evidence. Report parity and any unexercised fixture permutations retain their outstanding verification.

### Corrective investigation foundation

The [projection integration tests](../../tests/integration/test_investigation_projections.py) exercise the session-authorized services for [Decision 66](open-decisions.md#decision-66--result-investigation-design-and-defaults). The [corrective interaction tests](../../tests/integration/test_results_dashboard.py) verify the mode-specific defaults in R13-AC-001, active section and tab routing, duplicate-key selection and field views, restored filters, page resets, dashboard handoffs, occurrence contributors and pinning across result replacement. The product owner reported accepting the five-section experience on December 14, 2026, on revision 9884662. Automated and browser evidence cover the technical scenarios below. R14 report parity remains pending.

| Acceptance | Corrective evidence |
| --- | --- |
| R11-AC-010, R12-AC-002/005 | [Metric tests](../../tests/integration/test_result_metrics.py) check Overall Unmatched Rate states and eligible units. The projection tests cover retained error-pair denominators, keyless surplus and the 25,000-cell adaptive percentage case. |
| R12-AC-010, R13-AC-001 | Automated scenarios exercise dashboard handoffs and the approved paired and keyless defaults. |
| R13-AC-002/003 | Stored cell outcomes across mappings, differently named columns, original and prepared composite keys, stable duplicate-key pairs, positional references and rule-match variants. |
| R13-AC-004–007 | Genuine one-sided rows, original field visibility, invalid composite keys, duplicate-policy outcomes and contributors, distinct affected-record counts and diagnostic roles, preserved Excel error locations and applied deduplication evidence. Detailed and filtered report parity remains under R14. |
| R13-AC-008–010 | Complete filtered totals and displayed ranges, deterministic sorting and paging, keyless occurrence attribution, stable retained metrics, session authorization and bounded value access. Synthetic 25,000 × 11 paired inputs exercise 250,000 mismatch rows. A keyless execution exercises a 50,000-contributor group. |

Local browser checks used synthetic Streamlit inputs. In Edge, descending client-side sorting reversed two rows sharing a composite key, and selecting each visual row resolved to its own original references. The browser checks also exercised page and filter resets, reruns, section switches, result replacement, dashboard handoffs, positional working references and keyless contributor inspection.

A separate Edge run with 25,000 evaluated pairs and 11 input columns verified the rare 99.996% match and 0.004% mismatch rates and the last page of a 252-cell investigation. The existing admission gate rejected a more expensive preparation configuration for the large workload. The browser measurements describe the admitted synthetic workload. R16 qualification should characterize the work budget for the same input size with active normalization and exact-record deduplication.
