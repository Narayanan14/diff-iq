"""Business-facing tabular layouts for Excel and CSV."""

from collections.abc import Iterator
from dataclasses import fields, is_dataclass
from typing import Any

from pydantic import BaseModel

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_operands import Domain
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.normalization_prepare import CellState
from diffiq.domain.result_metrics import Metric, RecordMetrics
from diffiq.infrastructure.reports.encoding import original_value
from diffiq.services.export_projection import (
    Contributor,
    FieldValue,
    GroupEntry,
    ReportCell,
    ReportDiagnostic,
    ReportOriginal,
    ReportPair,
)
from diffiq.services.export_service import ReportInput
from diffiq.services.export_settings import RecordLayout, ReportFormat, ReportSection, Values

type Row = dict[str, object]

LOCATIONS = ("record", "line_start", "line_end", "worksheet_row", "cell")
REFERENCE = (
    "Dataset Version",
    "Side",
    "Filename",
    "Worksheet",
    "Record ID",
    "Ingested Row",
    "Working Row",
    "Record",
    "Line Start",
    "Line End",
    "Worksheet Row",
    "Cell",
    "Primary Outcome",
    "Disposition",
    "Pair ID",
    "Group ID",
)
METRIC_HEADERS = ("Field", "Value", "Status", "Reason", "Numerator", "Denominator", "Exact")


def title(name: str) -> str:
    return name.replace("_", " ").title()


def flatten(value: Any, path: str = "") -> Iterator[Row]:
    """Expose aggregate fields individually, preserving metric and nested array boundaries."""
    if isinstance(value, Metric):
        yield dict(
            zip(
                METRIC_HEADERS,
                (
                    path,
                    value,
                    value.state,
                    value.reason,
                    value.numerator,
                    value.denominator,
                    value.value,
                ),
                strict=True,
            )
        )
        return
    if is_dataclass(value) and not isinstance(value, type):
        for field in fields(value):
            yield from flatten(getattr(value, field.name), f"{path}.{field.name}".strip("."))
        if isinstance(value, RecordMetrics):
            yield from flatten(value.overall_unmatched_rate, "overall_unmatched_rate")
    elif isinstance(value, BaseModel):
        yield from flatten(value.model_dump(mode="python"), path)
    elif isinstance(value, dict) and value:
        for key, item in value.items():
            yield from flatten(item, f"{path}.{key}".strip("."))
    elif isinstance(value, (list, tuple, frozenset)) and value:
        for index, item in enumerate(sorted(value) if isinstance(value, frozenset) else value, 1):
            yield from flatten(item, f"{path}[{index}]")
    else:
        yield {"Field": path, "Value": value}


def shown(values: Values) -> tuple[str, ...]:
    return {
        Values.ORIGINAL: ("Original",),
        Values.PREPARED: ("Prepared",),
        Values.BOTH: ("Original", "Prepared"),
    }[values]


def field_values(field: FieldValue, values: Values) -> tuple[object, ...]:
    prepared: object = None
    if field.prepared is not None:
        semantic = field.prepared
        prepared = semantic.value
        if semantic.domain not in (Domain.NUMBER, Domain.BOOLEAN, Domain.TEXT):
            prepared = {
                "$type": semantic.domain.value,
                "value": field.prepared_text,
                "exact": semantic.value,
            }
    return {
        Values.ORIGINAL: (original_value(field.original),),
        Values.PREPARED: (prepared,),
        Values.BOTH: (original_value(field.original), prepared),
    }[values]


def loc_values(location: Any) -> tuple[object, ...]:
    return tuple(getattr(location, name) for name in LOCATIONS)


def ref_values(row: ReportOriginal) -> tuple[object, ...]:
    ref = row.reference
    return (
        ref.dataset_version,
        ref.side,
        ref.filename,
        ref.worksheet,
        ref.record_id,
        ref.ingested_row,
        row.working_row,
        *loc_values(ref.location),
        row.outcome,
        row.disposition,
        row.pair_id,
        row.group_id,
    )


