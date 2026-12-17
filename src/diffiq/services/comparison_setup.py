"""Session-owned comparison settings and version-bound preliminary assessment."""

from collections.abc import Callable, Iterable, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from time import monotonic
from typing import Literal
from uuid import UUID, uuid4

from diffiq.domain.acceptance_config import AcceptanceConfig
from diffiq.domain.comparison import (
    CheckStatus,
    ComparisonAssessment,
    ComparisonCheck,
    ComparisonMode,
    ComparisonSettings,
    ModeValidationEvidence,
    ValidationBasis,
    assess_comparison,
)
from diffiq.domain.comparison_evaluation import Outcome, RuleResult
from diffiq.domain.comparison_rules import (
    ComparisonRules,
    PairOverrides,
    RuleSettings,
    resolve_rules,
)
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateSettings,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
    validate_config,
)
from diffiq.domain.execution import (
    CompatibilityConversion,
    ExecutionAdmission,
    ExecutionDiagnostic,
    ExecutionFailure,
    ExecutionInput,
    ExecutionPlan,
    ExecutionStage,
    Severity,
)
from diffiq.domain.keys import InvalidKeyPolicy, KeySettings
from diffiq.domain.mapping import (
    ColumnBinding,
    ColumnPair,
    MappedColumn,
    MappingReport,
    MappingSettings,
    assess_mapping,
)
from diffiq.domain.normalization import (
    MAX_COLUMNS,
    EffectiveRule,
    NormalizationSettings,
    Role,
    resolve_rule,
)
from diffiq.domain.normalization_prepare import NormalizationLimit, NormalizationLimits
from diffiq.domain.profiling import ProfileLimitError
from diffiq.domain.reconciliation import ReconciliationAttempt, ReconciliationResult, build_result
from diffiq.domain.reconciliation_preparation import (
    PreparationResult,
    prepare_reconciliation,
    reconciliation_preparation_cost,
)
from diffiq.domain.schema import NameMatching, SchemaPolicy, TypeFinding
from diffiq.domain.sources import Side
from diffiq.services.comparison_probe import ComparisonProbe, ProbePlan, evaluate_probe
from diffiq.services.dataset_ingestion import DatasetIngestion
from diffiq.services.dataset_selection import DatasetSelection
from diffiq.services.duplicate_analysis import DuplicateAnalysis, DuplicateLimits
from diffiq.services.export_service import ExportService, ReportWriter
from diffiq.services.investigation_evidence import (
    DetailPage,
    FieldDetail,
    PairDetail,
    RecordDetail,
    RecordFields,
    ValueWindow,
    diagnostic_field,
    original_value_window,
    pair_cells,
    pair_detail,
    record_detail,
    record_fields,
)
from diffiq.services.investigation_originals import (
    DiagnosticPage,
    DiagnosticQuery,
    DuplicateQuery,
    DuplicateRow,
    OccurrenceQuery,
    OccurrenceRow,
    OriginalQuery,
    OriginalRow,
    diagnostic_projection,
    duplicate_projection,
    occurrence_projection,
    original_projection,
)
from diffiq.services.investigation_pairs import (
    CellRow,
    PairQuery,
    PairRow,
    ProjectionPage,
    ProjectionScope,
    pair_projection,
)
from diffiq.services.investigation_queries import (
    InvestigationPage,
    ResultScope,
    column_cells,
    investigation_page,
    signature_fields,
    signature_window,
)
from diffiq.services.key_analysis import KeyAnalysis, KeyLimits
from diffiq.services.normalization_analysis import (
    PreparationPlan,
    PreparationScope,
    excel_epoch,
    required_pair,
    type_family,
)
from diffiq.services.reconciliation_results import (
    EvidenceKind,
    EvidencePage,
    ExecutionState,
    InvestigationIntent,
    InvestigationScope,
    ResultDataset,
    RetainedResult,
    checked_result_size,
    evidence_page,
)
from diffiq.services.schema_comparison import SchemaComparison, SchemaLimits


