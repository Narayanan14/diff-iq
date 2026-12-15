"""R14-AC-003–005 and R14-AC-012–017 common foundation checks."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from uuid import uuid4

import pytest
from test_investigation_projections import publish
from test_paired_matching import decimal_columns, rule_settings
from test_reconciliation_preparation import csv_pair

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_rules import ComparisonRules, Rounding
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.result_metrics import MetricState
from diffiq.domain.sources import Side
from diffiq.services.export_projection import Contributor, Coverage, ReportCell, ReportOriginal
from diffiq.services.export_service import (
    ExportFailure,
    ExportRejected,
    ExportStage,
    WriterEstimate,
)
from diffiq.services.export_settings import (
    CsvOptions,
    ExportIntent,
    ExportSettings,
    ReportFormat,
    ReportSection,
    ReportType,
    Values,
    applicable_sections,
    preset,
)
from diffiq.services.investigation_pairs import PairQuery, PairView
from diffiq.services.investigation_queries import SortBy

S = ReportSection


def settings(*sections, format=ReportFormat.JSON, **kwargs):
    return ExportSettings(ReportType.CUSTOM, format, frozenset((S.EXECUTION, *sections)), **kwargs)


class TestWriter:
    __test__ = False
    format = ReportFormat.JSON

    def __init__(self, callback=lambda: None, *, block=b"synthetic", valid=True, estimate=100):
        self.callback = callback
        self.block = block
        self.valid = valid
        self.expected = estimate
        self.data = {}

    def estimate(self, preview):
        return WriterEstimate(256, self.expected, self.expected, 1)

    def write(self, report, sink):
        self.callback()
        counts = []
        for item in report.preview.sections:
            section = item.section
            rows = tuple(row for batch in report.batches(section, batch_size=3) for row in batch)
            members = tuple(
                row for batch in report.batches(section, contributors=True) for row in batch
            )
            self.data[section] = (rows, members)
            counts.append((section, len(rows), len(members)))
        with sink.file(report.filename) as write:
            write(self.block)
        return tuple(counts)

    def validate(self, report, artifacts):
        if not self.valid:
            raise ValueError("Private synthetic validation failure.")
        assert artifacts[0][1] == self.block


def test_presets_types_formats_and_limits():
    keyed = applicable_sections(ComparisonMode.KEY_BASED, deduplication=True)
    keyless = applicable_sections(ComparisonMode.KEYLESS, deduplication=False)
    row_position = applicable_sections(ComparisonMode.ROW_POSITION, deduplication=True)
    assert S.CELLS in keyed and S.CELLS not in keyless
    assert S.INVALID_KEYS not in row_position and S.DEDUPLICATION not in keyless
    assert S.GROUPS in keyless and S.GROUPS not in keyed
    for format in ReportFormat:
        summary = ExportSettings(ReportType.SUMMARY, format, preset(ReportType.SUMMARY, keyed))
        assert summary.validate(keyed) is ReportType.SUMMARY
    for kind in (ReportType.DETAILED, ReportType.DISCREPANCY):
        options = ExportSettings(kind, ReportFormat.EXCEL, preset(kind, keyed))
        assert options.validate(keyed) is kind
        assert options.limit() == 10_000
        assert replace(options, full=True).limit() is None
        assert replace(options, values=Values.BOTH, detail_limit=10).validate(keyed) is kind
        assert (
            replace(options, sections=options.sections - {S.CELLS}).validate(keyed)
            is ReportType.CUSTOM
        )
        with pytest.raises(ValueError, match="PDF"):
            replace(options, format=ReportFormat.PDF).validate(keyed)
    assert settings(format=ReportFormat.CSV, options=CsvOptions()).limit() is None
    assert settings(format=ReportFormat.HTML).limit() == 100
    for request in (
        settings(format=ReportFormat.HTML, full=True),
        settings(format=ReportFormat.HTML, detail_limit=101),
        settings(filename="../bad.json"),
        settings(options=CsvOptions()),
        replace(settings(), sections=frozenset()),
    ):
        with pytest.raises(ValueError):
            request.validate(keyed)
    assert Coverage(0, 0, 0, 1).percentage.state is MetricState.UNDEFINED


def test_filtering_precedes_limits_and_retains_exact_scope():
    setup = csv_pair(
        ("id,name\n" + "".join(f"{i},original-{i}\n" for i in range(150))).encode(),
        ("id,name\n" + "".join(f"{i},changed-{i}\n" for i in range(150))).encode(),
    )
    setup.set_mode(ComparisonMode.ROW_POSITION)
    published = publish(setup)
    query = PairQuery(PairView.RECORDS, search="changed-14", sort=SortBy.REFERENCE, descending=True)
    # R13 search searches keys and references. Use the explicit retained source ref in the query.
    query = replace(query, search="", source_record=146)
    intent = ExportIntent.from_investigation(
        published.execution_id, ReportFormat.JSON, S.MISMATCHES, query, Values.BOTH
    )
    preview = setup.exports.preview(intent)
    coverage = next(
        section.entries for section in preview.sections if section.section is S.MISMATCHES
    )
    assert (coverage.available, coverage.filtered, coverage.selected) == (150, 1, 1)
    writer = TestWriter()
    assert setup.exports.generate(intent, writer, expected=preview).stage is ExportStage.READY
    (pair,) = writer.data[S.MISMATCHES][0]
    assert pair.source.reference.record_id == 146
    complete = ExportIntent(
        published.execution_id, settings(S.CELLS, detail_limit=2, values=Values.BOTH)
    )
    writer = TestWriter()
    outcome = setup.exports.generate(complete, writer)
    assert outcome.stage is ExportStage.READY, outcome
    cells, _ = writer.data[S.CELLS]
    assert [row.pair.source.reference.record_id for row in cells] == [2, 3]
    assert setup.retained_result().summary is published.summary
    assert outcome.bundle.preview.metadata.verdict == published.summary.acceptance.verdict.value


def test_typed_rule_facts_and_lossless_original_values():
    setup = csv_pair(
        b"id,amount,note\n1,10.005," + b"A" * 310 + b"\n2,20.1234567890123456789,x\n",
        b"id,amount,note\n1,10.004," + b"A" * 310 + b"\n2,20.1234567890123456789,y\n",
    )
    amount = setup.mapping().suggestions[1]
    setup.set_mode(ComparisonMode.ROW_POSITION)
    decimal_columns(setup, (amount,))
    rule_settings(setup, ComparisonRules(rounding=Rounding(scale=2), absolute=Decimal("0.01")))
    published = publish(setup)
    request = ExportIntent(
        published.execution_id, settings(S.RULE_MATCHES, S.TRACEABILITY, values=Values.BOTH)
    )
    writer = TestWriter()
    outcome = setup.exports.generate(request, writer)
    assert outcome.stage is ExportStage.READY, outcome
    (cell,) = writer.data[S.RULE_MATCHES][0]
    assert isinstance(cell, ReportCell)
    assert cell.source.prepared.value == Fraction("10.005")
    assert cell.signed_difference == Fraction("-0.001")
    assert cell.facts.checks == (("Absolute tolerance", True),)
    evidence = setup.inspect_column(published.execution_id, amount, (cell.pair.pair_id,)).items[0]
    assert cell.outcome is evidence.outcome
    assert cell.facts.rounded == evidence.rounded
    originals, _ = writer.data[S.TRACEABILITY]
    assert isinstance(originals[0], ReportOriginal)
    assert originals[0].values[2].original.value == "A" * 310
    assert originals[1].values[1].original.value == "20.1234567890123456789"


def test_keyless_contributors_are_selected_independently():
    setup = csv_pair(b"value\nx\nx\nx\nx\n", b"value\nx\nx\n")
    setup.set_mode(ComparisonMode.KEYLESS)
    result = publish(setup)
    request = ExportIntent(result.execution_id, settings(S.GROUPS, detail_limit=2))
    writer = TestWriter()
    outcome = setup.exports.generate(request, writer)
    assert outcome.stage is ExportStage.READY, outcome
    detail = next(s for s in outcome.bundle.preview.sections if s.section is S.GROUPS)
    assert detail.entries == Coverage(1, 1, 1, 2)
    assert detail.contributors == Coverage(6, 6, 2, 2)
    assert detail.group_counts == ((0, 6, 6, 2),)
    groups, members = writer.data[S.GROUPS]
    assert groups[0].signature == ("text:x",)
    assert all(isinstance(member, Contributor) for member in members)
    assert all(member.original.reference.side is Side.SOURCE for member in members)
    assert all(member.original.outcome is RecordOutcome.EXACT for member in members)
    assert all(member.original.pair_id is None and member.original.keys == () for member in members)


def test_publication_isolation_failure_and_replacement():
    setup = csv_pair(b"id,v\n1,a\n", b"id,v\n1,b\n")
    other = csv_pair(b"id,v\n1,c\n", b"id,v\n1,d\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    other.set_mode(ComparisonMode.ROW_POSITION)
    first = publish(setup)
    publish(other)
    intent = ExportIntent(first.execution_id, settings(S.CELLS))
    initial = setup.exports.generate(intent, TestWriter())
    assert initial.stage is ExportStage.READY, initial
    bundle = initial.bundle
    args = (bundle.generation_id, bundle.artifacts[0].id)
    assert setup.exports.download(*args)[1] == b"synthetic"
    assert setup.exports.download(*args)[1] == b"synthetic"
    with pytest.raises(ExportRejected):
        other.exports.download(*args)
    altered = replace(intent, settings=replace(intent.settings, detail_limit=1))
    setup.exports.settings_changed(altered)
    assert setup.exports.bundle().outdated
    rejected = setup.exports.generate(altered, TestWriter(block=b"too long", estimate=3))
    assert rejected.failure is ExportFailure.RESOURCE_LIMIT
    assert setup.exports.bundle().generation_id == bundle.generation_id

    class SuppressingWriter(TestWriter):
        def write(self, report, sink):
            with sink.file(report.filename) as write:
                write(b"part")
                try:
                    write(b"oversized")
                except ExportRejected:
                    pass
            return report.preview.expected_counts()

    suppressed = setup.exports.generate(altered, SuppressingWriter(estimate=4))
    assert suppressed.failure is ExportFailure.RESOURCE_LIMIT
    assert setup.exports.bundle().generation_id == bundle.generation_id
    invalid = setup.exports.generate(altered, TestWriter(valid=False))
    assert invalid.failure is ExportFailure.WRITE_FAILED and "Private" not in invalid.message

    def busy():
        assert setup.exports.generate(altered, TestWriter()).failure is ExportFailure.BUSY
        with pytest.raises(ValueError, match="active operation"):
            setup.clear_session(confirmed=True)

    second = setup.exports.generate(altered, TestWriter(busy))
    assert second.stage is ExportStage.READY
    with pytest.raises(ExportRejected):
        setup.exports.download(*args)
    assert setup.clear_session(confirmed=True)
    assert setup.exports.bundle() is None


def test_reconciliation_replacement_prevents_late_publication():
    setup = csv_pair(b"id,v\n1,a\n", b"id,v\n1,b\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    result = publish(setup)
    intent = ExportIntent(result.execution_id, settings(S.CELLS))
    outcome = setup.exports.generate(intent, TestWriter(lambda: publish(setup)))
    assert outcome.failure is ExportFailure.SUPERSEDED, outcome
    assert setup.retained_result().execution_id != result.execution_id
    assert setup.exports.bundle() is None
    assert (
        setup.exports.generate(ExportIntent(uuid4(), settings()), TestWriter()).failure
        is ExportFailure.RESULT_UNAVAILABLE
    )


def test_excel_default_and_explicit_full_use_the_same_ordered_population():
    from time import perf_counter

    source = ("id,v\n" + "".join(f"{i},old\n" for i in range(10_012))).encode()
    target = ("id,v\n" + "".join(f"{i},new\n" for i in range(10_012))).encode()
    setup = csv_pair(source, target)
    setup.set_mode(ComparisonMode.ROW_POSITION)
    result = publish(setup)
    t0 = perf_counter()
    request = ExportIntent(result.execution_id, settings(S.MISMATCHES, format=ReportFormat.EXCEL))
    preview = setup.exports.preview(request)
    t1 = perf_counter()
    full = setup.exports.preview(replace(request, settings=replace(request.settings, full=True)))
    t2 = perf_counter()
    assert preview.sections[-1].entries == Coverage(10_012, 10_012, 10_000, 10_000)
    assert full.sections[-1].entries == Coverage(10_012, 10_012, 10_012, None)
    assert full.metadata.verdict == preview.metadata.verdict
    print(
        f"10,012 originals per side, 2 sections: limited preview {t1 - t0:.4f}s; full preview {t2 - t1:.4f}s."
    )


def test_composite_keys_stale_snapshot_and_duplicate_contributors():
    from diffiq.domain.duplicates import ResidualDuplicatePolicy
    from diffiq.domain.keys import InvalidKeyPolicy

    setup = csv_pair(
        b"id,region,value\nx,e,a\nx,e,b\ny,w,c\n",
        b"id,region,value\nx,e,d\ny,w,c\n",
    )
    key = setup.mapping().suggestions[:2]
    setup.set_keys(key, invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.EXCLUDE)
    prior = publish(setup)
    setup.set_mode(ComparisonMode.KEYLESS)
    request = ExportIntent(
        prior.execution_id, settings(S.DUPLICATES, S.CONFIGURATION, detail_limit=2)
    )
    writer = TestWriter()
    outcome = setup.exports.generate(request, writer)
    assert outcome.stage is ExportStage.READY, outcome
    assert outcome.bundle.preview.metadata.comparison_mode is ComparisonMode.KEY_BASED
    assert outcome.bundle.preview.metadata.warnings == ("The selected result is stale.",)
    (config,) = writer.data[S.CONFIGURATION][0]
    assert config.keys == key
    _, members = writer.data[S.DUPLICATES]
    assert len(members) == 2
    assert all(
        tuple(part.original.value for part in member.original.keys) == ("x", "e")
        for member in members
    )
    assert len({member.group_id for member in members}) == 1
    coverage = next(s for s in outcome.bundle.preview.sections if s.section is S.DUPLICATES)
    assert coverage.contributors == Coverage(3, 3, 2, 2)


def test_execution_details_allowlist_and_summary_before_result_clear():
    setup = csv_pair(b"id,v\n1,a\n", b"id,v\n1,a\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    published = publish(setup)
    options = settings(S.DATASETS, S.SUMMARY)
    writer = TestWriter()
    result = setup.exports.generate(ExportIntent(published.execution_id, options), writer)
    assert result.stage is ExportStage.READY, result
    (datasets,) = writer.data[S.DATASETS][0]
    assert {entry.side for entry in datasets} == {Side.SOURCE, Side.TARGET}
    assert all(
        entry.rows == 1 and entry.columns == 2 and len(entry.checksum) == 64 for entry in datasets
    )
    assert not any(hasattr(entry, "upload_handle") for entry in datasets)
    assert writer.data[S.SUMMARY][0][0] is published.summary.records
    assert result.bundle.preview.sections[0].entries.percentage.state is MetricState.NOT_APPLICABLE


def test_excel_diagnostic_projection_preserves_type_location_and_sanitized_configuration():
    from test_comparison_probe import pinned_inputs

    from diffiq.domain.dataset import ValueKind
    from diffiq.domain.duplicates import PreparationErrorPolicy
    from diffiq.services.export_projection import ExcelParsingSnapshot

    _, _, setup, amount, _ = pinned_inputs()
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    published = publish(setup)
    writer = TestWriter()
    intent = ExportIntent(
        published.execution_id, settings(S.ERRORS, S.CONFIGURATION, values=Values.BOTH)
    )
    outcome = setup.exports.generate(intent, writer)
    assert outcome.stage is ExportStage.READY, outcome
    source, diagnostic = writer.data[S.ERRORS][0]
    assert source.value.reason == "INVALID_NUMERIC_SYNTAX"
    assert diagnostic.value.original.kind is ValueKind.EXCEL_ERROR
    assert diagnostic.value.original.value == "#N/A"
    assert diagnostic.value.reason == "EXCEL_CELL_ERROR"
    assert diagnostic.location.cell == f"{chr(64 + amount.target.position)}5"
    assert diagnostic.original.reference.side is Side.TARGET
    (config,) = writer.data[S.CONFIGURATION][0]
    assert isinstance(config.parsing[1], ExcelParsingSnapshot)
    assert not hasattr(config.parsing[1], "evidence")


def test_null_and_quoted_empty_remain_distinct_in_the_report():
    from diffiq.domain.normalization_prepare import CellState

    setup = csv_pair(b'id,v\n1,\n2,""\n', b'id,v\n1,""\n2,\n')
    setup.set_mode(ComparisonMode.ROW_POSITION)
    result = publish(setup)
    writer = TestWriter()
    request = ExportIntent(result.execution_id, settings(S.TRACEABILITY, values=Values.BOTH))
    state = setup.exports.generate(request, writer)
    assert state.stage is ExportStage.READY, state
    originals, _ = writer.data[S.TRACEABILITY]
    assert originals[0].values[1].state is CellState.ORIGINAL_NULL
    assert originals[0].values[1].original is None
    assert originals[1].values[1].state is CellState.ORIGINAL
    assert originals[1].values[1].original.value == ""
