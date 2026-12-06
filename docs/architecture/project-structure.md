# Project structure

The proposed tree describes ownership as capabilities are introduced. The repository is `diff-iq` and the installable Python package is `diffiq`.

```text
diff-iq/
    app/
        main.py
        pages/
        components/
        state/
    src/
        diffiq/
            models/
            services/
            ingestion/
            profiling/
            schema/
            validation/
            normalization/
            deduplication/
            matching/
            comparison/
            engine/
            results/
            exporters/
            configuration/
            infrastructure/
    tests/
        unit/
        integration/
        property/
        security/
        ui/
        fixtures/
    benchmarks/
    sample_data/
    docs/
        requirements/
        architecture/
            adr/
    .agents/
        skills/
    .github/
        workflows/
    .streamlit/
    AGENTS.md
    pyproject.toml
    uv.lock
    README.md
    .gitignore
    LICENSE
```

## Module ownership

| Path | Owner and responsibility |
| --- | --- |
| `app/main.py` | Presentation entry point and composition. Construct and inject concrete adapters and application services. |
| `app/pages/` | Presentation workflow steps, dashboard, investigation, reports and help. |
| `app/components/` | Reusable Streamlit inputs, tables, visualization and feedback. |
| `app/state/` | Streamlit widget and navigation state bindings. Business workflow transitions and session resource access are coordinated by application services. |
| `src/diffiq/models/` | Shared domain vocabulary and contracts for datasets, configuration, lineage and results where common ownership is useful. Physical representation remains open. Result contracts preserve immutable version-bound provenance. |
| `src/diffiq/services/` | Application operations and owned contracts for dataset, configuration, validation, execution, result querying, export, session and resource coordination. |
| `src/diffiq/ingestion/` | Concrete Excel and delimited input adapters and source metadata capture. |
| `src/diffiq/profiling/` | Headless, source-independent basic and detailed profiling computation. Reads schema-owned inferred type evidence as defined in Batch 2. |
| `src/diffiq/schema/` | Core schema comparison, column mapping semantics and required inferred-type ownership. |
| `src/diffiq/validation/` | Core reusable mode, mapping, key and configuration validation logic. Services arrange workflow gates. |
| `src/diffiq/normalization/` | Core transformations and conversion diagnostics for working values. |
| `src/diffiq/deduplication/` | Core independent deduplication operations, validation and audit semantics. |
| `src/diffiq/matching/` | Core key-based, positional and keyless strategies, including applicable residual duplicate rules. |
| `src/diffiq/comparison/` | Core paired value and cell outcome rules and applicable comparison calculations. |
| `src/diffiq/engine/` | Core reconciliation pipeline, strategy dispatch and coordination of processing stages. |
| `src/diffiq/results/` | Core classification and aggregation semantics, acceptance rules, and reusable read-only domain projections as needed. Services coordinate querying and publication into the latest successful session slot. |
| `src/diffiq/exporters/` | Concrete Excel, CSV, JSON, PDF and HTML report implementations. |
| `src/diffiq/configuration/` | Concrete portable JSON serialization and version handling. Configuration semantics belong to shared models and core validation, and import workflows belong to services. |
| `src/diffiq/infrastructure/` | Concrete session resources, temporary resources and related runtime integration. Business policies remain with application or core owners. |

## Dependency rules

- Presentation pages, state and components use application operations and the data they expose. The app entry point is the composition boundary and may import concrete adapters to wire them.
- Application services import core operations and shared domain models. They own the contracts they use for ingestion, configuration I/O, export and session resources. Adapters implement those contracts and may use the relevant domain data types. Services receive concrete implementations through injection.
- The core engine may compose schema, validation, preparation, matching, comparison and result operations. Core capabilities depend on shared domain types and lower-level operations they need, with imports arranged to avoid cycles. Result rules consume domain data without importing their engine caller. Shared models import neither services nor adapter implementations.
- Keep Streamlit inside the app boundary and external file and export libraries inside their adapters, except Plotly, which can also render presentation charts. Python and Polars may be used by headless domain operations. Typed boundary validation may use Pydantic where appropriate. [Source dependency diagram](system-architecture.md#source-code-dependency-direction)

## Tests, documentation, and repository files

| Path | Purpose |
| --- | --- |
| `tests/unit/` | Isolated rule, strategy, validation and service tests. |
| `tests/integration/` | End-to-end in-process workflows and concrete input, configuration and export checks. |
| `tests/property/` | Invariants such as deterministic attribution and one primary outcome per original. |
| `tests/security/` | Untrusted upload, serialized output, cleanup and cross-session isolation checks. |
| `tests/ui/` | Streamlit workflow, validation, progress and result-navigation checks. |
| `tests/fixtures/` | Small synthetic test inputs and expected outputs, including edge cases. |
| `benchmarks/` | Reproducible workloads and stage, memory and throughput measurements. |
| `sample_data/` | Synthetic examples for product exploration. |
| `docs/requirements/` | Approved requirements, decision log and traceability. |
| `docs/architecture/` | Architecture and technical design documentation. |
| `docs/architecture/adr/` | [Approved logical decision records](adr/README.md) with open physical validation and revisit conditions. |
| `.agents/skills/` and `AGENTS.md` | Future repo-specific agent guidance where needed. |
| `.github/workflows/` | GitHub Actions verification and automation definitions when introduced. |
| `.streamlit/` | Streamlit runtime and presentation settings appropriate for source control. |
| `pyproject.toml` and `uv.lock` | Package metadata, dependency declarations, tool configuration and dependency resolution. |
| `README.md`, `.gitignore`, `LICENSE` | Project entry documentation, exclusions for local or generated files, and MIT license text. |

## Incremental adoption

Add modules when a feature or contract has a concrete caller. Start with cohesive modules and split them when responsibilities or test boundaries warrant it. Keep tests aligned to stable interfaces and requirement IDs. Batch 1 adds architecture documentation only. [R11 engine and result](../requirements/R11-reconciliation-engine.md) · [R14 format boundaries](../requirements/R14-report-generation-and-export.md) · [R15 configuration](../requirements/R15-configuration-persistence.md) · [R16–R18](../requirements/README.md#documented-specifications)
