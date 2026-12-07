# Future enhancements

The following capabilities are explicitly deferred from the [initial release](product-overview.md). Their timing and release versions are open.

- Database connectors, SQL query-based reconciliation, pushdown processing, and large-scale database reconciliation
- Multi-file and multi-sheet reconciliation
- Configurable malformed-record exclusion and recovery with explicit user approval and an ingestion audit
- Custom transformations and expressions
- Fuzzy string and record matching, approximate record matching, AI-assisted record matching, and custom matching expressions
- Character-level differences and fuzzy similarity analysis for discrepancy investigation
- Intelligent duplicate matching, fuzzy duplicate resolution, custom deduplication expressions, and AI-assisted duplicate resolution
- AI-assisted semantic column mapping and one-to-many and many-to-one mappings
- Derived columns, user-defined normalization functions, and AI-assisted normalization recommendations
- Custom comparison expressions, user-defined comparators, and AI-assisted comparison rules
- AI-assisted reconciliation and root cause analysis
- Hybrid configuration management with a permanent library, user-specific configurations, and shared templates
- Configuration version history and rollback, selective import and merging, template inheritance, and parameterized configurations
- Disk-assisted, out-of-core, partition-aware, and distributed processing
- Background workers and persistent execution queues
- Authentication, authorization, RBAC, SSO, and private organizational or user-specific workspaces
- Permanent security audit logs, encryption at rest for persistent storage, data masking, data loss prevention, organization-specific retention and compliance-oriented deployment controls
- Persistent reconciliation history, historical navigation and trends, cross-execution comparisons, and AI-generated insights
- Interactive product tours, personalized workspaces, saved UI preferences, advanced mobile layouts, collaborative investigation and AI-assisted configuration guidance
- REST API and CLI interfaces, including configuration-based execution
- Scheduled reconciliation and scheduled reconciliation dashboards
- Scheduled report generation, email delivery, and permanent report history
- Custom report templates
- Parquet exports
- External system integrations, including Jira and Zephyr
- Data correction, remediation, and writeback

## Explicit merged-cell expansion

Optional expansion or fill of Excel merged cells is a future transformation. Decision 29 preserves stored anchors, genuine nulls and range metadata during initial-release ingestion.
