# ADR-0009 — Privacy and security boundaries for public and local execution

**ADR identifier.** ADR-0009

**Status.** Accepted at the logical design level in the approved architecture baseline. Implementation verification is pending.

## Context

Hosted unauthenticated and trusted local execution share untrusted input and report boundaries.

## Decision

Use hosted HTTPS, isolated session ownership and passive file ingestion. Bound uploads and archives, constrain configuration to declarative data, sanitize logging and render exports safely. Keep datasets and credentials out of shared caches, unrelated services and operational telemetry. Explain the different processing locations before upload.

## Alternatives considered

Local execution is supported. Community Cloud remains a proposal for public hosting, with separate trust and validation requirements. Permanent external storage and credential-dependent local use are outside the approved release scope. The provider configuration is unverified.

## Decision rationale

Defense at each I/O boundary protects uploaded data and result integrity without coupling the core to hosting or concrete file formats.

## Consequences

Preserve cached formula and text-mode distinctions, safe export defaults including warned raw CSV opt-in, scoped temporary artifacts and full traceability.

## Trade-offs

Trusted local use still requires untrusted file handling. Public access and user-downloaded copies have residual risks. Hosting, archive bounds, scanning coverage and cleanup need validation.

## Related requirements

R01, R02, R14, R15, R16, R17, R18. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[Threat boundaries](../security-and-privacy-design.md#threat-model-and-trust-boundaries) · [Verification matrix](../security-and-privacy-design.md#control-verification-matrix) · [Hosting readiness](../deployment-architecture.md#operational-readiness)

## Implementation validation requirements

Test malformed and oversized input boundaries, passive workbook handling, safety encodings, cross-session isolation and sanitized diagnostics with synthetic data. Verify actual transport and effective host privacy settings.

## Conditions for revisiting

Changes in deployment trust, accepted source types or regulatory scope require explicit design and owner review.
