# DiffIQ

**Compare. Validate. Reconcile.**

DiffIQ is a configurable data reconciliation platform for comparing datasets, validating consistency, and investigating discrepancies.

The Data Sources workflow lets you select one source and one target. It verifies uploads and ingests Excel and delimited inputs using independent settings. After ingestion, review independent previews and request exact detailed profiling. Comparison Setup lets you select a mode and see which prerequisites still need validation. The initial release scope includes Excel and delimited input, key-based, row-position and keyless matching, configurable comparison rules, discrepancy investigation, and report exports. [Product overview](docs/requirements/product-overview.md)

## Run locally

Install Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/). Run these commands from the repository root.

```sh
uv sync --locked --python 3.12
uv run streamlit run app/main.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`. Stop the application with Ctrl+C.

The stack uses Streamlit for presentation, Pydantic v2 for typed settings, and openpyxl worksheet metadata, format and passive formula reference utilities. Polars stores ingested originals and lineage and will support reconciliation. The `uv_build` backend packages the pure-Python `src/diffiq` layout without custom build code. The installed package metadata supplies the displayed version. uv resolves the runtime and development dependencies in `uv.lock`.

## Select data sources

Select each file and worksheet as applicable. Review the parsing settings for that side and select **Ingest Data**. Uploads and widget reruns leave ingestion idle. Use **Apply & Re-ingest** to parse with changed settings, **Discard changes** to restore the applied settings, or **Retry ingestion** to reuse the original file and the last failed settings. Both sides need a successful current dataset with all drafts applied or discarded to proceed.

Choose the format and upload one file in each panel. Supported Excel files use .xlsx. Delimited files support .csv, .tsv, .txt, .psv, .dat and .tab, regardless of case. The delimiter defaults to automatic detection. Select a named delimiter, a custom character, or single-column mode to override it. After ingestion, review the effective delimiter, detection outcome, encoding, BOM, dimensions, and any warnings or errors in that side’s panel.

Excel lists eligible worksheets in workbook order, marks hidden and very hidden worksheets, and excludes chart sheets. A single eligible worksheet is selected automatically. Choose explicitly when several are available. You can replace or remove either upload independently. Selection readiness indicates that both sides have passed the selection checks and have the required worksheet and delimiter choices.

The provisional upload limits are 50 MiB per file (52,428,800 bytes) and 100 MiB for the selected pair (104,857,600 bytes). Override the application limits with positive integer environment values `DIFFIQ_UPLOAD_PER_FILE_BYTES` and `DIFFIQ_UPLOAD_COMBINED_BYTES`. Streamlit applies a native per-widget limit rounded up to MiB. The application enforces exact byte limits.

Excel archive inspection defaults to 2,048 entries, 1 MiB for the central directory, 128 MiB total expanded, 64 MiB expanded per entry, and 2 MiB per parsed metadata part. These bounds limit index allocation, checksum work, and metadata memory. Override with `DIFFIQ_ARCHIVE_ENTRIES`, `DIFFIQ_ARCHIVE_DIRECTORY_BYTES`, `DIFFIQ_ARCHIVE_EXPANDED_BYTES`, `DIFFIQ_ARCHIVE_ENTRY_BYTES`, and `DIFFIQ_ARCHIVE_METADATA_BYTES`. The adapter checks actual decompressed sizes and checksums in chunks and only interprets worksheet metadata and worksheet root elements. These development limits have no hosted capacity benchmark.

## Preview and profile

Each ingested side shows the first 100 records by default, original row locations and disambiguated column labels. Adjust **Preview records** without reparsing. Select **Run detailed profiling** to compute full-dataset statistics for that side. A draft preserves the current profile. Applying a change or replacing the input invalidates the affected version.

Provisional row, payload and profile work defaults are 500 preview rows, 2 MiB of preview data and a 256 MiB estimated profile work budget. Configure them with `DIFFIQ_PROFILE_PREVIEW_ROWS` (at least 100), `DIFFIQ_PROFILE_PREVIEW_BYTES` and `DIFFIQ_PROFILE_WORK_BYTES`. The UI explains a reduced preview and rejects exact profiling that cannot fit the configured budget. These engineering defaults have local synthetic checks. Hosted capacity is pending.

## Compare setup

