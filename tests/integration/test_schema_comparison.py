"""R05 schema findings, applicability and immutable evidence lifecycle."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event

import pytest
from test_comparison_setup import _ingest, _session
from test_dataset_ingestion import MANUAL, SOURCE, TARGET
from test_excel_ingestion import parse, sheet

from diffiq.domain.comparison import CheckStatus, ComparisonMode
from diffiq.domain.dataset import ValueKind
from diffiq.domain.schema import (
    AmbiguousName,
    NameMatching,
    SchemaBasis,
    SchemaPolicy,
    SchemaSettings,
    TypeFinding,
    compare_schemas,
)
from diffiq.domain.schema_inference import infer_schema
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings
from diffiq.services.schema_comparison import SchemaComparison, SchemaLimits


def _labels(columns):
    return [item.descriptor.label for item in columns]


def test_schema_counts_sides_and_relative_order_with_immutable_originals():
    selection, ingestion, setup = _session()
    assert setup.schema.refresh().basis is None
    _ingest(selection, ingestion, SOURCE, b"ID,Label\n1,X\n")
    _ingest(selection, ingestion, TARGET, b"ID,Label\n2,Y\n")
    identical = setup.schema.refresh().report
    assert _labels(identical.source) == _labels(identical.target) == ["ID", "Label"]
    assert len(identical.common) == 2
    assert not identical.has_structural_differences and not identical.order_differs

    _ingest(selection, ingestion, SOURCE, b"Any,ID,Label\n1,2,X\n")
    _ingest(selection, ingestion, TARGET, b"Label,ID,Extra,Tail\nY,4,True,9\n")
    source, target = (ingestion.get(side).dataset for side in (SOURCE, TARGET))
    report = setup.schema.refresh().report
    assert (len(report.source), len(report.target)) == (3, 4)
    assert _labels(report.source_only) == ["Any"]
    assert _labels(report.target_only) == ["Extra", "Tail"]
    assert report.order_differs
    assert [
        (pair.source.descriptor.position, pair.target.descriptor.position) for pair in report.common
    ] == [(2, 2), (3, 1)]
    assert tuple(item.descriptor for item in report.source) == source.columns
    assert tuple(item.descriptor for item in report.target) == target.columns
    assert source.values.rows() == [("1", "2", "X")]
    assert target.values.rows() == [("Y", "4", "True", "9")]
    _ingest(selection, ingestion, TARGET, b"ID,Extra,Label\n4,5,Y\n")
    assert not setup.schema.refresh().report.order_differs


def test_case_policy_keeps_duplicate_and_generated_identities():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"Customer_ID,A,a,D,D,column_7,\n1,2,3,4,5,6,7\n")
    _ingest(selection, ingestion, TARGET, b"customer_id,A,D,column_7\nx,y,z,w\n")
    report = setup.schema.refresh().report
    assert setup.settings.schema == SchemaSettings()
    assert len(report.common) == 1
    match = report.common[0]
    assert (match.source.descriptor.label, match.target.descriptor.label) == (
        "Customer_ID",
        "customer_id",
    )
    assert match.type_finding is TypeFinding.DIFFERENT
    groups = report.ambiguous
    assert [_labels(group.source) for group in groups] == [
        ["A", "a"],
        ["D", "D"],
        ["column_7", "column_7"],
    ]
    assert [AmbiguousName.issues(group.source) for group in groups] == [
        ("Case-fold collision",),
        ("Exact duplicates",),
        ("Exact duplicates",),
    ]
    generated = groups[2].source[1].descriptor
    assert generated.generated and generated.position == 7
    assert groups[2].source[0].descriptor.internal_id != generated.internal_id
    assert len({entry.descriptor.internal_id for entry in report.source}) == 7
    setup.set_schema(name_matching=NameMatching.SENSITIVE)
    sensitive = setup.schema.refresh().report
    assert [_labels(group.source) for group in sensitive.ambiguous] == [
        ["D", "D"],
        ["column_7", "column_7"],
    ]
    assert _labels(sensitive.source_only) == ["Customer_ID", "a"]
    assert _labels(sensitive.target_only) == ["customer_id"]
    assert _labels(tuple(pair.source for pair in sensitive.common)) == ["A"]


def test_types_keep_mixed_unavailable_and_typed_excel_errors_distinct(workbook_bytes):
    header = '<row r="1"><c r="A1" t="inlineStr"><is><t>Mixed</t></is></c><c r="B1" t="inlineStr"><is><t>Err</t></is></c><c r="C1" t="inlineStr"><is><t>Known</t></is></c></row>'
    common = '<row r="2"><c r="A2"><v>4</v></c><c r="B2" t="e"><v>#DIV/0!</v></c><c r="C2"><v>2</v></c></row>'
    left = parse(
        sheet(workbook_bytes(), header + common + '<row r="3"><c r="A3" t="b"><v>0</v></c></row>'),
        ExcelSettings(errors=ExcelErrorPolicy.PRESERVE),
    )
    right = parse(
        sheet(
            workbook_bytes(),
            header + common + '<row r="3"><c r="A3" t="inlineStr"><is><t>x</t></is></c></row>',
        ),
        ExcelSettings(errors=ExcelErrorPolicy.PRESERVE),
    )
    basis = SchemaBasis(left.identity.version, right.identity.version, SchemaSettings())
    report = compare_schemas(
        basis, left.columns, right.columns, infer_schema(left), infer_schema(right)
    )
    assert [pair.type_finding for pair in report.common] == [
        TypeFinding.MIXED,
        TypeFinding.UNAVAILABLE,
        TypeFinding.SAME_INFERRED_KIND,
    ]
    assert report.common[2].source.inferred.kind is ValueKind.INTEGER
    assert left.values.row(0)[1]["kind"] == "excel_error"
    header_only = parse(sheet(workbook_bytes(), header))
    empty = compare_schemas(
        replace(basis, target_version=header_only.identity.version),
        left.columns,
        header_only.columns,
        infer_schema(left),
        infer_schema(header_only),
    )
    assert header_only.row_count == 0 and len(empty.target) == 3
    assert all(item.inferred.kind is None and not item.inferred.mixed for item in empty.target)
    assert empty.common[2].type_finding is TypeFinding.UNAVAILABLE


def test_policy_does_not_fabricate_mappings_or_make_order_and_type_blockers():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"A,B,Extra\n1,2,3\n")
    _ingest(selection, ingestion, TARGET, b"B,A\n3,text\n")
    flexible = setup.schema.refresh().report
    setup.set_mode(ComparisonMode.ROW_POSITION)
    mapping = setup.mapping().suggestions[0]
    setup.save_mapping(mapping)
    assert setup.assess().status is CheckStatus.PENDING
    assert flexible.order_differs and flexible.common[0].type_finding is TypeFinding.DIFFERENT
    setup.set_schema(policy=SchemaPolicy.STRICT)
    assert setup.schema.current().report is None
    strict = setup.schema.refresh().report
    assert strict.common == flexible.common and strict.source_only == flexible.source_only
    assert setup.assess().status is CheckStatus.BLOCKED
    _ingest(selection, ingestion, SOURCE, b"A,B\n1,2\n")
    report = setup.schema.refresh().report
    assert report.order_differs and not report.has_structural_differences
    setup.save_mapping(setup.mapping().suggestions[0], replacing=mapping)
    assert setup.assess().status is CheckStatus.PENDING
    setup.remove_mapping(setup.mapping().valid[0].pair)
    assert setup.assess().status is CheckStatus.BLOCKED


def test_inference_cache_survives_settings_and_drafts_and_retires_affected_side():
    selection, ingestion, setup = _session()
    for side in (SOURCE, TARGET):
        _ingest(selection, ingestion, side)
    calls = []

    def counted(dataset):
        calls.append(dataset.identity.side)
        return infer_schema(dataset)

    schema = SchemaComparison(
        selection, ingestion, lambda: setup.settings.schema, SchemaLimits(), counted
    )
    initial = schema.refresh().report
    assert schema.refresh().report is initial
    setup.set_mode(ComparisonMode.KEYLESS)
    assert schema.refresh().report is initial
    settings = setup.set_schema(policy=SchemaPolicy.STRICT, name_matching=NameMatching.SENSITIVE)
    assert setup.set_schema(policy=SchemaPolicy.STRICT) is settings
    changed = schema.refresh().report
    assert changed.basis.settings.revision == initial.basis.settings.revision + 1
    assert calls == [SOURCE, TARGET]
    ingestion.set_draft(SOURCE, replace(MANUAL, footer_rows=1))
    assert schema.refresh().report is changed
    assert setup.assess().status is CheckStatus.BLOCKED
    ingestion.apply_and_reingest(SOURCE)
    assert schema.current().report is None
    after = schema.refresh().report
    assert after.basis.source_version != changed.basis.source_version
    assert after.basis.target_version == changed.basis.target_version
    assert calls == [SOURCE, TARGET, SOURCE]
    selection.remove(TARGET)
    assert schema.refresh().report is None
    assert _session("other-owner")[2].schema.current().basis is None


@pytest.mark.parametrize("invalidate", ["dataset", "settings"])
def test_stale_computation_is_not_published(invalidate):
    selection, ingestion, setup = _session()
    for side in (SOURCE, TARGET):
        _ingest(selection, ingestion, side)
    started, release = Event(), Event()
    original = ingestion.get(SOURCE).dataset.identity.version

    def wait_for_change(dataset):
        if dataset.identity.version == original:
            started.set()
            assert release.wait(5)
        return infer_schema(dataset)

    schema = SchemaComparison(
        selection, ingestion, lambda: setup.settings.schema, SchemaLimits(), wait_for_change
    )
    with ThreadPoolExecutor(max_workers=1) as pool:
        task = pool.submit(schema.refresh)
        try:
            assert started.wait(5)
            assert schema.refresh().busy
            if invalidate == "dataset":
                _ingest(selection, ingestion, SOURCE, b"New,B\n9,2\n")
            else:
                setup.set_schema(policy=SchemaPolicy.STRICT)
                setup.set_schema(policy=SchemaPolicy.FLEXIBLE)
        finally:
            release.set()
        assert task.result(timeout=5).report is None
    current = schema.refresh().report
    assert current.basis.source_version == ingestion.get(SOURCE).dataset.identity.version
    assert current.basis.settings == setup.settings.schema


def test_schema_budget_and_failure_are_sanitized_and_retry_is_explicit():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"A,B\n" + b"987654321,text\n" * 100)
    _ingest(selection, ingestion, TARGET)
    original = ingestion.get(SOURCE).dataset
    budget = SchemaComparison(
        selection, ingestion, lambda: setup.settings.schema, SchemaLimits(work_bytes=1200)
    )
    assert budget.refresh().diagnostic.code == "SCHEMA_LIMIT"
    calls = []

    def transient(dataset):
        calls.append(dataset.identity.side)
        if len(calls) == 1:
            raise ValueError("private input value")
        return infer_schema(dataset)

    failing = SchemaComparison(
        selection, ingestion, lambda: setup.settings.schema, SchemaLimits(), transient
    )
    result = failing.refresh()
    assert result.diagnostic.code == "SCHEMA_FAILED"
    assert "private input" not in result.diagnostic.message
    assert failing.refresh().diagnostic is result.diagnostic
    assert calls == [SOURCE]
    assert failing.refresh(retry=True).report is not None
    assert ingestion.get(SOURCE).dataset is original
