# Deployment architecture

DiffIQ is one Python 3.12 deployable with Streamlit presentation, application services, a headless Polars-backed core and in-process adapters. The platform hosts the app endpoint and the user's browser exchanges uploads, views and downloads with it. Session resources stay within the application boundary. This design introduces no separate API, database, object store, queue or external AI service. [System architecture](system-architecture.md) · [Approved tools](technology-stack.md#approved-selections)

## Execution environments

| Environment | Role and validation |
| --- | --- |
| Local development | Use the approved Python 3.12 and uv baseline in a reproducible environment. Run headless and local UI checks with synthetic inputs. Validate platform imports and a locked dependency install once the application exists. |
| Local user execution | Run the same Streamlit application on the user's trusted machine. Prefer loopback binding for normal local operation. Use local resource settings and session-scoped temporary storage. Approved local-file functionality requires no application credentials. |
| Streamlit Community Cloud | Proposed initial public host. Verify Python selection, dependency installation, HTTPS, upload and download behavior, safe session handling and capacity on the actual candidate. Hosted processing happens on the server. |
| Container fallback | Package the same single application and dependency lock for a validated container runtime if needed. Prefer controlled temporary storage, non-privileged execution and explicit process and resource configuration. Establish HTTPS at the serving boundary for any public deployment. |

The choice of host and usable operating envelope remain unverified for DiffIQ. Streamlit documents resource limits, hibernation, and platform overrides of application settings. Verify startup and restart, actual resource and storage budgets, effective privacy-related settings, user-data egress, and connection and cleanup behavior in the host trial. Leave public hosting unapproved for release if required controls or capacity cannot be demonstrated. Local execution is the supported fallback, with container hosting evaluated separately if public hosting is needed. [Community Cloud app management](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) · [Community Cloud platform limitations](https://docs.streamlit.io/deploy/streamlit-community-cloud/status)

## Deployment topology

```mermaid
flowchart LR
    B["User browser"]
    subgraph H["One DiffIQ Python deployment on the local machine or hosted server"]
        U["Streamlit presentation"]
        A["Application services and session manager"]
        C["Headless reconciliation core"]
        I["Ingestion, report and resource adapters"]
        S["Session-owned inputs, configuration and retained result"]
        T["Scoped temporary files and report artifacts"]
        U --> A
        A --> C
        A --> I
        A --> S
        I --> T
    end
    B -->|Upload and workflow actions| U
    U -->|Views and authorized report downloads| B
```

The application owns session authorization, admission and result publication. Adapters own concrete file and artifact I/O. Operations invoked from the browser cross the hosted HTTPS boundary or the local serving boundary. The arrows describe runtime interaction. Source-code imports retain the established inward dependency direction. Keep session data temporary and isolated, including when reporting and cleaning resources. [Dependency direction](system-architecture.md#source-code-dependency-direction) · [Security boundaries](security-and-privacy-design.md#threat-model-and-trust-boundaries)

## Environment configuration and dependencies

| Configuration surface | Ownership and boundaries |
| --- | --- |
| Runtime and serving | Operator or local launcher supplies environment identity, binding, hosted HTTPS assumptions, controlled temporary directory and application startup settings. Validate effective settings on the running host. |
| Resource policy | Environment-owned file, dimension, operation, capacity, time and session settings. Local and hosted values may differ after validation. Keep proposed defaults distinct from validated deployment settings. |
| Operational logging | Environment sets log level and destination. Keep sensitive payloads out of logs and sanitize diagnostics in all environments. Verify how the hosting platform handles operational output. |
| Dependency lock | Use the approved project metadata and uv lock once established. Match Python 3.12 in development, CI and deployment and verify a clean build and platform dependencies. Community Cloud lists `uv.lock` among supported dependency files. Verify discovery, precedence and the resolved environment for the candidate revision. |
| Secrets and user settings | Deployment credentials, if needed for the host or CI, belong to the existing secret-management facilities, outside the repository, logs and reconciliation configuration. User JSON contains only allowed reconciliation settings and cannot alter operator limits or access secrets. |

[Community Cloud dependency discovery](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) · [Configuration boundary](configuration-design.md#layers-and-ownership) · [Resource limits and targets](performance-and-scalability-design.md#workload-scope-and-provisional-targets)

## Delivery workflow

1. Run the applicable local checks against a locked environment and synthetic data, then commit a scoped change with traceable verification.
2. Run the proposed GitHub Actions quality gates on candidate revisions when workflows exist. Review source, dependency changes, outputs and decision traceability before merge or the equivalent recorded solo approval. The workflow does not depend on paid branch-protection features.
3. Identify the approved commit and locked dependencies for a candidate environment. Deploy the approved revision through the chosen host mechanism and record the actual source revision, environment settings and verification run.
4. Run post-deployment smoke checks with synthetic data and check effective resource, session and privacy controls before wider availability. Tag a verified release and associate it with the tested commit and deployment record.
5. If a release regresses, stop or withdraw the affected release and redeploy the previous verified revision and compatible settings through the platform mechanism. Use a forward revert where needed and preserve Git history. Smoke test the rollback. Treat live session state as temporary and communicate possible loss across restarts and release changes.

This is the intended CI/CD architecture. Workflows, release automation, deployment and runtime verification remain pending. [Proposed quality gates](testing-strategy.md#proposed-quality-gates)

## Operational readiness

| Gate | Evidence required before release |
| --- | --- |
| Build and startup | Record tested commit, dependency environment, Python version and startup behavior from a clean environment. Verify core and adapter imports, local startup, hosted binding, and HTML/report dependencies. |
| Hosted resource behavior | Measure allowed CPU, memory, local temporary storage, upload and download behavior, concurrency and resource exhaustion. Observe startup, hibernation where applicable, restart and expiry. Confirm busy or rejected workloads receive actionable messages without misleading partial output. |
| Privacy and session isolation | Verify hosted HTTPS, pre-upload privacy guidance and download warning. Use two synthetic sessions to test separation, safe cleanup and download ownership. Verify effective provider behavior and check application and host logs for permitted metadata only. |
| Upload and reconciliation smoke | Upload valid Excel and delimited fixtures, exercise one run per approved mode across the release checks, and compare metrics and traceability against known expectations. Verify a known preliminary or preparation failure remains correctly classified. |
| Export smoke | Generate representative downloads across approved formats, verify usable content, expected scope and original references where applicable, and confirm standalone HTML opens offline. Check safe failure and stale result export. |
| Lifecycle and recovery | Exercise concurrent admission, M-06 explicit clearing restrictions and terminal recovery, timeouts, abandonment, eviction and cleanup. Check actual cancellation capability only if supported. Re-run a smoke workflow after restart or rollback. |
| Release decision | Record passed, failed and unverified gates for the target revision. If the hosted candidate is unsuitable, keep local execution as the fallback and evaluate container deployment before any public release claim. |

Hosting capacity, physical retention, supported caps, enforceable timeout and cleanup timing require runtime evidence. Documentation publication is not application deployment. [Security verification](security-and-privacy-design.md#control-verification-matrix) · [Benchmark evidence requirements](performance-and-scalability-design.md#benchmark-strategy)