Open **Comparison Setup** and select Key-based, Row position, or Keyless multiset. Key-based is the session default. Mode selection survives navigation and ingestion changes. Changing mode invalidates its prior validation evidence while the parsed inputs and profiles stay available. Missing input prerequisites block setup. Unavailable mapping, key or rule validation remains pending. See [R04](docs/requirements/R04-comparison-modes.md) for mode semantics and downstream execution scope.

## Review schemas

Comparison Setup shows both ingested schemas automatically. Column names are case-insensitive and the schema policy is Flexible by default. Review common-name candidates, side-only columns, ambiguity, inferred kinds and order. Select case-sensitive matching to compare exact labels. Strict blocks unresolved structural differences while inferred types and ordering remain informational. Missing valid mappings block comparison. Rule and preparation prerequisites remain pending.

Schema inference runs once per active dataset version within the session. Set the estimated full-inference work budget with `DIFFIQ_SCHEMA_WORK_BYTES` (default 256 MiB). The app reports an explicit failure when the estimate exceeds the budget and preserves the original datasets. Hosted capacity remains subject to qualification.

## Map columns and choose keys

In **Comparison Setup**, accept individual name suggestions or choose exact source and target columns. Column positions distinguish duplicate labels. Edit or remove pairs and set exclusions explicitly. Review stale mappings after replacement or applied re-ingestion.

In Key-based mode, select ordered pairs or review and apply an advisory recommendation. Original diagnostic search evaluates up to 12 single candidates and 12 two-column candidates from the first six mapped pairs. Full original records contribute to every evaluated candidate. DIFFIQ_KEY_WORK_BYTES defaults to 256 MiB of estimated work. DIFFIQ_KEY_COMPONENT_CELLS defaults to 12 million component cells. These controls bound admission and computational work. Prepared diagnostics and hosted capacity remain downstream.

## Ingestion resource controls

The headless adapter uses provisional IngestionLimits. Defaults include 500,000 output rows, 200 fields per record, 10 million retained cells, 1 Mi decoded characters per field, 4 Mi decoded characters per record and a bounded 64 Ki character delimiter sample. Scanned logical records and fields, the footer window, decoding chunks and frame batches have separate bounds. Configure limits when composing the parser. These bounds are engineering defaults. Hosted capacity qualification remains pending. Local reconciliation retains its latest successful result for the session, subject to the reconciliation work budget.

Headless Excel ingestion additionally bounds actual coordinates, worksheet and supporting XML bytes, nodes, nesting, shared strings, styles, formula ranges and projected output. The default caps include 500,000 for the highest worksheet row, 200 for the highest column, one million stored cells and two million projected cells. Formula caches are the default with a staleness warning. Use ExcelSettings to select formula text or preserve ordinary typed data-cell errors. Typed header errors block both policies.