class ComparisonSetup:
    def __init__(
        self,
        owner: str,
        selection: DatasetSelection,
        ingestion: DatasetIngestion,
        *,
        schema_limits: SchemaLimits = SchemaLimits(),
        key_limits: KeyLimits = KeyLimits(),
        duplicate_limits: DuplicateLimits = DuplicateLimits(),
        normalization_limits: NormalizationLimits = NormalizationLimits(),
        report_writers: Iterable[ReportWriter] = (),
    ) -> None:
        self._owner = owner
        self._selection = selection
        self._ingestion = ingestion
        self._settings = ComparisonSettings()
        self._normalization_draft = self._settings.normalization
        self._rule_draft = self._settings.rules
        self._acceptance_draft = self._settings.acceptance
        self._probe_limits = normalization_limits
        self._probe: ComparisonProbe | None = None
        self._probe_active = False
        self._execution: ExecutionPlan | None = None
        self._execution_running = False
        self._execution_state: ExecutionState | None = None
        self._result: ReconciliationResult | None = None
        self._result_bytes = 0
        self.exports = ExportService(
            self._selection.locked, self._export_snapshot, writers=report_writers
        )
        self._evicted_result: UUID | None = None
        self.schema = SchemaComparison(
            selection, ingestion, lambda: self._settings.schema, schema_limits
        )
        self.keys = KeyAnalysis(
            owner, selection, ingestion, lambda: self._settings, self.mapping, key_limits
        )
        self.duplicates = DuplicateAnalysis(
            selection,
            ingestion,
            duplicate_limits,
            lambda: self._settings.duplicates,
            self._normalization_plan,
            normalization_limits,
        )
        ingestion.on_dataset_invalidation(self._invalidate_probe)

    def _invalidate_probe(self, side: Side) -> None:
        self._probe = None

    @property
    def settings(self) -> ComparisonSettings:
        with self._selection.locked():
            return self._settings

    @property
    def normalization_draft(self) -> NormalizationSettings:
        with self._selection.locked():
            return self._normalization_draft

    @property
    def rule_draft(self) -> RuleSettings:
        with self._selection.locked():
            return self._rule_draft

    @property
    def acceptance_draft(self) -> AcceptanceConfig:
        with self._selection.locked():
            return self._acceptance_draft

    def stage_acceptance(self, settings: AcceptanceConfig) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            self._acceptance_draft = settings

    def apply_acceptance(self) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            self._acceptance_draft.validate(keyless=self._settings.mode is ComparisonMode.KEYLESS)
            if self._acceptance_draft != self._settings.acceptance:
                self._settings = replace(
                    self._settings,
                    acceptance=self._acceptance_draft,
                    revision=self._settings.revision + 1,
                )

    def discard_acceptance(self) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            self._acceptance_draft = self._settings.acceptance

    def stage_rules(self, rules: RuleSettings) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            report = self.mapping()
            allowed = {item.pair for item in report.valid} if report is not None else set()
            pairs = {item.pair for item in rules.pairs}
            if len(pairs) != len(rules.pairs) or len(pairs) > MAX_COLUMNS:
                raise ValueError("Use one override per mapped comparison pair.")
            if any(
                item.pair not in allowed and item not in self._settings.rules.pairs
                for item in rules.pairs
            ):
                raise ValueError(
                    "Select current mapped columns before editing their comparison rules."
                )
            self._rule_draft = rules

    def discard_rules(self) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            self._rule_draft = self._settings.rules

    def apply_rules(self) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            draft = self._rule_draft
            self.stage_rules(draft)
            if draft != self._settings.rules:
                self._install_settings(
                    replace(self._settings, rules=draft, revision=self._settings.revision + 1)
                )

    def effective_rules(self) -> tuple[tuple[ColumnPair, ComparisonRules], ...]:
        with self._selection.locked():
            settings = self._settings
            report = self.mapping()
            if report is None:
                return ()
            active = {item.pair for item in report.valid}
            if any(item.pair not in active for item in settings.rules.pairs):
                raise ValueError(
                    "Remove or reconfigure comparison overrides for stale mapped pairs."
                )
            defaults = settings.rules.defaults
            keyless = settings.mode is ComparisonMode.KEYLESS
            if keyless and (
                defaults.numeric_tolerance or defaults.temporal or not defaults.nulls_equal
            ):
                raise ValueError(
                    "Keyless mode requires global null equality and forbids global tolerances."
                )
            selected = tuple(item.pair for item in report.valid if item.compare)
            kinds = {side: self._comparison_kinds(side, selected) for side in Side}
            overrides = {item.pair: item.overrides for item in settings.rules.pairs}
            return tuple(
                (
                    pair,
                    resolve_rules(
                        defaults,
                        overrides.get(pair, PairOverrides()),
                        kinds=(kinds[Side.SOURCE][pair.source], kinds[Side.TARGET][pair.target]),
                        key=settings.mode is ComparisonMode.KEY_BASED
                        and pair in settings.key.pairs,
                        keyless=keyless,
                    ),
                )
                for pair in selected
            )

    def _comparison_kinds(
        self, side: Side, pairs: tuple[ColumnPair, ...]
    ) -> dict[ColumnBinding, str | None]:
        dataset = self._ingestion.get(side).dataset
        if dataset is None:
            return {}
        bindings = {pair.source if side is Side.SOURCE else pair.target for pair in pairs}
        normalized = {
            rule.column: rule.conversion
            for rule in self.normalization_rules(side, selected=bindings)
        }
        by_id = {item.internal_id: item.kind for item in dataset.columns}
        return {
            column: conversion.target.lower()
            if (conversion := normalized.get(column))
            else by_id[column.internal_id]
            for column in bindings
        }

    def probe_rows(self, side: Side) -> int:
        state = self._ingestion.get(side)
        return state.dataset.row_count if state.ready and state.dataset is not None else 0

    def _probe_plan(self, pair: ColumnPair, rows: tuple[int, int]) -> ProbePlan:
        if self._settings.mode is ComparisonMode.KEYLESS:
            raise ValueError("The cell evaluator applies to keyed or row-position comparison.")
        if (
            self._rule_draft != self._settings.rules
            or self._normalization_draft != self._settings.normalization
        ):
            raise ValueError(
                "Apply or discard rule and normalization drafts before evaluating values."
            )
        rules = dict(self.effective_rules()).get(pair)
        if rules is None:
            raise ValueError("Select a current ordinary comparison pair.")
        left = self._ingestion.get(Side.SOURCE)
        right = self._ingestion.get(Side.TARGET)
        if left.dataset is None or right.dataset is None or not left.ready or not right.ready:
            raise ValueError("Ingest both datasets and apply or discard parsing changes.")
        if not (0 <= rows[0] < left.dataset.row_count and 0 <= rows[1] < right.dataset.row_count):
            raise ValueError("Select a valid original row on both sides.")
        return ProbePlan(
            pair,
            PreparationScope(
                left.dataset, self.normalization_rules(Side.SOURCE, selected={pair.source})
            ),
            PreparationScope(
                right.dataset, self.normalization_rules(Side.TARGET, selected={pair.target})
            ),
            rules,
            rows,
        )

    def compare_values(self, pair: ColumnPair, rows: tuple[int, int]) -> ComparisonProbe | None:
        with self._selection.locked():
            if self._probe_active:
                raise ValueError("Wait for the active cell evaluation to finish.")
            plan = self._probe_plan(pair, rows)
            revision = self._settings.revision
            self._probe_active = True
            self._probe = None
        try:
            result = evaluate_probe(plan, self._probe_limits)
            with self._selection.locked():
                if self._settings.revision == revision and self._probe_matches(plan):
                    self._probe = result
                    return result
            return None
        finally:
            with self._selection.locked():
                self._probe_active = False

    def _probe_matches(self, plan: ProbePlan) -> bool:
        try:
            return self._probe_plan(plan.pair, plan.rows) == plan
        except ValueError:
            return False

    def current_probe(self, pair: ColumnPair, rows: tuple[int, int]) -> ComparisonProbe | None:
        with self._selection.locked():
            current = self._probe
            if (
                current is not None
                and current.plan.pair == pair
                and current.plan.rows == rows
                and self._probe_matches(current.plan)
            ):
                return current
            return None

    def stage_normalization(self, settings: NormalizationSettings) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            previous = set((item.side, item.column) for item in settings.overrides)
            if len(previous) != len(settings.overrides) or len(previous) > MAX_COLUMNS:
                raise ValueError("Use one normalization override per current side and column.")
            applied = self._settings.normalization.overrides
            for item in settings.overrides:
                if item not in applied and item.column not in self.duplicates.choices(item.side):
                    raise ValueError("Rebind the edited normalization rule to a current column.")
            self._normalization_draft = settings

    def discard_normalization(self) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            self._normalization_draft = self._settings.normalization

    def apply_normalization(self) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            draft = self._normalization_draft
            self.stage_normalization(draft)
            for side in Side:
                self.normalization_rules(side, draft)
            if draft != self._settings.normalization:
                self._install_settings(
                    replace(
                        self._settings, normalization=draft, revision=self._settings.revision + 1
                    )
                )

    def normalization_roles(self, side: Side) -> dict[ColumnBinding, tuple[Role, ...]]:
        with self._selection.locked():
            roles: dict[ColumnBinding, list[Role]] = {}
            mapping = self.mapping()
            if mapping is not None:
                for item in mapping.valid:
                    pair = item.pair
                    column = pair.source if side is Side.SOURCE else pair.target
                    if item.compare:
                        roles.setdefault(column, []).append(Role.COMPARISON)
                    if (
                        self._settings.mode is ComparisonMode.KEY_BASED
                        and pair in self._settings.key.pairs
                    ):
                        roles.setdefault(column, []).append(Role.KEY)
            config = self._settings.duplicates.for_side(side).effective
            for key in config.key:
                roles.setdefault(key, []).append(Role.DEDUP_KEY)
            for order in config.order:
                roles.setdefault(order.column, []).append(Role.ORDER)
            return {column: tuple(active) for column, active in roles.items()}

    def normalization_rules(
        self,
        side: Side,
        settings: NormalizationSettings | None = None,
        *,
        selected: set[ColumnBinding] | None = None,
    ) -> tuple[EffectiveRule, ...]:
        with self._selection.locked():
            dataset = self._ingestion.get(side).dataset
            if dataset is None:
                return ()
            settings = self._settings.normalization if settings is None else settings
            roles = self.normalization_roles(side)
            if selected is not None:
                roles = {column: active for column, active in roles.items() if column in selected}
            choices = self.duplicates.choices(side)
            if roles and any(
                item.side is side and item.column not in choices for item in settings.overrides
            ):
                raise ValueError(
                    f"Rebind or remove stale {side.value.lower()} normalization rules."
                )
            return tuple(
                resolve_rule(settings, side, column, descriptor.kind, roles[column])
                for column, descriptor in zip(choices, dataset.columns, strict=True)
                if column in roles
            )

    def _strict_pairs(self, settings: NormalizationSettings) -> tuple[CompatibilityConversion, ...]:
        if self._settings.schema.policy is not SchemaPolicy.STRICT:
            return ()
        report = self.mapping()
        if report is None:
            return ()
        explicit = {
            (item.side, item.column)
            for item in settings.overrides
            if item.rules.conversion is not None
        }
        keys = self._settings.key.pairs if self._settings.mode is ComparisonMode.KEY_BASED else ()
        pairs = tuple(
            item.pair
            for item in report.valid
            if (item.compare or item.pair in keys)
            and (
                (Side.SOURCE, item.pair.source) in explicit
                or (Side.TARGET, item.pair.target) in explicit
            )
        )
        if not pairs:
            return ()
        left = self._ingestion.get(Side.SOURCE).dataset
        right = self._ingestion.get(Side.TARGET).dataset
        if left is None or right is None:
            return ()
        ltypes = {item.internal_id: item.kind for item in left.columns}
        rtypes = {item.internal_id: item.kind for item in right.columns}
        left_rules = {
            item.column: item
            for item in self.normalization_rules(
                Side.SOURCE, settings, selected={pair.source for pair in pairs}
            )
        }
        right_rules = {
            item.column: item
            for item in self.normalization_rules(
                Side.TARGET, settings, selected={pair.target for pair in pairs}
            )
        }
        return tuple(
            check
            for pair in pairs
            if (
                check := required_pair(
                    pair,
                    left_rules.get(pair.source),
                    right_rules.get(pair.target),
                    ltypes[pair.source.internal_id],
                    rtypes[pair.target.internal_id],
                )
            )
            is not None
        )

    def _build_plan(
        self, side: Side, deduplication: bool, settings: NormalizationSettings
    ) -> PreparationPlan:
        state = self._ingestion.get(side)
        dataset = state.dataset
        if dataset is None or not state.ready:
            raise ValueError(
                "Ingest the current dataset and apply or discard parsing changes first."
            )
        config = self._settings.duplicates.for_side(side).effective
        purpose: Literal["deduplication", "values"] = "deduplication" if deduplication else "values"
        if deduplication and not config.enabled:
            return PreparationPlan(purpose, PreparationScope(dataset, ()))
        strict = self._strict_pairs(settings)
        left_required = {item.pair.source for item in strict}
        right_required = {item.pair.target for item in strict}
        required = left_required if side is Side.SOURCE else right_required
        selected = set((*config.key, *(item.column for item in config.order))) | required
        rules = self.normalization_rules(
            side, settings, selected=selected if deduplication else None
        )
        additional = None
        if strict:
            other = Side.TARGET if side is Side.SOURCE else Side.SOURCE
            opposite = self._ingestion.get(other)
            if opposite.dataset is None or not opposite.ready:
                raise ValueError("Apply or discard parsing changes for both Strict schema inputs.")
            extra = right_required if side is Side.SOURCE else left_required
            additional = PreparationScope(
                opposite.dataset, self.normalization_rules(other, settings, selected=extra)
            )
        return PreparationPlan(purpose, PreparationScope(dataset, rules), additional, strict)

    def _normalization_plan(self, side: Side, deduplication: bool) -> PreparationPlan:
        with self._selection.locked():
            current = self._build_plan(side, deduplication, self._settings.normalization)
            if self._normalization_draft != self._settings.normalization and (
                self._build_plan(side, deduplication, self._normalization_draft) != current
            ):
                raise ValueError(
                    "Apply or discard applicable normalization changes before previewing."
                )
            return current

    def _plan_signature(self, side: Side, deduplication: bool) -> PreparationPlan | str:
        try:
            return self._build_plan(side, deduplication, self._settings.normalization)
        except ValueError as error:
            return str(error)

    def _install_settings(self, settings: ComparisonSettings) -> None:
        # The lock serializes the effective change and revision invalidation, including ABA edits.
        previous = {
            (side, dedup): self._plan_signature(side, dedup)
            for side in Side
            for dedup in (False, True)
        }
        self._settings = settings
        if self._probe is not None and not self._probe_matches(self._probe.plan):
            self._probe = None
        for (side, dedup), signature in previous.items():
            if self._plan_signature(side, dedup) != signature:
                self.duplicates.normalization_changed(side, deduplication=dedup)

    def set_mode(self, mode: ComparisonMode | str) -> ComparisonSettings:
        selected = ComparisonMode(mode)
        with self._selection.locked():
            self._selection.ensure_editable()
            if selected is not self._settings.mode:
                self._install_settings(
                    replace(self._settings, mode=selected, revision=self._settings.revision + 1)
                )
            return self._settings

    def set_schema(
        self, *, policy: SchemaPolicy | None = None, name_matching: NameMatching | None = None
    ) -> ComparisonSettings:
        with self._selection.locked():
            self._selection.ensure_editable()
            schema = self._settings.schema
            updated = replace(
                schema,
                policy=SchemaPolicy(policy) if policy is not None else schema.policy,
                name_matching=NameMatching(name_matching)
                if name_matching is not None
                else schema.name_matching,
            )
            if updated != schema:
                self._install_settings(
                    replace(
                        self._settings,
                        revision=self._settings.revision + 1,
                        schema=replace(updated, revision=schema.revision + 1),
                    )
                )
            return self._settings

    def mapping(self) -> MappingReport | None:
        with self._selection.locked():
            report = self.schema.current().report
            return assess_mapping(report, self._settings.mapping) if report is not None else None

    def _set_mapping(self, mapping: MappingSettings) -> None:
        if mapping != self._settings.mapping:
            self._install_settings(
                replace(self._settings, mapping=mapping, revision=self._settings.revision + 1)
            )

    def save_mapping(
        self, pair: ColumnPair, *, compare: bool = True, replacing: ColumnPair | None = None
    ) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            report = self.mapping()
            settings = self._settings.mapping
            if (
                report is None
                or pair.source not in report.source
                or pair.target not in report.target
            ):
                raise ValueError("Select columns from both current datasets.")
            if replacing is not None and not any(
                item.pair == replacing for item in settings.mapped
            ):
                raise ValueError(
                    "The mapping being edited has changed. Review the current choices."
                )
            remaining = tuple(item for item in settings.mapped if item.pair != replacing)
            if any(
                item.pair.source == pair.source or item.pair.target == pair.target
                for item in remaining
            ):
                raise ValueError(
                    "One of these columns already has a mapping. Edit or remove that mapping first."
                )
            if (Side.SOURCE, pair.source) in settings.excluded or (
                Side.TARGET,
                pair.target,
            ) in settings.excluded:
                raise ValueError(
                    "Remove the unmatched column exclusion before mapping this column."
                )
            item = MappedColumn(pair, compare)
            if replacing is None:
                mapped = (*remaining, item)
            else:
                mapped = tuple(
                    item if existing.pair == replacing else existing for existing in settings.mapped
                )
            self._set_mapping(replace(settings, mapped=mapped))

    def remove_mapping(self, pair: ColumnPair) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            settings = self._settings.mapping
            mapped = tuple(item for item in settings.mapped if item.pair != pair)
            self._set_mapping(replace(settings, mapped=mapped))

    def exclude_column(self, side: Side, column: ColumnBinding, *, exclude: bool = True) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            settings = self._settings.mapping
            item = (side, column)
            if not exclude:
                self._set_mapping(
                    replace(settings, excluded=tuple(x for x in settings.excluded if x != item))
                )
                return
            if item in settings.excluded:
                return
            report = self.mapping()
            if report is None or item not in report.unmapped:
                raise ValueError("Select an unmatched column from a current dataset.")
            self._set_mapping(replace(settings, excluded=(*settings.excluded, item)))

    def set_keys(self, pairs: tuple[ColumnPair, ...], *, invalid_policy: InvalidKeyPolicy) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            if self._settings.mode is not ComparisonMode.KEY_BASED:
                raise ValueError("Select Key-based mode before editing reconciliation keys.")
            mapping = self.mapping()
            if len(set(pairs)) != len(pairs) or (
                pairs
                and (mapping is None or not set(pairs) <= {item.pair for item in mapping.valid})
            ):
                raise ValueError("Select distinct current mapped pairs for the key.")
            key = KeySettings(pairs, InvalidKeyPolicy(invalid_policy))
            if key != self._settings.key:
                self._install_settings(
                    replace(self._settings, key=key, revision=self._settings.revision + 1)
                )

    def set_deduplication(self, side: Side, config: DeduplicationConfig) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            choices = self.duplicates.choices(side)
            if config.enabled and not choices:
                raise ValueError("Ingest the current dataset before enabling deduplication.")
            validate_config(config, choices)
            current = self._settings.duplicates
            updated = (
                replace(current, source=config)
                if side is Side.SOURCE
                else replace(current, target=config)
            )
            self._set_duplicates(updated)

    def set_preparation_error_policy(self, policy: PreparationErrorPolicy) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            self._set_duplicates(replace(self._settings.duplicates, errors=policy))

    def set_residual_duplicate_policy(self, policy: ResidualDuplicatePolicy) -> None:
        with self._selection.locked():
            self._selection.ensure_editable()
            if self._settings.mode is not ComparisonMode.KEY_BASED:
                raise ValueError("Residual duplicate-key policy applies only in Key-based mode.")
            self._set_duplicates(replace(self._settings.duplicates, residual=policy))

    def _set_duplicates(self, settings: DuplicateSettings) -> None:
        if settings != self._settings.duplicates:
            self.duplicates.settings_changed(self._settings.duplicates, settings)
            self._install_settings(
                replace(self._settings, duplicates=settings, revision=self._settings.revision + 1)
            )

    def _key_compatibility(self) -> tuple[ComparisonCheck, ...]:
        pairs = self._settings.key.pairs
        if self._settings.mode is not ComparisonMode.KEY_BASED or not pairs:
            return ()
        kinds = {side: self._comparison_kinds(side, pairs) for side in Side}
        conversions = {
            side: {rule.column for rule in self.normalization_rules(side) if rule.conversion}
            for side in Side
        }
        checks = []
        for pair in pairs:
            left = type_family(kinds[Side.SOURCE].get(pair.source))
            right = type_family(kinds[Side.TARGET].get(pair.target))
            label = f"{pair.source.label} / {pair.target.label}"
            if left is not None and right is not None and left != right:
                checks.append(
                    ComparisonCheck(
                        CheckStatus.BLOCKED,
                        f"Reconciliation key {label} requires compatible explicit types.",
                    )
                )
            elif (
                left is None
                or right is None
                or left == "datetime"
                or pair.source in conversions[Side.SOURCE]
                or pair.target in conversions[Side.TARGET]
            ):
                checks.append(
                    ComparisonCheck(
                        CheckStatus.PENDING,
                        f"Reconciliation key {label} requires prepared-domain validation.",
                    )
                )
        return tuple(checks)

    def review_execution(self) -> ComparisonAssessment:
        with self._selection.locked():
            assessment = self.assess()
            checks = list(assessment.checks)
            keyless = assessment.basis.settings.mode is ComparisonMode.KEYLESS
            try:
                self._settings.acceptance.validate(keyless=keyless)
            except ValueError as error:
                checks.append(ComparisonCheck(CheckStatus.BLOCKED, str(error)))
            if self._acceptance_draft != self._settings.acceptance:
                checks.append(
                    ComparisonCheck(CheckStatus.BLOCKED, "Apply or discard acceptance edits.")
                )
            if self.schema.current().report is None:
                checks.append(
                    ComparisonCheck(
                        CheckStatus.BLOCKED, "Open Comparison Setup to refresh the current schemas."
                    )
                )
            checks.append(
                ComparisonCheck(CheckStatus.PENDING, "Validate actual prepared operand domains.")
            )
            if self._settings.mode is ComparisonMode.KEY_BASED:
                checks.append(
                    ComparisonCheck(
                        CheckStatus.PENDING, "Validate surviving key values and uniqueness."
                    )
                )
            return replace(assessment, checks=tuple(checks))

    @property
    def execution_active(self) -> bool:
        with self._selection.locked():
            return self._execution is not None or self._selection.edits_protected

    @property
    def execution_state(self) -> ExecutionState | None:
        with self._selection.locked():
            return self._execution_state

    @property
    def evicted_result(self) -> UUID | None:
        with self._selection.locked():
            return self._evicted_result

    def clear_session(self, *, confirmed: bool) -> bool:
        if not confirmed:
            return False
        with self._selection.locked():
            if self.execution_active or self._ingestion.busy or self.exports.active:
                raise ValueError("Wait for the active operation before clearing this session.")
            self.exports.revoke()
            self._result = None
            self._result_bytes = 0
            self._evicted_result = None
            self._execution_state = None
            for side in Side:
                self._selection.remove(side)
            self._settings = ComparisonSettings(revision=self._settings.revision + 1)
            self._normalization_draft = self._settings.normalization
            self._rule_draft = self._settings.rules
            self._acceptance_draft = self._settings.acceptance
            return True

    def _result_is_current(self, plan: ExecutionPlan) -> bool:
        current, prior = self._settings, plan.assessment.basis.settings
        if (
            self._ingestion.get(Side.SOURCE).dataset is not plan.source.original
            or self._ingestion.get(Side.TARGET).dataset is not plan.target.original
            or current.mode != prior.mode
            or current.acceptance != prior.acceptance
            or current.schema.policy != prior.schema.policy
            or current.schema.name_matching != prior.schema.name_matching
            or current.mapping != prior.mapping
            or current.duplicates.errors != prior.duplicates.errors
            or (
                current.mode is ComparisonMode.KEY_BASED
                and (
                    current.key != prior.key
                    or current.duplicates.residual != prior.duplicates.residual
                )
            )
            or any(
                current.duplicates.for_side(side).effective
                != prior.duplicates.for_side(side).effective
                for side in Side
            )
        ):
            return False
        try:
            return (
                self.normalization_rules(Side.SOURCE) == plan.source.normalization
                and self.normalization_rules(Side.TARGET) == plan.target.normalization
                and self.effective_rules() == plan.rules
            )
        except ValueError:
            return False

    def retained_result(self, *, execution_id: UUID | None = None) -> RetainedResult | None:
        with self._selection.locked():
            result = self._result
            if execution_id is not None and (
                result is None or result.plan.attempt_id != execution_id
            ):
                raise ValueError("The requested result is unavailable in this session.")
            if result is None:
                return None
            plan = result.plan
            return RetainedResult(
                plan.attempt_id,
                result.status,
                self._result_is_current(plan),
                result.started_at,
                result.duration_seconds,
                ResultDataset.of(plan.source.original),
                ResultDataset.of(plan.target.original),
                plan.assessment.basis.settings,
                plan.schema,
                plan.rules,
                result.counts,
                result.diagnostics,
                result.summary,
                result.application_version,
                plan.keys,
                plan.source.normalization,
                plan.target.normalization,
            )

    def investigation_intent(
        self, execution_id: UUID, scope: InvestigationScope, column: ColumnPair | None = None
    ) -> InvestigationIntent:
        with self._selection.locked():
            result = self._result
            if result is None or result.plan.attempt_id != execution_id:
                raise ValueError("The requested result is unavailable in this session.")
            mode = result.plan.assessment.basis.settings.mode
            if mode is ComparisonMode.KEYLESS and scope in (
                InvestigationScope.MISMATCH,
                InvestigationScope.ERROR_PAIRS,
                InvestigationScope.COLUMN,
            ):
                raise ValueError("The requested scope is inapplicable in keyless mode.")
            if (
                scope in (InvestigationScope.INVALID_KEYS, InvestigationScope.DUPLICATES)
                and not result.plan.keys
            ):
                raise ValueError("The requested scope requires reconciliation keys.")
            if scope is InvestigationScope.DEDUPLICATION:
                settings = result.plan.assessment.basis.settings.duplicates
                if not (settings.source.enabled or settings.target.enabled):
                    raise ValueError("This execution has no configured deduplication.")
            if scope is InvestigationScope.COLUMN:
                if column is None or column not in {pair for pair, _ in result.plan.rules}:
                    raise ValueError("Select an included column mapping from this execution.")
            elif column is not None:
                raise ValueError("Only a column investigation scope can include a mapping.")
            return InvestigationIntent(execution_id, mode, scope, column)

    def result_evidence(
        self,
        execution_id: UUID,
        kind: EvidenceKind,
        *,
        offset: int = 0,
        limit: int = 25,
    ) -> EvidencePage:
        with self._selection.locked():
            result = self._result
            if result is None or result.plan.attempt_id != execution_id:
                raise ValueError("The requested result is unavailable in this session.")
            return evidence_page(result, kind, offset, limit)

    def _investigation_snapshot(self, execution_id: UUID) -> ReconciliationResult:
        with self._selection.locked():
            result = self._result
            if result is None or result.plan.attempt_id != execution_id:
                raise ValueError("The requested result is unavailable in this session.")
            return result

    @property
    def export_has_unapplied_settings(self) -> bool:
        with self._selection.locked():
            return (
                self._normalization_draft != self._settings.normalization
                or self._rule_draft != self._settings.rules
                or self._acceptance_draft != self._settings.acceptance
                or any(self._ingestion.get(side).has_unapplied_changes for side in Side)
            )

    def _export_snapshot(self, execution_id: UUID) -> tuple[ReconciliationResult, bool, bool]:
        with self._selection.locked():
            result = self._investigation_snapshot(execution_id)
            state = self._execution_state
            return (
                result,
                self._result_is_current(result.plan) and not self.export_has_unapplied_settings,
                state is not None and isinstance(state.status, ExecutionFailure),
            )

    def investigate(
        self, scope: ResultScope, *, offset: int = 0, limit: int = 25
    ) -> InvestigationPage:
        return investigation_page(
            self._investigation_snapshot(scope.execution_id), scope, offset, limit
        )

    def investigate_pairs(
        self, scope: ProjectionScope[PairQuery], *, offset: int = 0, limit: int = 25
    ) -> ProjectionPage[PairQuery, PairRow | CellRow]:
        return pair_projection(
            self._investigation_snapshot(scope.execution_id), scope, offset, limit
        )

    def investigate_originals(
        self, scope: ProjectionScope[OriginalQuery], *, offset: int = 0, limit: int = 25
    ) -> ProjectionPage[OriginalQuery, OriginalRow]:
        return original_projection(
            self._investigation_snapshot(scope.execution_id), scope, offset, limit
        )

    def investigate_diagnostics(
        self, scope: ProjectionScope[DiagnosticQuery], *, offset: int = 0, limit: int = 25
    ) -> DiagnosticPage:
        return diagnostic_projection(
            self._investigation_snapshot(scope.execution_id), scope, offset, limit
        )

    def investigate_duplicates(
        self, scope: ProjectionScope[DuplicateQuery], *, offset: int = 0, limit: int = 25
    ) -> ProjectionPage[DuplicateQuery, DuplicateRow]:
        return duplicate_projection(
            self._investigation_snapshot(scope.execution_id), scope, offset, limit
        )

    def investigate_occurrences(
        self, scope: ProjectionScope[OccurrenceQuery], *, offset: int = 0, limit: int = 25
    ) -> ProjectionPage[OccurrenceQuery, OccurrenceRow]:
        return occurrence_projection(
            self._investigation_snapshot(scope.execution_id), scope, offset, limit
        )

    def inspect_diagnostic(
        self, execution_id: UUID, side: Side, record_id: int, column: ColumnBinding
    ) -> FieldDetail:
        return diagnostic_field(self._investigation_snapshot(execution_id), side, record_id, column)

    def inspect_original(self, execution_id: UUID, side: Side, record_id: int) -> RecordDetail:
        return record_detail(self._investigation_snapshot(execution_id), side, record_id)

    def inspect_value_window(
        self,
        execution_id: UUID,
        side: Side,
        record_id: int,
        column_id: str,
        *,
        prepared_value: bool,
        offset: int,
    ) -> ValueWindow:
        return original_value_window(
            self._investigation_snapshot(execution_id),
            side,
            record_id,
            column_id,
            prepared_value=prepared_value,
            offset=offset,
        )

    def inspect_original_fields(
        self,
        execution_id: UUID,
        side: Side,
        record_id: int,
        fields: RecordFields,
        *,
        offset: int = 0,
        limit: int = 10,
        visible_columns: tuple[ColumnBinding, ...] | None = None,
    ) -> DetailPage[FieldDetail]:
        return record_fields(
            self._investigation_snapshot(execution_id),
            side,
            record_id,
            fields,
            offset,
            limit,
            visible_columns=visible_columns,
        )

    def inspect_pair(self, execution_id: UUID, pair_id: int) -> PairDetail:
        return pair_detail(self._investigation_snapshot(execution_id), pair_id)

    def inspect_pair_cells(
        self,
        execution_id: UUID,
        pair_id: int,
        *,
        offset: int = 0,
        limit: int = 10,
        mismatched_only: bool = False,
        outcomes: tuple[Outcome, ...] = (),
        rule_matches_only: bool = False,
    ) -> DetailPage[RuleResult]:
        return pair_cells(
            self._investigation_snapshot(execution_id),
            pair_id,
            offset,
            limit,
            mismatched_only=mismatched_only,
            outcomes=outcomes,
            rule_matches_only=rule_matches_only,
        )

    def inspect_column(
        self, execution_id: UUID, column: ColumnPair, pair_ids: tuple[int, ...]
    ) -> DetailPage[RuleResult]:
        return column_cells(self._investigation_snapshot(execution_id), column, pair_ids)

    def inspect_signature(
        self, execution_id: UUID, group_id: int, *, offset: int = 0, limit: int = 10
    ) -> DetailPage[tuple[ColumnPair, str]]:
        return signature_fields(self._investigation_snapshot(execution_id), group_id, offset, limit)

    def inspect_signature_window(
        self, execution_id: UUID, group_id: int, column: int, *, offset: int = 0
    ) -> tuple[str, int]:
        return signature_window(
            self._investigation_snapshot(execution_id), group_id, column, offset
        )

    def execute_reconciliation(
        self,
        expected: ValidationBasis,
        on_stage: Callable[[ExecutionStage], None] | None = None,
    ) -> ExecutionState:
        """Admit an explicit application command and publish under the same attempt slot."""
        with ExitStack() as edits:
            with self._selection.locked():
                admission = self.admit_execution(expected)
                plan = admission.plan
                if plan is None:
                    state = ExecutionState(
                        None, ExecutionStage.ADMISSION, admission.failure, admission.diagnostics
                    )
                    if not self.execution_active:
                        self._execution_state = state
                    return state
                edits.enter_context(self._selection.protect_edits())
                self._execution_state = ExecutionState(plan.attempt_id, ExecutionStage.ADMISSION)
                if self._result is not None and (
                    self._result_bytes + plan.estimated_work_bytes > plan.limits.work_bytes
                ):
                    self._evicted_result = self._result.plan.attempt_id
                    self.exports.revoke()
                    self._result = None
                    self._result_bytes = 0
            try:
                attempt = self._run_reconciliation(plan, publish=True, on_stage=on_stage)
                return self._state_for(attempt)
            finally:
                with self._selection.locked():
                    state = self._execution_state
                    if (
                        state is not None
                        and state.attempt_id == plan.attempt_id
                        and state.status is None
                    ):
                        self._execution_state = self._state_for(
                            self._failed_matching(
                                plan,
                                "EXECUTION_INTERRUPTED",
                                "Execution stopped before publication. Retry.",
                                state.stage,
                            )
                        )
                    self.release_execution(plan)

    @staticmethod
    def _state_for(attempt: ReconciliationAttempt) -> ExecutionState:
        status = attempt.result.status if attempt.result is not None else attempt.failure
        return ExecutionState(attempt.attempt_id, attempt.stage, status, attempt.diagnostics)

    def admit_execution(self, expected: ValidationBasis | None = None) -> ExecutionAdmission:
        """Claim this setup's one preparation slot on the current validated versions."""
        with self._selection.locked():
            if self.execution_active:
                return self._reject_execution("EXECUTION_ACTIVE", "Wait for active reconciliation.")
            assessment = self.review_execution()
            if expected is not None and expected != assessment.basis:
                return self._reject_execution(
                    "STALE_SETUP", "Review the current inputs and settings."
                )
            errors = tuple(
                ExecutionDiagnostic(
                    ExecutionStage.ADMISSION,
                    Severity.BLOCKING,
                    "PRELIMINARY_VALIDATION",
                    check.message,
                )
                for check in assessment.checks
                if check.status is CheckStatus.BLOCKED
            )
            if errors:
                return ExecutionAdmission(None, errors, ExecutionFailure.VALIDATION_FAILED)
            schema = self.schema.current().report
            mapping = self.mapping()
            if schema is None or mapping is None:
                return self._reject_execution("SCHEMA_REQUIRED", "Refresh schema comparison first.")
            source = self._ingestion.get(Side.SOURCE).dataset
            target = self._ingestion.get(Side.TARGET).dataset
            if source is None or target is None:
                return self._reject_execution("INPUTS_REQUIRED", "Ingest both inputs first.")
            inputs = tuple(
                ExecutionInput(dataset, excel_epoch(dataset), self.normalization_rules(side))
                for side, dataset in ((Side.SOURCE, source), (Side.TARGET, target))
            )
            work_bytes = 0
            component_cells = 0
            for item in inputs:
                dataset = item.original
                dedup = self._settings.duplicates.for_side(dataset.identity.side)
                work, cells = reconciliation_preparation_cost(
                    dataset, item.normalization, dedup, mode=self._settings.mode
                )
                component_cells += cells
                work_bytes += work
            effective_rules = self.effective_rules()
            if self._settings.mode is not ComparisonMode.KEYLESS:
                # Execution-time rule evidence coexists with temporary exact operands.
                pair_bound = min(source.row_count, target.row_count)
                work_bytes += pair_bound * sum(
                    2048 if rules.rounding else 128
                    for _, rules in effective_rules
                    if rules.rounding
                    or rules.absolute is not None
                    or rules.relative is not None
                    or rules.temporal
                )
            if (
                work_bytes > self._probe_limits.work_bytes
                or component_cells > self._probe_limits.component_cells
            ):
                return self._reject_execution(
                    "EXECUTION_LIMIT",
                    "Preparation exceeds its work budget. Reduce input size or scope.",
                )
            if (
                self.exports.active
                and self._result_bytes + work_bytes > self._probe_limits.work_bytes
            ):
                return self._reject_execution(
                    "EXPORT_PINS_RESULT",
                    "Wait for the active report. Its pinned result and this run exceed the work budget.",
                )
            keys = (
                self._settings.key.pairs if self._settings.mode is ComparisonMode.KEY_BASED else ()
            )
            notices = []
            compared = {item.pair for item in mapping.valid if item.compare} | set(keys)
            if self._settings.schema.policy is SchemaPolicy.FLEXIBLE and (
                mapping.unresolved
                or any(
                    pair in compared and finding in (TypeFinding.DIFFERENT, TypeFinding.MIXED)
                    for pair, finding in mapping.type_findings
                )
            ):
                notices.append(
                    ExecutionDiagnostic(
                        ExecutionStage.ADMISSION,
                        Severity.WARNING,
                        "SCHEMA_DIFFERENCES",
                        "Review unresolved schema differences and the active mappings.",
                    )
                )
            if schema.order_differs:
                notices.append(
                    ExecutionDiagnostic(
                        ExecutionStage.ADMISSION,
                        Severity.INFORMATION,
                        "COLUMN_ORDER",
                        "Input column order differs.",
                    )
                )
            for item in inputs:
                if item.original.row_count == 0:
                    notices.append(
                        ExecutionDiagnostic(
                            ExecutionStage.ADMISSION,
                            Severity.WARNING,
                            "EMPTY_INPUT",
                            "The ingested input contains no records.",
                            item.original.identity.side,
                        )
                    )
            plan = ExecutionPlan(
                uuid4(),
                assessment,
                inputs[0],
                inputs[1],
                schema,
                mapping,
                keys,
                effective_rules,
                self._strict_pairs(self._settings.normalization),
                self._probe_limits,
                tuple(notices),
                work_bytes,
            )
            self._execution = plan
            return ExecutionAdmission(plan, plan.diagnostics)

    @staticmethod
    def _reject_execution(code: str, message: str) -> ExecutionAdmission:
        return ExecutionAdmission(
            None,
            (ExecutionDiagnostic(ExecutionStage.ADMISSION, Severity.BLOCKING, code, message),),
            ExecutionFailure.FAILED
            if code == "EXECUTION_ACTIVE"
            else ExecutionFailure.VALIDATION_FAILED,
        )

    def execution_is_current(self, plan: ExecutionPlan) -> bool:
        with self._selection.locked():
            source = self._ingestion.get(Side.SOURCE)
            target = self._ingestion.get(Side.TARGET)
            return (
                self._execution is plan
                and self._settings == plan.assessment.basis.settings
                and self._normalization_draft == self._settings.normalization
                and self._rule_draft == self._settings.rules
                and self._acceptance_draft == self._settings.acceptance
                and source.ready
                and source.dataset is plan.source.original
                and target.ready
                and target.dataset is plan.target.original
            )

    def release_execution(self, plan: ExecutionPlan) -> None:
        with self._selection.locked():
            if self._execution is plan and not self._execution_running:
                self._execution = None

    @contextmanager
    def _execution_slot(self, plan: ExecutionPlan) -> Iterator[bool]:
        with self._selection.locked():
            claimed = not self._execution_running and self.execution_is_current(plan)
            if claimed:
                self._execution_running = True
            else:
                self.release_execution(plan)
        try:
            yield claimed
        finally:
            if claimed:
                with self._selection.locked():
                    self._execution_running = False
                    self.release_execution(plan)

    def _prepare_admitted(self, plan: ExecutionPlan) -> PreparationResult:
        try:
            return prepare_reconciliation(plan)
        except (NormalizationLimit, ProfileLimitError, MemoryError):
            return self._failed_preparation(
                plan,
                "PREPARATION_LIMIT",
                "Preparation exceeded its resource budget.",
            )
        except Exception:
            return self._failed_preparation(
                plan,
                "PREPARATION_FAILED",
                "Preparation could not finish on the admitted inputs.",
            )

    def prepare_execution(self, plan: ExecutionPlan) -> PreparationResult:
        """Prepare an admitted attempt and discard work invalidated before handoff."""
        with self._execution_slot(plan) as claimed:
            if not claimed:
                return self._failed_preparation(
                    plan,
                    "STALE_OR_ACTIVE_EXECUTION",
                    "Review current setup and admit an idle attempt.",
                    stage=ExecutionStage.ADMISSION,
                )
            result = self._prepare_admitted(plan)
            with self._selection.locked():
                if self.execution_is_current(plan):
                    return result
                return self._failed_preparation(
                    plan,
                    "STALE_EXECUTION",
                    "Inputs or settings changed during preparation.",
                    stage=result.stage,
                )

    def reconcile_execution(self, plan: ExecutionPlan) -> ReconciliationAttempt:
        """Run one admitted headless attempt and return its version-bound result."""
        return self._run_reconciliation(plan)

    def _run_reconciliation(
        self,
        plan: ExecutionPlan,
        *,
        publish: bool = False,
        on_stage: Callable[[ExecutionStage], None] | None = None,
    ) -> ReconciliationAttempt:
        started_at, start_tick = datetime.now(UTC), monotonic()

        def report(stage: ExecutionStage) -> None:
            if publish:
                with self._selection.locked():
                    self._execution_state = ExecutionState(plan.attempt_id, stage)
            if on_stage is not None:
                on_stage(stage)

        with self._execution_slot(plan) as claimed:
            if not claimed:
                return self._failed_matching(
                    plan,
                    "STALE_OR_ACTIVE_EXECUTION",
                    "Review current setup and admit an idle attempt.",
                    ExecutionStage.ADMISSION,
                )
            report(ExecutionStage.PREPARATION)
            prepared = self._prepare_admitted(plan)
            if prepared.failure:
                attempt = ReconciliationAttempt(
                    plan.attempt_id,
                    prepared.stage,
                    prepared.diagnostics,
                    prepared.failure,
                    preparation=prepared,
                )
            else:
                with self._selection.locked():
                    current = self.execution_is_current(plan)
                if current:
                    report(ExecutionStage.MATCHING)
                    attempt = self._match(plan, prepared, started_at, start_tick)
                else:
                    attempt = self._stale_attempt(plan, prepared.stage)

            size = 0
            if publish and attempt.result is not None:
                report(ExecutionStage.PUBLICATION)
                try:
                    size = checked_result_size(attempt.result, plan)
                    if size > plan.limits.work_bytes:
                        attempt = self._failed_matching(
                            plan,
                            "RESULT_LIMIT",
                            "The completed result exceeds retention capacity.",
                            ExecutionStage.PUBLICATION,
                        )
                except Exception:
                    attempt = self._failed_matching(
                        plan,
                        "RESULT_INCOMPLETE",
                        "The result could not be verified. Retry.",
                        ExecutionStage.PUBLICATION,
                    )

            with self._selection.locked():
                if not self.execution_is_current(plan) or attempt.attempt_id != plan.attempt_id:
                    attempt = self._stale_attempt(
                        plan,
                        ExecutionStage.PUBLICATION if publish and attempt.result else attempt.stage,
                    )
                if publish:
                    if attempt.result is not None:
                        self.exports.revoke()
                        self._result, self._result_bytes = attempt.result, size
                        attempt = replace(attempt, stage=ExecutionStage.PUBLICATION)
                    self._execution_state = self._state_for(attempt)
                return attempt

    @staticmethod
    def _match(
        plan: ExecutionPlan,
        prepared: PreparationResult,
        started_at: datetime,
        start_tick: float,
    ) -> ReconciliationAttempt:
        try:
            result = build_result(plan, prepared, started_at, start_tick)
        except (NormalizationLimit, ProfileLimitError, MemoryError):
            return ComparisonSetup._failed_matching(
                plan,
                "MATCHING_LIMIT",
                "Matching exceeded its resource budget.",
                ExecutionStage.MATCHING,
            )
        except Exception:
            return ComparisonSetup._failed_matching(
                plan,
                "MATCHING_FAILED",
                "Matching could not finish on the admitted inputs.",
                ExecutionStage.MATCHING,
            )
        return ReconciliationAttempt(
            plan.attempt_id, ExecutionStage.MATCHING, result.diagnostics, result=result
        )

    @staticmethod
    def _stale_attempt(plan: ExecutionPlan, stage: ExecutionStage) -> ReconciliationAttempt:
        return ComparisonSetup._failed_matching(
            plan,
            "STALE_EXECUTION",
            "Inputs or settings changed during execution.",
            stage,
        )

    @staticmethod
    def _failed_matching(
        plan: ExecutionPlan,
        code: str,
        message: str,
        stage: ExecutionStage,
    ) -> ReconciliationAttempt:
        return ReconciliationAttempt(
            plan.attempt_id,
            stage,
            (ExecutionDiagnostic(stage, Severity.BLOCKING, code, message),),
            ExecutionFailure.FAILED,
        )

    @staticmethod
    def _failed_preparation(
        plan: ExecutionPlan,
        code: str,
        message: str,
        *,
        stage: ExecutionStage = ExecutionStage.PREPARATION,
    ) -> PreparationResult:
        return PreparationResult(
            plan.attempt_id,
            stage,
            (ExecutionDiagnostic(stage, Severity.BLOCKING, code, message),),
            ExecutionFailure.FAILED,
        )

    def assess(self, evidence: ModeValidationEvidence | None = None) -> ComparisonAssessment:
        with self._selection.locked():
            source = self._ingestion.get(Side.SOURCE)
            target = self._ingestion.get(Side.TARGET)
            basis = ValidationBasis(
                self._owner,
                self._settings,
                source.dataset.identity.version if source.dataset is not None else None,
                target.dataset.identity.version if target.dataset is not None else None,
            )
            ready = source.ready and target.ready
            rule_checks = []
            if self._rule_draft != self._settings.rules:
                rule_checks.append(
                    ComparisonCheck(
                        CheckStatus.BLOCKED, "Apply or discard comparison rule changes."
                    )
                )
            if self._normalization_draft != self._settings.normalization:
                rule_checks.append(
                    ComparisonCheck(
                        CheckStatus.BLOCKED,
                        "Apply or discard normalization changes before preparing comparisons.",
                    )
                )
            for side in Side:
                try:
                    rules = self.normalization_rules(side)
                except ValueError as error:
                    rule_checks.append(ComparisonCheck(CheckStatus.BLOCKED, str(error)))
                else:
                    if any(rule.conversion is not None for rule in rules):
                        rule_checks.append(
                            ComparisonCheck(
                                CheckStatus.PENDING,
                                f"{side.value.title()} configured conversions require data validation.",
                            )
                        )
            try:
                required = self._strict_pairs(self._settings.normalization)
            except ValueError as error:
                rule_checks.append(ComparisonCheck(CheckStatus.BLOCKED, str(error)))
            else:
                if required:
                    rule_checks.append(
                        ComparisonCheck(
                            CheckStatus.PENDING,
                            "Required Strict schema conversions must succeed before matching.",
                        )
                    )
            duplicate_checks = []
            for side in Side:
                config = self._settings.duplicates.for_side(side)
                if config.enabled:
                    try:
                        validate_config(config, self.duplicates.choices(side))
                    except ValueError as error:
                        duplicate_checks.append(
                            ComparisonCheck(
                                CheckStatus.BLOCKED, f"{side.value.title()} deduplication. {error}"
                            )
                        )
                    else:
                        duplicate_checks.append(
                            ComparisonCheck(
                                CheckStatus.PENDING,
                                f"{side.value.title()} deduplication requires preparation at execution.",
                            )
                        )
            schema = self.schema.current()
            mapping = self.mapping()
            check = None
            if schema.diagnostic is not None:
                check = ComparisonCheck(CheckStatus.BLOCKED, schema.diagnostic.message)
            if mapping is not None:
                if mapping.unresolved and basis.settings.schema.policy is SchemaPolicy.STRICT:
                    check = ComparisonCheck(
                        CheckStatus.BLOCKED,
                        "Strict schema policy requires resolution of unmatched or ambiguous columns.",
                    )
                else:
                    check = ComparisonCheck(
                        CheckStatus.PASSED,
                        "Initial structural check passed under the selected schema policy.",
                    )
                valid = (
                    not mapping.invalid
                    and not mapping.invalid_exclusions
                    and mapping.ordinary_count > 0
                )
                key_pairs = self._settings.key.pairs
                keys_valid = bool(key_pairs) and set(key_pairs) <= {
                    item.pair for item in mapping.valid
                }
                evidence = (
                    replace(evidence, mappings_valid=valid, keys_valid=keys_valid)
                    if evidence is not None and evidence.basis == basis
                    else ModeValidationEvidence(basis, mappings_valid=valid, keys_valid=keys_valid)
                )
                if keys_valid:
                    try:
                        rule_checks.extend(self._key_compatibility())
                    except ValueError as error:
                        rule_checks.append(ComparisonCheck(CheckStatus.BLOCKED, str(error)))
                try:
                    effective = self.effective_rules()
                except ValueError as error:
                    rule_checks.append(ComparisonCheck(CheckStatus.BLOCKED, str(error)))
                    evidence = replace(evidence, rules_valid=False)
                else:
                    if effective:
                        evidence = replace(
                            evidence,
                            rules_valid=False if evidence.rules_valid is False else True,
                            numeric_tolerance_enabled=any(
                                rule.numeric_tolerance for _, rule in effective
                            )
                            if evidence.numeric_tolerance_enabled is None
                            else evidence.numeric_tolerance_enabled,
                            temporal_tolerance_enabled=any(
                                rule.temporal is not None for _, rule in effective
                            )
                            if evidence.temporal_tolerance_enabled is None
                            else evidence.temporal_tolerance_enabled,
                            nulls_equal=all(rule.nulls_equal for _, rule in effective)
                            if evidence.nulls_equal is None
                            else evidence.nulls_equal,
                        )
        assessment = assess_comparison(
            basis, inputs_ready=ready, evidence=evidence, schema_check=check
        )
        return replace(assessment, checks=(*assessment.checks, *duplicate_checks, *rule_checks))
