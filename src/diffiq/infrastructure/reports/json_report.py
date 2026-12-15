"""Incremental, versioned JSON reports over the authorized projection."""

import json
import math
from collections.abc import Iterator

from diffiq.infrastructure.reports.encoding import (
    MIB,
    coverage,
    dump,
    identity,
    invalid,
    reserve,
    rows,
)
from diffiq.services.export_projection import GroupEntry, ReportPreview
from diffiq.services.export_service import Artifact, ArtifactSink, ReportInput, WriterEstimate
from diffiq.services.export_settings import JsonOptions, ReportFormat, ReportSection

SERIALIZATION = {
    "encoding": "UTF-8",
    "exact_types": "$type/value",
    "rational": "numerator and denominator as decimal strings",
    "metric_rates": "numeric percentage with an exact rational",
}


def _section_rows(report: ReportInput, section: ReportSection) -> Iterator[object]:
    preview = next(item for item in report.preview.sections if item.section is section)
    group_counts = {
        group: (available, filtered, selected)
        for group, available, filtered, selected in preview.group_counts
    }
    for row in rows(report, section):
        if isinstance(row, GroupEntry):
            available, filtered, selected = group_counts.get(row.group_id, (0, 0, 0))
            yield {
                "group": row,
                "contributor_coverage": {
                    "available": available,
                    "filtered": filtered,
                    "selected": selected,
                    "excluded": filtered - selected,
                },
            }
        else:
            yield row


def _metadata(report: ReportInput) -> dict[str, object]:
    return {
        "schema_version": 1,
        "report": identity(report),
        "execution": report.preview.metadata,
        "coverage": [coverage(item) for item in report.preview.sections],
        "serialization": SERIALIZATION,
    }


class JsonReportWriter:
    format = ReportFormat.JSON

    def estimate(self, preview: ReportPreview) -> WriterEstimate:
        return reserve(1, working=40 * MIB)

    def write(
        self, report: ReportInput, sink: ArtifactSink
    ) -> tuple[tuple[ReportSection, int, int], ...]:
        options = report.preview.metadata.settings.options
        pretty = options.pretty if isinstance(options, JsonOptions) else True
        counts = []
        with sink.file(report.filename) as emit:

            def out(value: str) -> None:
                try:
                    for offset in range(0, len(value), 16384):
                        emit(value[offset : offset + 16384].encode("utf-8"))
                except UnicodeError:
                    raise invalid() from None

            def obj(value: object) -> None:
                out(dump(value))

            def array(entries: Iterator[object]) -> int:
                out("[")
                count = 0
                for count, entry in enumerate(entries, 1):
                    if count > 1:
                        out(",")
                    if pretty:
                        out("\n        ")
                    obj(entry)
                if count and pretty:
                    out("\n      ")
                out("]")
                return count

            out("{")
            for key, value in _metadata(report).items():
                if pretty:
                    out("\n  ")
                obj(key)
                out(": " if pretty else ":")
                obj(value)
                out(",")
            out('\n  "sections": {' if pretty else '"sections":{')
            for index, item in enumerate(report.preview.sections):
                if index:
                    out(",")
                if pretty:
                    out("\n    ")
                obj(item.section)
                out(': {"entries": ' if pretty else ':{"entries":')
                written = array(_section_rows(report, item.section))
                members = 0
                if item.contributors is not None:
                    out(', "contributors": ' if pretty else ',"contributors":')
                    members = array(rows(report, item.section, contributors=True))
                out("}")
                counts.append((item.section, written, members))
            out("\n  }\n}\n" if pretty else "}}")
        return tuple(counts)

    def validate(self, report: ReportInput, artifacts: tuple[tuple[Artifact, bytes], ...]) -> None:
        # Decode one entry at a time. Validation retains a bounded text buffer,
        # rather than building an object tree for the entire report.
        if len(artifacts) != 1 or artifacts[0][0].name != report.filename:
            raise invalid()
        document = artifacts[0][1].decode("utf-8")
        position = 0

        def object_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
            result = dict(pairs)
            if len(result) != len(pairs):
                raise invalid()
            return result

        def reject_constant(_value: str) -> None:
            raise invalid()

        def parse_float(text: str) -> float:
            number = float(text)
            if not math.isfinite(number):
                raise invalid()
            return number

        decoder = json.JSONDecoder(
            object_pairs_hook=object_pairs, parse_constant=reject_constant, parse_float=parse_float
        )

        def skip() -> None:
            nonlocal position
            while position < len(document) and document[position] in " \t\r\n":
                position += 1

        def token(expected: str) -> None:
            nonlocal position
            skip()
            if not document.startswith(expected, position):
                raise invalid()
            position += len(expected)

        def value() -> object:
            nonlocal position
            skip()
            item, position = decoder.raw_decode(document, position)
            return item

        def member(key: str) -> None:
            if value() != key:
                raise invalid()
            token(":")

        def array(count: int) -> None:
            token("[")
            for index in range(count):
                report.checkpoint()
                if index:
                    token(",")
                if value() is None:
                    raise invalid()
            token("]")

        try:
            token("{")
            for key, expected in _metadata(report).items():
                member(key)
                if value() != json.loads(dump(expected)):
                    raise invalid()
                token(",")
            member("sections")
            token("{")
            for index, part in enumerate(report.preview.sections):
                if index:
                    token(",")
                member(part.section.value)
                token("{")
                member("entries")
                array(part.entries.selected)
                if part.contributors is not None:
                    token(",")
                    member("contributors")
                    array(part.contributors.selected)
                token("}")
            token("}")
            token("}")
            skip()
            if position != len(document):
                raise invalid()
        except (ValueError, RecursionError) as exc:
            if isinstance(exc, type(invalid())):
                raise
            raise invalid() from None
