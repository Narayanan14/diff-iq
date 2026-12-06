# DiffIQ

**Compare. Validate. Reconcile.**

DiffIQ is a configurable data reconciliation platform for comparing datasets, validating consistency, and investigating discrepancies.

The current version provides a local Streamlit welcome screen and engineering tooling. Reconciliation is planned. The initial release scope includes Excel and delimited input, key-based, row-position and keyless matching, configurable comparison rules, discrepancy investigation, and report exports. [Product overview](docs/requirements/product-overview.md)

## Run locally

Install Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/). Run these commands from the repository root.

```sh
uv sync --locked --python 3.12
uv run streamlit run app/main.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`. Stop the application with Ctrl+C.

The stack uses Streamlit for presentation, Polars for future columnar reconciliation, and Pydantic v2 for future typed boundaries. The `uv_build` backend packages the pure-Python `src/diffiq` layout without custom build code. The installed package metadata supplies the displayed version. uv resolves the runtime and development dependencies in `uv.lock`.

## Verify changes

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked mypy
uv run --locked pytest --cov --cov-report=term-missing
uv export --locked --all-groups --no-emit-project --output-file .audit-requirements.txt
uv run --locked pip-audit --strict --disable-pip --require-hashes -r .audit-requirements.txt
```

Use `uv run --locked ruff format .` to apply formatting. Pytest and pytest-cov exercise package metadata, import isolation and Streamlit initialization. Hypothesis is available for future property-based tests. The dependency audit checks locked runtime and development packages applicable to the current platform and requires access to the advisory service.

## Repository layout

| Location | Contents |
| --- | --- |
| `app/` | Streamlit presentation entry point |
| `src/diffiq/` | Installable Python package, independent of Streamlit |
| `tests/` | Unit and integration smoke tests |
| `docs/requirements/` | [Approved requirements and traceability](docs/requirements/README.md) |
| `docs/architecture/` | [Architecture, design and decisions](docs/architecture/README.md) |
| `.github/workflows/` | Locked-environment quality and dependency checks |

The local foundation exposes no dataset upload interface. Streamlit usage statistics are disabled in the project configuration. Keep credentials, real datasets and generated reports out of source control. [Security and privacy design](docs/architecture/security-and-privacy-design.md)

## License

[MIT](LICENSE)