## Verify changes

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked mypy
uv run --locked pytest --cov --cov-report=term-missing
uv export --locked --all-groups --no-emit-project --output-file .audit-requirements.txt
uv run --locked pip-audit --strict --disable-pip --require-hashes -r .audit-requirements.txt
```

Use `uv run --locked ruff format .` to apply formatting. Pytest and pytest-cov exercise package metadata, import isolation, selection and archive inspectors, resource isolation, Streamlit selection and ingestion, both headless parsers, and the ingestion lifecycle. Hypothesis checks parsing invariance across decoder and dataframe batch boundaries. The dependency audit checks locked runtime and development packages applicable to the current platform and requires access to the advisory service.

## Repository layout

| Location | Contents |
| --- | --- |
| `app/` | Streamlit presentation entry point |
| `src/diffiq/` | Installable Python package, independent of Streamlit |
| `tests/` | Unit, adapter and Streamlit integration tests |
| `docs/requirements/` | [Approved requirements and traceability](docs/requirements/README.md) |
| `docs/architecture/` | [Architecture, design and decisions](docs/architecture/README.md) |
| `.github/workflows/` | Locked-environment quality and dependency checks |

Uploads are held in session-owned memory and released by the selection service on replacement or removal. Streamlit usage statistics are disabled in the project configuration. Keep credentials, real datasets and generated reports out of source control. [Security and privacy design](docs/architecture/security-and-privacy-design.md)

## License

[MIT](LICENSE)

### Preview duplicate handling

In **Comparison Setup**, use **Analyze original duplicates** for exact original row counts. Selected reconciliation-key counts remain under key analysis. Enable deduplication independently on either side, choose exact records or ordered key components, and apply the settings. Mapped and unmatched columns can serve independently as deduplication keys or ordering columns, including ordinary comparison exclusions.

Choose Keep First, Keep Last, or ordering columns with explicit precedence, direction, null placement and tie policy. Open **Preview deduplication** to review retained and removed records, original references and reasons by page. CSV values retain their original text ordering, and native Excel operands retain their supported typed ordering. Incompatible native ordering kinds require explicit compatible preparation. Preview uses the full admitted population and keeps the ingested data intact. Applicable normalization rules prepare deduplication keys and ordering columns. Exact-record groups still use original values. [Duplicate Handling](docs/requirements/R08-duplicate-handling.md)

### Normalize working values

Open **Normalization settings** in Comparison Setup. Stage global operations or overrides under a specific side and column, then apply or discard the staged changes. Global operations default to off and apply to compatible active roles. Explicit column conversions use Integer, Decimal, Date, Datetime, or Boolean. Review effective settings and use **Preview source normalization** or **Preview target normalization** to inspect prepared values, conversion reasons and original locators.

Strict is the default for conversion and preparation errors. Use Report and continue explicitly to preserve eligible work and affected originals under the applicable role policy. A required Strict schema conversion must still succeed. Dataset replacement and re-ingestion retire old bindings. Review or remove stale overrides and select the current column again. Normalization and deduplication previews preserve original values and are prospective. Matching and report publication belong to later increments. [Data Normalization](docs/requirements/R09-data-normalization.md)

### Compare two selected values

In **Comparison rule settings**, stage global rules and mapped-pair overrides, then apply or discard them. Configure rounding with a scale from 0 to 38 and either Half-even or Half-away-from-zero. Enter exact tolerances in decimal text. Use **Evaluate selected values** with a mapped pair and one ingested row from each side to verify the effective result, original locators, normalized values, and exact differences. The evaluator uses R09 preparation and the rows you select. Keyless settings require null equality and allow deterministic rounding. [Comparison rules](docs/requirements/R10-comparison-rules-and-tolerances.md)

### Execute reconciliation

In **Comparison Setup**, map the applicable columns, select a comparison mode and apply any settings drafts. Open **Reconciliation** to review blockers and checks that run during preparation. Select **Execute Reconciliation** to run once and view the stored counts and version-bound input references. A failed attempt preserves the previous successful result when capacity permits. After changes to applied settings or inputs, a retained result is identified as stale and keeps its original references. Use the confirmed **Clear session** action to remove the session’s inputs, settings and result after active work has finished.

In **Reconciliation**, review the inputs and choose Informational, Strict, or Configurable acceptance. Apply edits before running. Leave a numeric threshold blank to omit it, or enter zero to require zero. A keyless run retains an existing mismatched-pair threshold as dormant. Changing applied acceptance settings marks the previous result stale while preserving its original verdict.

Open **Mismatch analysis** beneath the dashboard. Paired results open in **Column Analysis**, with full-column statistics above consolidated mismatch details. Use **Record Analysis** to select a pair and see its mismatched columns first. Keyless results open in **Group Analysis** with signature and occurrence contributors. **Unmatched Records**, **Data Quality**, and **Audit & Traceability** provide applicable original and preparation evidence. Select a table row to open its details below. Search by key or original reference, choose value representations, or reset filters for the active section. Dashboard scopes open the corresponding investigation view for the retained result.

The dashboard shows the execution snapshot, overall match and unmatched rates, applicable paired rates, original and eligible coverage, outcome charts, schema findings, column metrics, and preprocessing and quality evidence. Open **Effective configuration** for the settings used by that execution. The acceptance table explains each configured, omitted, undefined, or inapplicable criterion. [Dashboard verification](docs/requirements/traceability-matrix.md#r12-dashboard-and-acceptance-evidence) · [Investigation verification](docs/requirements/traceability-matrix.md#corrective-investigation-foundation)

Open **Export & Reporting** to choose a report, review its scope and coverage, then generate and download files. Dashboard and investigation actions open the same workflow with relevant sections and filters. [Export & Reporting guide](docs/architecture/reporting-workflow.md)