class DetailTable:
    def __init__(self, report: ReportInput, section: ReportSection, *, grouped: bool) -> None:
        settings = report.preview.metadata.settings
        self.keys = report.preview.keys
        self.values = settings.values
        self.section = section
        self.grouped = grouped
        self.paired = section in (ReportSection.RECORDS, ReportSection.MISMATCHES)
        self.cell = section in (
            ReportSection.CELLS,
            ReportSection.ERROR_PAIR_CELLS,
            ReportSection.EVALUATED_CELLS,
        ) or (section is ReportSection.RULE_MATCHES and not grouped)
        self.summary = not (
            section is ReportSection.RECORDS
            and settings.format is ReportFormat.EXCEL
            and settings.layout is RecordLayout.SIDE_BY_SIDE
        )
        self.wide = not (
            section is ReportSection.RECORDS
            and settings.format is ReportFormat.EXCEL
            and settings.layout is RecordLayout.SUMMARY
        )
        source, target = report.preview.columns
        self.columns: tuple[tuple[str, ColumnBinding], ...] = ()
        if self.paired and self.wide:
            for mapping in report.preview.mappings:
                if mapping.source in source:
                    self.columns += (("Source", mapping.source),)
                if mapping.target in target:
                    self.columns += (("Target", mapping.target),)
        elif not self.paired and not self.cell and section is not ReportSection.ERRORS:
            self.columns = tuple(
                (side, binding)
                for side, bindings in (("Source", source), ("Target", target))
                if (section is not ReportSection.SOURCE_ONLY or side == "Source")
                and (section is not ReportSection.TARGET_ONLY or side == "Target")
                for binding in bindings
            )
        self.key_columns = tuple(
            f"{side} Key {index} {binding.label} ({representation})"
            for index, pair in enumerate(self.keys, 1)
            for side, binding in (("Source", pair.source), ("Target", pair.target))
            for representation in shown(Values.BOTH)
        )
        self.position_columns = (
            ("Source Position", "Target Position")
            if (self.cell or self.paired)
            and report.preview.metadata.comparison_mode is ComparisonMode.ROW_POSITION
            else ()
        )
        self.business_columns = tuple(
            f"{side} {binding.label} [{binding.position}] ({representation})"
            for side, binding in self.columns
            for representation in shown(self.values)
        )
        self.summary_columns = ("Mismatch Count", "Mismatch Columns", "Error Cells")
        trace = (
            tuple(f"{side} {name}" for side in ("Source", "Target") for name in REFERENCE)
            if self.paired or self.cell
            else REFERENCE
        )
        self.cell_values = tuple(
            f"{side} Value" + (f" ({representation})" if self.values is Values.BOTH else "")
            for side in ("Source", "Target")
            for representation in shown(self.values)
        )
        ident = ("Execution ID",)
        keys = self.key_columns + self.position_columns
        if self.cell:
            self.headers = (
                "Column Name",
                *keys,
                *self.cell_values,
                "Outcome",
                *ident,
                "Column Mapping",
                "Pair Outcome",
                "Pairing Basis",
                "Source State",
                "Target State",
                "Source Reason",
                "Target Reason",
                "Source Normalization",
                "Target Normalization",
                "Comparison Rules",
                "Rule Facts",
                "Signed Difference",
                "Relative Percent",
                "Difference Unit",
                "Source Cell Location",
                "Target Cell Location",
                *trace,
            )
        elif self.paired:
            self.headers = (
                *keys,
                "Outcome",
                *(self.summary_columns if self.summary else ()),
                *self.business_columns,
                "Pairing Basis",
                *ident,
                "Value Evidence",
                *trace,
            )
        else:
            self.headers = (
                *(
                    (
                        "Entry Kind",
                        "Report Group ID",
                        "Group Statistics",
                        "Signature",
                        "Contributors Available",
                        "Contributors Filtered",
                        "Contributors Selected",
                        "Contributors Excluded",
                    )
                    if grouped
                    else ()
                ),
                *self.key_columns,
                "Outcome",
                *ident,
                *self.business_columns,
                "Value Evidence",
                "Deduplication Audit",
                "Key Issues",
                *trace,
                *(
                    (
                        "Column Name",
                        "Column",
                        *shown(self.values),
                        "State",
                        "Reason",
                        "Normalization",
                        "Expected Type",
                        "Cell Location",
                        "Primary Roles",
                    )
                    if section is ReportSection.ERRORS
                    else ()
                ),
            )

    def _key_values(self, *originals: ReportOriginal) -> Row:
        keys = {}
        for row in originals:
            side = row.reference.side.value.title()
            for index, field in enumerate(row.keys, 1):
                for name, value in zip(
                    shown(Values.BOTH), field_values(field, Values.BOTH), strict=True
                ):
                    keys[f"{side} Key {index} {field.column.label} ({name})"] = value
        if self.position_columns:
            keys.update(
                zip(self.position_columns, (row.working_row for row in originals), strict=True)
            )
        return keys

    def _wide_values(self, result: Row, *originals: ReportOriginal) -> None:
        fields_by_binding = {field.column: field for row in originals for field in row.values}
        evidence = []
        for side, binding in self.columns:
            field = fields_by_binding.get(binding)
            if field is None:
                continue
            for name, value in zip(
                shown(self.values), field_values(field, self.values), strict=True
            ):
                result[f"{side} {binding.label} [{binding.position}] ({name})"] = value
            if field.state not in (CellState.ORIGINAL, CellState.ORIGINAL_NULL):
                evidence.append((side, binding.position, field.state, field.reason))
        if evidence:
            result["Value Evidence"] = evidence

    def row(
        self, item: object, report: ReportInput, groups: dict[int, tuple[int, int, int]]
    ) -> Row:
        result: Row = {"Execution ID": report.preview.metadata.execution_id}
        if isinstance(item, GroupEntry):
            available, filtered, selected = groups.get(item.group_id, (0, 0, 0))
            result.update(
                zip(
                    self.headers[:8],
                    (
                        "Group",
                        item.group_id,
                        item.summary,
                        item.signature,
                        available,
                        filtered,
                        selected,
                        filtered - selected,
                    ),
                    strict=True,
                )
            )
            return result
        if isinstance(item, (ReportPair, ReportCell)):
            pair = item.pair if isinstance(item, ReportCell) else item
            result.update(self._key_values(pair.source, pair.target))
            result["Pairing Basis"] = pair.basis
            for side, pair_original in (("Source", pair.source), ("Target", pair.target)):
                result.update(
                    (f"{side} {key}", value)
                    for key, value in zip(REFERENCE, ref_values(pair_original), strict=True)
                )
            if isinstance(item, ReportCell):
                source, target = item.source, item.target
                column = source.column.label
                if target.column.label != column:
                    column += " → " + target.column.label
                result.update(
                    zip(
                        self.cell_values,
                        (
                            *field_values(source, self.values),
                            *field_values(target, self.values),
                        ),
                        strict=True,
                    )
                )
                result.update(
                    {
                        "Column Name": column,
                        "Outcome": item.outcome,
                        "Column Mapping": (source.column, target.column),
                        "Pair Outcome": pair.outcome,
                        "Source State": source.state,
                        "Target State": target.state,
                        "Source Reason": source.reason,
                        "Target Reason": target.reason,
                        "Source Normalization": source.normalization,
                        "Target Normalization": target.normalization,
                        "Comparison Rules": item.rules,
                        "Rule Facts": item.facts,
                        "Signed Difference": item.signed_difference,
                        "Relative Percent": item.relative_percent,
                        "Difference Unit": item.difference_unit,
                        "Source Cell Location": item.source_location,
                        "Target Cell Location": item.target_location,
                    }
                )
                return result
            result["Outcome"] = pair.outcome
            if self.summary:
                result.update(
                    zip(
                        self.summary_columns,
                        (
                            len(pair.mismatch_columns),
                            pair.mismatch_columns or None,
                            pair.error_cells,
                        ),
                        strict=True,
                    )
                )
            if self.wide:
                self._wide_values(result, pair.source, pair.target)
            return result
        if isinstance(item, Contributor):
            result.update({"Entry Kind": "Contributor", "Report Group ID": item.group_id})
        original = item.original if isinstance(item, (Contributor, ReportDiagnostic)) else item
        if not isinstance(original, ReportOriginal):
            raise TypeError("Unexpected report detail.")
        result.update(self._key_values(original))
        self._wide_values(result, original)
        result.update(zip(REFERENCE, ref_values(original), strict=True))
        result.update(
            {
                "Outcome": original.outcome,
                "Deduplication Audit": original.audit,
                "Key Issues": original.key_issues or None,
            }
        )
        if isinstance(item, ReportDiagnostic):
            result.update(
                zip(shown(self.values), field_values(item.value, self.values), strict=True)
            )
            result.update(
                {
                    "Column Name": item.value.column.label,
                    "Column": item.value.column,
                    "State": item.value.state,
                    "Reason": item.value.reason,
                    "Normalization": item.value.normalization,
                    "Expected Type": item.expected_type,
                    "Cell Location": item.location,
                    "Primary Roles": item.primary_roles,
                }
            )
        return result
