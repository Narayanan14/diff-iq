"""Version-bound one-to-one column choices and structural resolution."""

from collections import Counter
from dataclasses import dataclass, field
from uuid import UUID

from diffiq.domain.schema import CommonName, SchemaColumn, SchemaReport, TypeFinding
from diffiq.domain.sources import Side


@dataclass(frozen=True, slots=True)
class ColumnBinding:
    version: UUID
    internal_id: str
    label: str = field(compare=False)
    position: int = field(compare=False)


@dataclass(frozen=True, slots=True)
class ColumnPair:
    source: ColumnBinding
    target: ColumnBinding


@dataclass(frozen=True, slots=True)
class MappedColumn:
    pair: ColumnPair
    compare: bool = True


@dataclass(frozen=True, slots=True)
class MappingSettings:
    mapped: tuple[MappedColumn, ...] = ()
    excluded: tuple[tuple[Side, ColumnBinding], ...] = ()


@dataclass(frozen=True, slots=True)
class MappingReport:
    source: tuple[ColumnBinding, ...]
    target: tuple[ColumnBinding, ...]
    suggestions: tuple[ColumnPair, ...]
    valid: tuple[MappedColumn, ...]
    invalid: tuple[MappedColumn, ...]
    exclusions: tuple[tuple[Side, ColumnBinding], ...]
    invalid_exclusions: tuple[tuple[Side, ColumnBinding], ...]
    unmapped: tuple[tuple[Side, ColumnBinding], ...]
    unresolved: tuple[tuple[Side, ColumnBinding], ...]
    type_findings: tuple[tuple[ColumnPair, TypeFinding], ...]

    @property
    def ordinary_count(self) -> int:
        return sum(item.compare for item in self.valid)


def _bindings(
    version: UUID, columns: tuple[SchemaColumn, ...]
) -> dict[ColumnBinding, SchemaColumn]:
    return {
        ColumnBinding(
            version, item.descriptor.internal_id, item.descriptor.label, item.descriptor.position
        ): item
        for item in columns
    }


def assess_mapping(schema: SchemaReport, settings: MappingSettings) -> MappingReport:
    left = _bindings(schema.basis.source_version, schema.source)
    right = _bindings(schema.basis.target_version, schema.target)
    source_by_id = {binding.internal_id: binding for binding in left}
    target_by_id = {binding.internal_id: binding for binding in right}
    suggestions = tuple(
        ColumnPair(
            source_by_id[item.source.descriptor.internal_id],
            target_by_id[item.target.descriptor.internal_id],
        )
        for item in schema.common
    )
    source_counts = Counter(item.pair.source for item in settings.mapped)
    target_counts = Counter(item.pair.target for item in settings.mapped)
    valid = []
    invalid = []
    for item in settings.mapped:
        pair = item.pair
        if (
            pair.source in left
            and pair.target in right
            and source_counts[pair.source] == target_counts[pair.target] == 1
        ):
            valid.append(item)
        else:
            invalid.append(item)
    paired = {
        (side, endpoint)
        for item in valid
        for side, endpoint in ((Side.SOURCE, item.pair.source), (Side.TARGET, item.pair.target))
    }
    all_columns = (
        *((Side.SOURCE, binding) for binding in left),
        *((Side.TARGET, binding) for binding in right),
    )
    all_set = set(all_columns)
    exclusions = tuple(item for item in settings.excluded if item in all_set and item not in paired)
    invalid_exclusions = tuple(item for item in settings.excluded if item not in exclusions)
    uncovered = set(all_columns) - paired - set(exclusions)
    unresolved = uncovered.copy()
    # Unselected, unambiguous columns with a common name are structurally aligned.
    for pair in suggestions:
        endpoints = {(Side.SOURCE, pair.source), (Side.TARGET, pair.target)}
        if endpoints <= uncovered:
            unresolved.difference_update(endpoints)
    return MappingReport(
        tuple(left),
        tuple(right),
        suggestions,
        tuple(valid),
        tuple(invalid),
        exclusions,
        invalid_exclusions,
        tuple(item for item in all_columns if item in uncovered),
        tuple(item for item in all_columns if item in unresolved),
        tuple(
            (item.pair, CommonName(left[item.pair.source], right[item.pair.target]).type_finding)
            for item in valid
        ),
    )
