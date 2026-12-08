"""Deterministic schema observations and schema comparison settings."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from diffiq.domain.dataset import ColumnDescriptor
from diffiq.domain.schema_inference import TypeEvidence


class SchemaPolicy(StrEnum):
    FLEXIBLE = "Flexible"
    STRICT = "Strict"


class NameMatching(StrEnum):
    INSENSITIVE = "Case-insensitive"
    SENSITIVE = "Case-sensitive"


@dataclass(frozen=True, slots=True)
class SchemaSettings:
    policy: SchemaPolicy = SchemaPolicy.FLEXIBLE
    name_matching: NameMatching = NameMatching.INSENSITIVE
    revision: int = 0


@dataclass(frozen=True, slots=True)
class SchemaBasis:
    source_version: UUID
    target_version: UUID
    settings: SchemaSettings


@dataclass(frozen=True, slots=True)
class SchemaColumn:
    descriptor: ColumnDescriptor
    inferred: TypeEvidence


class TypeFinding(StrEnum):
    SAME_INFERRED_KIND = "Same inferred kind"
    DIFFERENT = "Inferred types differ"
    MIXED = "Mixed kind composition unresolved"
    UNAVAILABLE = "Inference unavailable"


@dataclass(frozen=True, slots=True)
class CommonName:
    source: SchemaColumn
    target: SchemaColumn

    @property
    def type_finding(self) -> TypeFinding:
        left, right = self.source.inferred, self.target.inferred
        if left.mixed or right.mixed:
            return TypeFinding.MIXED
        if left.kind is None or right.kind is None:
            return TypeFinding.UNAVAILABLE
        if left.kind is right.kind:
            return TypeFinding.SAME_INFERRED_KIND
        return TypeFinding.DIFFERENT


@dataclass(frozen=True, slots=True)
class AmbiguousName:
    source: tuple[SchemaColumn, ...]
    target: tuple[SchemaColumn, ...]

    @staticmethod
    def issues(columns: tuple[SchemaColumn, ...]) -> tuple[str, ...]:
        counts = Counter(column.descriptor.label for column in columns)
        issues = []
        if any(count > 1 for count in counts.values()):
            issues.append("Exact duplicates")
        if len(counts) > 1:
            issues.append("Case-fold collision")
        return tuple(issues)


@dataclass(frozen=True, slots=True)
class SchemaReport:
    basis: SchemaBasis
    source: tuple[SchemaColumn, ...]
    target: tuple[SchemaColumn, ...]
    common: tuple[CommonName, ...]
    source_only: tuple[SchemaColumn, ...]
    target_only: tuple[SchemaColumn, ...]
    ambiguous: tuple[AmbiguousName, ...]
    order_differs: bool

    @property
    def has_structural_differences(self) -> bool:
        return bool(self.source_only or self.target_only or self.ambiguous)


def _group(
    columns: tuple[SchemaColumn, ...], matching: NameMatching
) -> dict[str, list[SchemaColumn]]:
    groups: dict[str, list[SchemaColumn]] = {}
    for column in columns:
        label = column.descriptor.label
        key = label.casefold() if matching is NameMatching.INSENSITIVE else label
        groups.setdefault(key, []).append(column)
    return groups


def compare_schemas(
    basis: SchemaBasis,
    source_columns: tuple[ColumnDescriptor, ...],
    target_columns: tuple[ColumnDescriptor, ...],
    source_types: Mapping[str, TypeEvidence],
    target_types: Mapping[str, TypeEvidence],
) -> SchemaReport:
    source = tuple(
        SchemaColumn(column, source_types[column.internal_id]) for column in source_columns
    )
    target = tuple(
        SchemaColumn(column, target_types[column.internal_id]) for column in target_columns
    )
    left = _group(source, basis.settings.name_matching)
    right = _group(target, basis.settings.name_matching)
    common = []
    source_only = []
    target_only = []
    ambiguous = []
    for key in dict.fromkeys((*left, *right)):
        lhs, rhs = tuple(left.get(key, ())), tuple(right.get(key, ()))
        if len(lhs) > 1 or len(rhs) > 1:
            ambiguous.append(AmbiguousName(lhs, rhs))
        elif lhs and rhs:
            common.append(CommonName(lhs[0], rhs[0]))
        elif lhs:
            source_only.append(lhs[0])
        else:
            target_only.append(rhs[0])
    target_positions = [candidate.target.descriptor.position for candidate in common]
    return SchemaReport(
        basis,
        source,
        target,
        tuple(common),
        tuple(source_only),
        tuple(target_only),
        tuple(ambiguous),
        target_positions != sorted(target_positions),
    )
