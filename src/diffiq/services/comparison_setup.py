"""Session-owned comparison settings and version-bound preliminary assessment."""

from dataclasses import replace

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
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateSettings,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
    validate_config,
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
from diffiq.domain.schema import NameMatching, SchemaPolicy
from diffiq.domain.sources import Side
from diffiq.services.dataset_ingestion import DatasetIngestion
from diffiq.services.dataset_selection import DatasetSelection
from diffiq.services.duplicate_analysis import DuplicateAnalysis, DuplicateLimits
from diffiq.services.key_analysis import KeyAnalysis, KeyLimits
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
    ) -> None:
        self._owner = owner
        self._selection = selection
        self._ingestion = ingestion
        self._settings = ComparisonSettings()
        self.schema = SchemaComparison(
            selection, ingestion, lambda: self._settings.schema, schema_limits
        )
        self.keys = KeyAnalysis(
            owner, selection, ingestion, lambda: self._settings, self.mapping, key_limits
        )
        self.duplicates = DuplicateAnalysis(
            selection, ingestion, duplicate_limits, lambda: self._settings.duplicates
        )

    @property
    def settings(self) -> ComparisonSettings:
        with self._selection.locked():
            return self._settings

    def set_mode(self, mode: ComparisonMode | str) -> ComparisonSettings:
        selected = ComparisonMode(mode)
        with self._selection.locked():
            if selected is not self._settings.mode:
                self._settings = replace(
                    self._settings, mode=selected, revision=self._settings.revision + 1
                )
            return self._settings

    def set_schema(
        self, *, policy: SchemaPolicy | None = None, name_matching: NameMatching | None = None
    ) -> ComparisonSettings:
        with self._selection.locked():
            schema = self._settings.schema
            updated = replace(
                schema,
                policy=SchemaPolicy(policy) if policy is not None else schema.policy,
                name_matching=NameMatching(name_matching)
                if name_matching is not None
                else schema.name_matching,
            )
            if updated != schema:
                self._settings = replace(
                    self._settings,
                    revision=self._settings.revision + 1,
                    schema=replace(updated, revision=schema.revision + 1),
                )
            return self._settings

    def mapping(self) -> MappingReport | None:
        with self._selection.locked():
            report = self.schema.current().report
            return assess_mapping(report, self._settings.mapping) if report is not None else None

    def _set_mapping(self, mapping: MappingSettings) -> None:
        if mapping != self._settings.mapping:
            self._settings = replace(
                self._settings, mapping=mapping, revision=self._settings.revision + 1
            )

    def save_mapping(
        self, pair: ColumnPair, *, compare: bool = True, replacing: ColumnPair | None = None
    ) -> None:
        with self._selection.locked():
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
            settings = self._settings.mapping
            mapped = tuple(item for item in settings.mapped if item.pair != pair)
            self._set_mapping(replace(settings, mapped=mapped))

    def exclude_column(self, side: Side, column: ColumnBinding, *, exclude: bool = True) -> None:
        with self._selection.locked():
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
                self._settings = replace(
                    self._settings, key=key, revision=self._settings.revision + 1
                )

    def set_deduplication(self, side: Side, config: DeduplicationConfig) -> None:
        with self._selection.locked():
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
            self._set_duplicates(replace(self._settings.duplicates, errors=policy))

    def set_residual_duplicate_policy(self, policy: ResidualDuplicatePolicy) -> None:
        with self._selection.locked():
            if self._settings.mode is not ComparisonMode.KEY_BASED:
                raise ValueError("Residual duplicate-key policy applies only in Key-based mode.")
            self._set_duplicates(replace(self._settings.duplicates, residual=policy))

    def _set_duplicates(self, settings: DuplicateSettings) -> None:
        if settings != self._settings.duplicates:
            self.duplicates.settings_changed(self._settings.duplicates, settings)
            self._settings = replace(
                self._settings, duplicates=settings, revision=self._settings.revision + 1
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
        assessment = assess_comparison(
            basis, inputs_ready=ready, evidence=evidence, schema_check=check
        )
        return replace(assessment, checks=(*assessment.checks, *duplicate_checks))
