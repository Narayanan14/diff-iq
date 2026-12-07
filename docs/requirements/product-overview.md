# DiffIQ product overview

*Compare. Validate. Reconcile.*

| Product detail | Value |
| --- | --- |
| Product | DiffIQ |
| Category | Generic Data Reconciliation Platform |
| Repository | `diff-iq` |
| Python package | `diffiq` |
| Repository visibility | Public |
| Project license | MIT |

DiffIQ is a configurable, source-agnostic data reconciliation platform for dataset comparison, validation, and discrepancy analysis. It is designed to help data engineers, QA engineers, data analysts, ETL developers, and other data validation and reconciliation professionals compare datasets, validate consistency, identify discrepancies, investigate data quality issues, and generate reconciliation reports.

The initial release focuses on file-based reconciliation through a guided Streamlit interface. The reconciliation engine must remain independent of the presentation layer and specific data source formats.

## Planned initial release capabilities

All 18 product requirements are approved for the initial release. The Data Sources workflow supports independent file and worksheet selection. Ingestion and full acceptance verification remain pending. See the [traceability matrix](traceability-matrix.md) for the requirement list and status.

- One-to-one dataset reconciliation
- Excel and configurable delimited file support
- Cross-format comparison
- Dataset preview and profiling
- Key-based, row-position, and keyless comparison
- Schema comparison and configurable column mapping
- Single and composite reconciliation keys
- Configurable duplicate handling
- Data normalization
- Configurable comparison rules and tolerances
- Deterministic reconciliation results
- Record-level and column-level discrepancy investigation
- Original record traceability
- Reconciliation dashboards and acceptance evaluation
- Excel, CSV, JSON, PDF, and HTML report exports
- Reusable JSON configuration files
- Session-based data processing
- Privacy-conscious and resource-aware processing
- Guided Streamlit user interface

## Product principles

- Prioritize correctness over convenience.
- Prevent silent data loss.
- Preserve original ingested records unchanged.
- Account for every original ingested record.
- Produce deterministic comparison results.
- Make reconciliation outcomes explainable and traceable.
- Apply user-configured rules consistently.
- Keep the reconciliation engine independent of the presentation layer.
- Isolate data source-specific behaviour from core reconciliation logic.
- Use the same authoritative execution result for the dashboard, discrepancy investigation, and exports.
- Consider security, privacy, performance, and maintainability throughout development.
- Keep architectural complexity to what the product requires.
