# Configuration design

The configuration service owns the session’s editable settings and coordinates import, export, and validation. Pydantic v2 validates structured configuration. Core rules resolve settings and check compatibility. Application services coordinate parsing, validation, and execution without duplicating those rules. File persistence uses portable JSON through an injected serialization adapter. [Data model and contracts](data-model-and-contracts.md#configuration-models) · [R15](../requirements/R15-configuration-persistence.md)

## Layers and ownership

| Layer | Owner and lifetime |
| --- | --- |
| Product defaults | Approved defaults supply absent settings where the baseline defines a default. |
| Imported configuration template | Versioned settings and optional descriptive metadata from a JSON file. Validate and stage a candidate before applying it. |
| Mutable active configuration | Session-owned working copy. Start from defaults or a confirmed import and edit through configuration service actions. Maintain a revision and unsaved-change indicator. |
| Effective validated configuration | Resolve product defaults, explicit global values, then applicable column overrides. Enforce mandatory mode, role and type constraints by reporting incompatibility. Bind validation evidence to current inputs and effective settings, including pending checks. |
| Immutable execution snapshot | Capture effective settings and bind them to the two current parsed input versions at execution admission. The preparation gate validates those settings against actual data. A completed result retains the snapshot for display and export. |
| Investigation view state | Session-local filters, sort, paging, and presentation options keyed to the displayed result. Reusable preferences may be part of configuration files where R15 permits. |
| Export preferences | Session-local defaults and per-export selections. Capture the actual scope and settings in an immutable export request tied to the selected result. |

Track document edits separately from the freshness of the result. Saving a reusable configuration or editing view preferences may change the configuration file or its unsaved indicator while the reconciliation revision stays the same.

## Editing, import and reuse

- **Create and edit.** Initialize defaults and applicable settings for each side. Validate edits structurally, keep correctable drafts, and surface missing prerequisites and incompatibilities without rewriting user selections. Track edits against the last applied or downloaded settings. Confirm a destructive reset, apply defaults through the same invalidation rules, and preserve the approved workflow reset and session clearing distinctions.
- **Stage an import.** Bound file size and nesting, parse JSON as data, validate its envelope, and apply an explicitly supported migration if necessary. Reject invalid structure and unsupported versions without safe migrations. Preview the candidate and diagnostics. Require explicit confirmation to replace an existing active configuration in full. Declining leaves active settings and dependent state intact. Automatic merging is outside the release scope.
- **Configuration first.** Apply the template’s applicable input settings as each dataset arrives. Validate format, worksheet and column expectations against the inputs. Keep checks pending where required data is missing.
- **Datasets first.** On confirmed replacement, compare per-side effective parsing settings with those used by each active version. On explicit application of changed parsing settings, reparse affected uploads from unchanged originals and revalidate dependent settings. Leave unchanged inputs intact. A parse failure blocks readiness against the new settings and never authorizes reuse of an old parsed version for the changed side.
- **Download and reuse.** Export allowed settings plus version metadata. Structurally valid incomplete or dataset-incompatible drafts can be downloaded with their status clear. Invalid structures cannot be presented as valid configuration files. Reapply the same validation to subsequent imports and retain the editable working copy within the current session.

[R15-FR-001–011 and R15-BR-001–007](../requirements/R15-configuration-persistence.md)

## Serialization and validation layers

| Boundary | Responsibility |
| --- | --- |
| Version envelope | Read schema and application version. Preserve optional template version and applicable descriptive metadata and timestamps. Keep application version metadata distinct from the schema version that selects decoding and migration. |
| Migration | Apply only implemented, supported version-to-version conversions. Validate migrated settings again and explain incompatibilities. Supported version ranges, physical field names and migration rules remain design and implementation work. |
| Structural checks | Bound input size and nesting. Validate allowed properties, types, ranges and required version metadata. Reject credentials, tokens, executable content, SQL and shell commands, and arbitrary path or URL access. |
| Semantic checks | Validate settings and combinations without relying on active rows. Check supported modes, roles and rule compatibility. Distinguish invalid configuration from a valid configuration that cannot be applied to the current inputs. |
| Dataset compatibility | Check active versions, mapping and key/order roles, schema policy, and actual conversions where required. Reuse core schema evidence independently of optional detailed profiling. |
| Safe output | Serialize allowed declarative settings only. Exclude dataset records and checksums, results and execution IDs, profiling and metrics, credentials, unrelated paths, and session state. Current result selection and execution snapshots are separate from reusable configuration files. |

[R15 versioning and safety](../requirements/R15-configuration-persistence.md#functional-requirements) · [R17-FR-008](../requirements/R17-security-and-data-privacy.md#functional-requirements)

## Compatibility and execution gates

| Status | When it applies |
| --- | --- |
| `INVALID_CONFIGURATION` | Invalid configuration file or settings contract, including unsupported version without safe migration. |
| `INCOMPATIBLE` | Known blocking dataset or capability incompatibility with otherwise valid settings. |
| `PENDING_VALIDATION` | Required datasets are unavailable or applicable preparation checks remain, with no known overriding blocker. |
| `COMPATIBLE_WITH_WARNINGS` | Applicable checks have completed successfully with warnings. |
| `COMPATIBLE` | Applicable checks have completed successfully without warnings. |

The status summarizes compatibility. Readiness uses the underlying checks. Missing inputs and known blockers prevent initiation. Once preliminary validation passes, pending data-dependent checks alone allow explicit initiation of preparation. A required failed conversion under Strict schema compatibility blocks before matching even under Report and continue. After initiation, a blocking preparation failure is `VALIDATION_FAILED`. Recheck evidence against the pinned input and configuration revisions at initiation and before matching. [H-01 and R11 gates](reconciliation-engine-design.md#processing-pipeline)

## Invalidation matrix

Apply invalidation to the scope touched by the change. “Re-evaluate” means evidence or readiness relying on changed settings is no longer current. Dataset-only inference and profile statistics stay bound to the immutable parsed version. Rebuild the schema comparison projection when its participating columns, mappings, roles, or policy change. Rule-dependent preview and validation status always refer to the settings that produced them.

| Change | Parsed data | Schema analysis or comparison | Profiling | Deduplication preview | Preliminary checks and readiness | Latest result freshness |
| --- | --- | --- | --- | --- | --- | --- |
| Replace input | Ingest affected side | Rebuild affected evidence and comparison | Invalidate affected side | Invalidate affected previews | Re-evaluate | Stale |
| Change parsing | Reparse affected original | Rebuild affected evidence and comparison | Invalidate affected side | Invalidate affected previews | Re-evaluate | Stale |
| Change mapping, exclusions or schema settings | Reuse | Re-evaluate comparison and role checks | Reuse | Invalidate if applicable inputs or rules change | Re-evaluate | Stale |
| Change reconciliation mode | Reuse | Re-evaluate applicable comparison checks | Reuse | Invalidate only affected preparation evidence | Re-evaluate | Stale |
| Change reconciliation keys or key policy | Reuse | Re-evaluate affected roles | Reuse | Invalidate only if a preview dependency changes | Re-evaluate | Stale |
| Change deduplication | Reuse | Reuse dataset evidence | Reuse | Invalidate affected side | Re-evaluate | Stale |
| Change normalization or conversion policy | Reuse | Reuse inference, re-evaluate affected compatibility | Reuse | Invalidate affected preparation | Re-evaluate | Stale |
| Change comparison rules | Reuse | Reuse inference, re-evaluate rules and applicable check evidence | Reuse | Invalidate only affected preparation evidence | Re-evaluate | Stale |
| Change acceptance configuration | Reuse | Reuse | Reuse | Reuse | Re-evaluate applicable criteria configuration | Stale |
| Change investigation view | Reuse | Reuse | Reuse | Reuse | Unchanged | Unchanged |
| Change export preferences | Reuse | Reuse | Reuse | Reuse | Unchanged | Unchanged |

Changing preview size only changes the display slice. Revalidation preserves explicit user mappings for review. Mark the latest successful result stale on an input replacement, reparse, or actual execution-affecting configuration change. Keep its immutable snapshot and evidence available while retained. Use [session retention rules](session-and-state-management.md#latest-result-retention) for failure, replacement and eviction.

## R04 session foundation

[Comparison mode and preliminary policy](../../src/diffiq/domain/comparison.py) provide stable mode identifiers and checks over explicit prerequisite facts. [Comparison Setup](../../src/diffiq/services/comparison_setup.py) retains a session mode and revision. It assesses both current dataset versions under the dataset selection lock. An assessment uses evidence only for its own session, exact settings revision and both input versions. Missing validators remain pending. Missing uploads or unapplied parsing drafts block preliminary readiness. Naturally inapplicable key facts are dormant outside keyed mode. Active keyless conflicts stay blocking. Future settings owners supply real evidence and retain their actual values.

## R05 schema evidence

[Core schema comparison](../../src/diffiq/domain/schema.py) groups effective labels under the case setting, retains all identities and reports unique name candidates, ambiguities, relative order and inferred type evidence. [Schema comparison service](../../src/diffiq/services/schema_comparison.py) uses immutable dataset versions, a schema settings revision and session ownership. Cache semantic types once per inferred version. Case and policy changes rebuild the projection, and mode changes retain it. Discard stale work after new published versions or changed schema settings. Preserve the current report during unapplied parsing drafts.

The initial policy check uses the original structural findings. R06 owns explicit mapping and exclusions. R09 and R11 supply actual conversion and preparation evidence. Preserve original findings when later compatible choices resolve a difference.

## Mapping and original key evidence

[Mapping choices](../../src/diffiq/domain/mapping.py) use exact version-bound column identities. Suggestions are advisory; stale bindings remain visible for explicit rebinding. Strict structural resolution accounts for active mapped and excluded columns while retaining original schema observations. Ordinary comparison exclusion preserves the valid key role.

[Original key analysis](../../src/diffiq/services/key_analysis.py) captures session, current versions and settings under the existing selection lock. It reuses kind-aware projections across exact candidates, publishes only for the captured basis and rejects over-budget work. Keys are dormant outside keyed mode. [Decision 49](../requirements/open-decisions.md#decision-49--original-and-prepared-key-diagnostics) separates original diagnostics from prepared-key validation.

## M-03 import compatibility decisions

[Decisions 46–48](../requirements/open-decisions.md#m-03-resolution) satisfy the mandatory gate. The R15 service stages structurally valid unresolved drafts and preserves settings through replacement attempts. Bind the exact expected worksheet when found. Require explicit alternative selection even for a sole differently named worksheet. Report format mismatch and require either a matching replacement or explicit remapping and parser-setting review. Re-ingest and revalidate only affected dependencies, preserving the opposite side.

Keep genuinely inapplicable mode and format settings dormant and restore and revalidate them when applicable. Apply structural, version and security validation to both active and dormant portable settings. Preserve incompatible rules with blocking diagnostics. R04 keyless tolerance and null-policy conflicts remain incompatible. Portable references exclude session-specific dataset and column identifiers.

## Applied parsing controls in reusable configuration

Under decisions 28, 30–33 and 35, persist eligible applied options, including Excel error and formula mode, encoding choice, automatic/manual/None delimiter and quote/escape controls. BOM and actual detection observations, lineage, current attempts and unapplied drafts are runtime evidence. Do not persist them as options. Configuration import and its confirmation do not auto-ingest uploads. Apply changes to an affected original through the explicit R02 flow. Apply the approved M-03 decisions when implementing portable compatibility and reuse.

## R08 duplicate handling foundation

[Comparison Setup](../../src/diffiq/services/comparison_setup.py) owns independent version-bound deduplication settings and dormant choices. [Duplicate Analysis](../../src/diffiq/services/duplicate_analysis.py) scopes preview evidence to its session, affected dataset version and effective side settings. Relevant applied edits advance a preview revision, including changes reverted during an active operation. Other-side changes, dormant edits and mode changes leave applicable preparation evidence available. An unapplied parsing draft hides the affected preview until the draft is discarded or a new version is ingested. Original diagnostics remain bound to the ingested version. Residual policy is dormant outside keyed mode and remains an execution prerequisite for R11.

## R09 normalization foundation

Comparison Setup stages and applies or discards normalization drafts. The session records version-bound column overrides, inherits individual operations independently, and revalidates effective settings on role activation. Stale bindings remain visible for explicit review. Normalization and deduplication previews pin the affected rule and dataset scope. Strict schema preparation includes the required opposite-side evidence when applicable. The service admits exact work within cell and estimated scratch budgets, rejects over-budget operations, and uses paginated diagnostics. Applied changes invalidate only affected previews. Superseded operations cannot publish after a revision change. Original profile and selected-key evidence keeps its original population.

## R10 comparison rule foundation

[Comparison Setup](../../src/diffiq/services/comparison_setup.py) stages immutable global settings and overrides bound to versioned mapped pairs. Only ordinary active comparisons use their effective rules. Independent key and deduplication roles retain their own semantics. Preserve dormant exclusions, block incompatible active keyless rules, and request explicit correction for stale overrides. Rule and normalization drafts block prescribed-cell evaluation until applied or discarded. Superseded work cannot publish. Dataset replacement retires prior cell evidence. Existing R08/R09 preparation previews remain valid when their inputs and rules are unaffected.
