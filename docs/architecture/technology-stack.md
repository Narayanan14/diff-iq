# Technology stack

The approved stack supports one Python deployable. Polars is the single primary dataframe engine across ingestion and reconciliation. UI charts, format-specific parsing, and report rendering sit at their integration boundaries. Dependency versions beyond the approved Python 3.12 and Pydantic v2 lines are pending lockfile resolution and verification.

## Approved selections

| Technology | Responsibility and fit | Trade-off and validation still required |
| --- | --- | --- |
| Python 3.12 | Application runtime for presentation, services, core and adapters. Supports an in-process deployment and headless core execution. | Confirm dependency resolution and platform builds for local, CI and proposed hosting environments. |
| Streamlit | Browser workflow, state bindings, uploads, progress, tables and downloads in `app/`. Provides the UI entry point in the same deployable. | Verify reruns, session boundaries, upload and download behavior, progress, duplicate requests, and cleanup on the target runtime. |
| Polars | Primary dataframe processing for parsing where suitable, profiling, working data, matching, aggregation and result queries. Columnar operations fit the table-oriented workload. | Test ordering, null and type semantics, numerical precision, joins, memory behavior and available builds with representative fixtures. Keep original representations available where needed. |
| Pydantic v2 | Validate typed, declarative configuration and structured boundary inputs. Supports actionable validation errors. | Test strictness and coercion where originals or settings could be changed silently. Domain and dataset compatibility checks remain explicit. Reserve per-record dataframe processing for Polars. |
| openpyxl | Excel ingestion adapter for worksheet selection, values and workbook metadata. Exposes the workbook information the application needs. | Test cached value and formula-text modes, cache detection, metadata fidelity, safe archive handling and parsing memory. Apply archive checks independently of parsing. |
| Polars and Python standard library | Delimited ingestion adapter. Use standard-library parsing and encoding tools where required and Polars for table materialization and suitable parsing. | Exercise custom separators, encoding, escaped quotes, embedded line breaks, malformed record blocking, header generation and stable source references. Choose parser paths only after conformance checks. |
| Plotly | Interactive result charts in the live application. | Verify browser behavior, readability and bounded chart payloads. Chart adapters consume authoritative projections. |
| XlsxWriter | Excel report writer. Supports workbook layout and explicit typed writing at the export boundary. | Verify safe text against spreadsheet formula interpretation, native values, worksheet limits, memory and report completeness. |
| ReportLab and pypdf | Lay out paginated PDF summaries and independently parse staged PDFs before publication. | Qualify font coverage, large summary layouts and peak rendering memory on supported runtimes. |
| Jinja2 and native browser controls | Package standalone HTML through an autoescaped shell with trusted embedded code, CSS and offline meter charts. The locked Plotly browser bundle alone exceeds the provisional artifact cap. [Visual report encodings](report-writer-formats.md#pdf-and-standalone-html) | Qualify practical browser memory and delivery capacity on supported runtimes. |
| Polars and Python standard library | Serialize applicable CSV tabular projections and structured JSON at the export boundary. | Verify encoding, quoting, spreadsheet-safe defaults and raw CSV opt-in. Test exact round trips where applicable, valid JSON and machine-readable undefined values. |
| uv | Resolve and synchronize development and CI environments, supporting reproducible installation. | Verify fresh installation on supported platforms and how each deployment consumes the declared dependencies. |
| `pyproject.toml` | Declare runtime, dependencies, package metadata and applicable tool configuration in a standard project file. | Validate source package discovery, dev dependency groups and the supported entry point with a clean install. |
| `uv.lock` | Record the resolved dependency graph so development, CI and supported deployments can reproduce it. | Verify locked sync and deployment consumption. Validate a reproducible deployment build or lock-derived install path if the host uses a different build interface. |
| pytest | Exercise core logic headlessly and test service, adapter, security and UI integration. | Validate fixtures and the supported UI test approach. Use real file and serialization boundaries in relevant integration cases. |
| pytest-cov | Report exercised modules and branches under pytest. | Check source discovery and reporting. Pair coverage with requirement-linked assertions. |
| Hypothesis | Generate edge cases and test accounting, determinism and mode invariants. | Bound examples and fixture size so checks remain reproducible and diagnosable. |
| pytest-benchmark | Capture reproducible timing across selected stages and workloads. | Record environment and variance. Validate thresholds with representative workloads before adoption. |
| psutil | Observe process resource use, including memory during benchmarks. | Validate sampling overhead, available metrics and how concurrent work affects process-level measurements. |
| Ruff | Lint and format Python code through repository and CI checks. | Establish a compatible rule configuration and verify generated or excluded paths as applicable. |
| mypy | Type-check domain and service boundaries. | Confirm library stubs and typing support and validate configured checks against representative integrations. |
| pip-audit | Check declared or resolved Python dependencies for known advisories. | Verify coverage of the resolved environment and document handling of findings. Advisory availability and coverage can vary. |
| Git | Version requirements, architecture, code and configuration. | Keep temporary data, user uploads and generated reports outside version control. |
| GitHub | Host the public repository for review and collaboration. | Confirm repository settings and use synthetic fixtures and sanitized diagnostics. |
| GitHub Actions | Run reproducible quality and verification jobs against repository changes. | Validate runner and Python support, lockfile synchronization and separation of deterministic checks from environment-sensitive benchmarks. |

## Deployment choices

| Option | Status | Boundary and validation |
| --- | --- | --- |
| Local execution | Supported release option | Run Streamlit and reconciliation on the local machine. Verify clean Python 3.12 installation, package resolution, filesystem access and resource checks on supported environments. |
| Streamlit Community Cloud | Proposed initial public host | Validate Python 3.12 and build dependency support, app entry point and package discovery, upload and download sizes, memory and CPU, concurrency, startup, idle and restart behavior, temporary filesystem handling, and cleanup after abandoned sessions. Exercise unauthenticated public access with concurrent isolated sessions and verify privacy messaging. |
| Container-based deployment | Possible alternative | Preserve the single application boundary. If selected, validate image build and runtime platform, resource configuration, temporary storage, session isolation and cleanup under the same acceptance conditions. |

## Compatibility and hosting validation plan

1. Create the project manifest and resolve the lockfile during implementation. Use a clean Python 3.12 environment in local verification and CI. Verify imports, installation of `diffiq`, app startup, and dependency auditing.
2. Run representative Excel, delimited, and cross-format fixtures through all three modes. Compare original references, conversions, null semantics, deterministic ordering and outcomes against the requirements. Exercise configuration round trips and all five report formats with traceability, scope and safety assertions.
3. Measure stage time, peak process memory, throughput and result size using reproducible workloads. Cover wide and duplicate-heavy inputs, high mismatch rates, large result materialization and concurrent sessions. Measure parsing, profiling and export separately from reconciliation.
4. Exercise capacity admission, resource rejection, timeouts, cleanup, and concurrent session isolation on a candidate host using synthetic inputs. Base supported limits and deployment claims on measured evidence, including dependency reproducibility and offline report viewing. Review the public hosting proposal against those results before rollout.

Compatibility, performance targets and public hosting suitability are pending verification. [R02 parsing](../requirements/R02-data-ingestion-and-parsing.md) · [R11 engine](../requirements/R11-reconciliation-engine.md) · [R14 export](../requirements/R14-report-generation-and-export.md) · [R15 configuration](../requirements/R15-configuration-persistence.md) · [R16 performance](../requirements/R16-performance-and-scalability.md) · [R17 security](../requirements/R17-security-and-data-privacy.md) · [R18 interface](../requirements/R18-ui-ux-design.md)
