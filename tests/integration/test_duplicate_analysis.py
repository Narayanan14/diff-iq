"""R08 original duplicate counts, active roles and session-owned preparation."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime
from io import BytesIO
from threading import Event
from uuid import uuid4

import polars as pl
import pytest
from openpyxl import Workbook
from test_comparison_setup import _ingest, _session
from test_dataset_ingestion import MANUAL, SOURCE, TARGET
from test_excel_ingestion import parse, sheet

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.deduplication import (
    Operand,
    PreparationPending,
    WorkingOperands,
    prepare_deduplication,
)
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    OrderColumn,
    OriginalDuplicates,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
    Retention,
    TiePolicy,
    column_choices,
    original_duplicate_counts,
)
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.services import duplicate_analysis
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.duplicate_analysis import DuplicateLimits
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings


def test_original_exact_rows_and_decision_49_keys_have_separate_populations():
    selection, ingestion, setup = _session()
    left = b"Key,Value\nA,a\nA,a\nA,b\nB,c\nB,d\nC,e\n"
    _ingest(selection, ingestion, SOURCE, left)
    _ingest(selection, ingestion, TARGET, left)
    original = setup.duplicates.analyze_original(SOURCE)
    assert original.counts == OriginalDuplicates(6, 0, 1, 2, 1)
    setup.schema.refresh()
    pair = setup.mapping().suggestions[0]
    setup.save_mapping(pair, compare=False)
    setup.set_keys((pair,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    keyed = setup.keys.run().candidates[0].diagnostics.source
    assert (keyed.duplicate_groups, keyed.duplicate_records, keyed.excess) == (2, 5, 3)
    assert setup.duplicates.analyze_original(SOURCE) is original
    assert setup.duplicates.original(TARGET) is None


def test_original_rows_exclude_typed_errors_but_group_literal_text_and_nulls(workbook_bytes):
    rows = '<row r="1"><c r="A1" t="inlineStr"><is><t>A</t></is></c><c r="B1" t="inlineStr"><is><t>B</t></is></c></row>'
    for index, code in enumerate(("e", "e", "str", "str", None, None), 2):
        cell = f'<c r="A{index}" t="{code}"><v>#N/A</v></c>' if code else ""
        rows += f'<row r="{index}">{cell}<c r="B{index}" t="inlineStr"><is><t>g</t></is></c></row>'
    dataset = parse(sheet(workbook_bytes(), rows), ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    assert original_duplicate_counts(dataset.values, "1900") == OriginalDuplicates(6, 2, 2, 4, 2)


def test_side_local_excluded_roles_and_dormant_choices_are_version_bound():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"A,B,Order\na,1,2\na,1,1\n")
    _ingest(selection, ingestion, TARGET, b"A,B\na,1\n")
    setup.schema.refresh()
    a, b = setup.mapping().suggestions
    setup.save_mapping(a)
    setup.save_mapping(b, compare=False)
    _, key, order = setup.duplicates.choices(SOURCE)
    setup.exclude_column(SOURCE, order)
    assert (
        setup.settings.duplicates.source
        == setup.settings.duplicates.target
        == DeduplicationConfig()
    )
    enabled = DeduplicationConfig(
        True, DuplicateBasis.KEY, (key,), Retention.ORDERED, (OrderColumn(order, descending=True),)
    )
    setup.set_deduplication(SOURCE, enabled)
    setup.set_deduplication(TARGET, DeduplicationConfig(True))
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.STRICT)
    setup.set_mode(ComparisonMode.KEYLESS)
    assert setup.settings.duplicates.source == enabled
    assert setup.settings.duplicates.target == DeduplicationConfig(True)
    assert setup.settings.duplicates.residual is ResidualDuplicatePolicy.STRICT
    with pytest.raises(ValueError, match="Key-based mode"):
        setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.EXCLUDE)
    with pytest.raises(ValueError, match="Rebind"):
        setup.set_deduplication(TARGET, enabled)
    with pytest.raises(ValueError, match="at most once"):
        setup.set_deduplication(SOURCE, replace(enabled, key=(key, key)))
    saved = setup.settings
    setup.set_deduplication(SOURCE, enabled)
    assert setup.settings is saved
    _ingest(selection, ingestion, SOURCE, b"A,B,Order\na,1,5\n")
    assert any("Rebind active" in check.message for check in setup.assess().checks)
    setup.set_deduplication(SOURCE, replace(enabled, enabled=False))
    assert setup.settings.duplicates.source.key == (key,)
    assert not any("Rebind active" in check.message for check in setup.assess().checks)
    with pytest.raises(ValueError, match="Rebind"):
        setup.set_deduplication(SOURCE, enabled)


def test_exact_analysis_admission_and_session_invalidation():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE)
    tiny = ComparisonSetup(
        "comparison-owner",
        selection,
        ingestion,
        duplicate_limits=DuplicateLimits(component_cells=1),
    )
    assert tiny.duplicates.analyze_original(SOURCE).diagnostic.code == "DUPLICATE_LIMIT"
    assert tiny.duplicates.original(SOURCE).counts is None
    original = setup.duplicates.analyze_original(SOURCE)
    assert original.counts.total == 2
    _, _, other = _session("another-owner")
    assert other.duplicates.original(SOURCE) is None
    _ingest(selection, ingestion, SOURCE, b"A,B\n1,2\n1,2\n")
    assert setup.duplicates.original(SOURCE) is None
    assert setup.duplicates.analyze_original(SOURCE).counts.excess == 1


def test_preview_is_prospective_independent_paginated_and_bound_to_effective_settings():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"K,V\na,7\na,7\na,9\nb,0\n")
    _ingest(selection, ingestion, TARGET, b"K,V\na,1\na,1\na,2\n")
    dataset = ingestion.get(SOURCE).dataset
    values, lineage = dataset.values, dataset.lineage
    key, value = setup.duplicates.choices(TARGET)
    assert setup.duplicates.preview(SOURCE).audit.removed == 0
    setup.set_deduplication(SOURCE, DeduplicationConfig(True, retention=Retention.LAST))
    setup.set_deduplication(TARGET, DeduplicationConfig(True, DuplicateBasis.KEY, (key,)))
    left = setup.duplicates.preview(SOURCE).audit
    right = setup.duplicates.preview(TARGET).audit
    assert left.retained_ids().to_list() == [3, 4, 5]
    assert right.retained_ids().to_list() == [2]
    setup.set_deduplication(TARGET, DeduplicationConfig(True, DuplicateBasis.KEY, (key, value)))
    right = setup.duplicates.preview(TARGET).audit
    assert right.retained_ids().to_list() == [2, 4]
    row = left.page(0, 1).row(0, named=True)
    assert (row["record_id"], row["retained_record_id"], row["removed"], row["reason"]) == (
        2,
        3,
        True,
        "DUPLICATE_REMOVED",
    )
    assert left.page(1, 1)["line_start"].to_list() == [3]
    assert left.page(100, 1).is_empty()
    with pytest.raises(ValueError, match="100 audit"):
        left.page(0, 101)
    assert dataset.values.equals(values) and dataset.lineage.equals(lineage)
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert setup.duplicates.current_preview(SOURCE).audit is left
    original = setup.duplicates.analyze_original(SOURCE)
    setup.set_deduplication(SOURCE, DeduplicationConfig(True))
    assert setup.duplicates.current_preview(SOURCE) is None
    assert setup.duplicates.original(SOURCE) is original
    assert setup.duplicates.current_preview(TARGET).audit is right
    assert setup.duplicates.preview(SOURCE).audit.retained_ids().to_list() == [2, 4, 5]
    ingestion.set_draft(SOURCE, replace(MANUAL, ignore_empty_rows=not MANUAL.ignore_empty_rows))
    assert setup.duplicates.current_preview(SOURCE) is None
    with pytest.raises(ValueError, match="parsing changes"):
        setup.duplicates.preview(SOURCE)
    ingestion.discard_draft(SOURCE)
    assert setup.duplicates.current_preview(SOURCE).audit.retained == 3


def _native(rows):
    book = Workbook()
    book.active.title = "Visible Sheet"
    for row in rows:
        book.active.append(row)
    buffer = BytesIO()
    book.save(buffer)
    return parse(buffer.getvalue(), ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))


@pytest.mark.parametrize(
    "descending,nulls_last,expected",
    [
        (False, True, [2, 6]),
        (True, True, [4, 6]),
        (False, False, [5, 6]),
        (True, False, [5, 6]),
    ],
)
def test_native_lexicographic_order_typed_numeric_temporal_and_nulls(
    descending, nulls_last, expected
):
    jan, feb = datetime(2026, 1, 1), datetime(2026, 2, 1)
    dataset = _native(
        [
            ("Key", "Version", "Updated"),
            ("a", 2, feb),
            ("a", 2, jan),
            ("a", 10, feb),
            ("a", None, jan),
            ("b", 3, None),
        ],
    )
    key, version, updated = column_choices(dataset)
    cfg = DeduplicationConfig(
        True,
        DuplicateBasis.KEY,
        (key,),
        Retention.ORDERED,
        (
            OrderColumn(version, descending, nulls_last),
            OrderColumn(updated, descending=True),
        ),
    )
    audit = prepare_deduplication(dataset, cfg, PreparationErrorPolicy.STRICT, epoch="1900")
    assert audit.retained_ids().to_list() == expected
    assert audit.removed == 3
    details = audit.operand_page(0, 1)
    assert details[updated.internal_id].struct.field("kind")[0] == "datetime"


@pytest.mark.parametrize(
    "tie,retained,blocked,unresolved",
    [
        (TiePolicy.UNRESOLVED, [2, 3, 4], False, 1),
        (TiePolicy.FIRST, [2], False, 0),
        (TiePolicy.LAST, [3], False, 0),
        (TiePolicy.STRICT, None, True, 1),
    ],
)
def test_only_top_order_ties_use_ingested_order_or_preserve_entire_group(
    tie, retained, blocked, unresolved
):
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"K,Sort\na,x\na,x\na,y\n")
    key, order = setup.duplicates.choices(SOURCE)
    cfg = DeduplicationConfig(
        True, DuplicateBasis.KEY, (key,), Retention.ORDERED, (OrderColumn(order),), tie
    )
    setup.set_deduplication(SOURCE, cfg)
    audit = setup.duplicates.preview(SOURCE).audit
    assert audit.blocked is blocked and audit.unresolved_groups == unresolved
    if blocked:
        assert audit.removed == 0
        with pytest.raises(ValueError, match="no working population"):
            audit.retained_ids()
    else:
        assert audit.retained_ids().to_list() == retained


def test_decisions_51_and_52_block_or_preserve_affected_records_and_groups():
    dataset = _native(
        [
            ("Key", "Part", "Order"),
            ("a", 1, 2),
            ("a", 1, "#N/A"),
            ("b", 1, 5),
            ("b", 1, 3),
            (None, 1, 0),
            (None, 1, 0),
            ("#N/A", 1, 0),
        ],
    )
    key, part, order = column_choices(dataset)
    cfg = DeduplicationConfig(
        True, DuplicateBasis.KEY, (key, part), Retention.ORDERED, (OrderColumn(order),)
    )
    strict = prepare_deduplication(dataset, cfg, PreparationErrorPolicy.STRICT, epoch="1900")
    assert strict.blocked and strict.removed == 0
    partial = prepare_deduplication(dataset, cfg, PreparationErrorPolicy.CONTINUE, epoch="1900")
    assert partial.retained_ids().to_list() == [2, 3, 5, 6, 7, 8]
    assert partial.unresolved_groups == 1
    page = partial.page(0, 7)
    assert page.filter(pl.col("excel_error"))["record_id"].to_list() == [3, 8]
    assert page.filter(pl.col("missing_key"))["record_id"].to_list() == [6, 7]
    assert page.filter(pl.col("reason") == "ORDERING_ERROR_GROUP")["record_id"].to_list() == [2, 3]
    exact = prepare_deduplication(
        dataset, DeduplicationConfig(True), PreparationErrorPolicy.CONTINUE, epoch="1900"
    )
    assert exact.retained_ids().to_list() == [2, 3, 4, 5, 6, 8]
    assert not exact.page(0, 7)["missing_key"].any()
    assert prepare_deduplication(
        dataset, DeduplicationConfig(True), PreparationErrorPolicy.STRICT, epoch="1900"
    ).blocked
    diagnostic_only = prepare_deduplication(
        dataset,
        DeduplicationConfig(True, DuplicateBasis.KEY, (part,)),
        PreparationErrorPolicy.STRICT,
        epoch="1900",
    )
    assert diagnostic_only.retained_ids().to_list() == [2]


def test_working_operand_boundary_rejects_wrong_lineage_and_preserves_failed_conversion_groups():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"K,V\na,err\nA,5\nb,err\nb,2\nb,3\nc,bad\n")
    dataset = ingestion.get(SOURCE).dataset
    key, order = setup.duplicates.choices(SOURCE)
    cfg = DeduplicationConfig(
        True, DuplicateBasis.KEY, (key,), Retention.ORDERED, (OrderColumn(order),)
    )
    keys = Operand(
        pl.Series(["a", "a", "b", "b", "b", None]),
        pl.Series([None] * 5 + ["CONVERSION_ERROR"], dtype=pl.String),
    )
    orders = Operand(
        pl.Series([None, 5, 1, 2, 3, 4], dtype=pl.UInt64),
        pl.Series(["CONVERSION_ERROR"] + [None] * 5, dtype=pl.String),
        pl.Series([None] + ["number"] * 5),
    )
    working = WorkingOperands(
        dataset.identity.version,
        dataset.lineage["record_id"],
        {key.internal_id: keys},
        {order.internal_id: orders},
    )
    audit = prepare_deduplication(
        dataset, cfg, PreparationErrorPolicy.CONTINUE, epoch="1900", working=working
    )
    assert audit.retained_ids().to_list() == [2, 3, 4, 7]
    assert audit.unresolved_groups == 1
    assert audit.page(0, 6).filter(pl.col("conversion_failed"))["record_id"].to_list() == [2, 7]
    assert not audit.page(0, 6)["missing_key"].any()
    strict = prepare_deduplication(
        dataset, cfg, PreparationErrorPolicy.STRICT, epoch="1900", working=working
    )
    assert strict.blocked and strict.removed == 0
    with pytest.raises(ValueError, match="different original population"):
        prepare_deduplication(
            dataset,
            cfg,
            PreparationErrorPolicy.STRICT,
            epoch="1900",
            working=replace(working, version=uuid4()),
        )


def test_preview_discards_superseded_work_and_rejects_concurrent_operation(monkeypatch):
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE)
    original = duplicate_analysis.prepare_deduplication
    started, release = Event(), Event()

    def paused(*args, **kwargs):
        started.set()
        assert release.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(duplicate_analysis, "prepare_deduplication", paused)
    with ThreadPoolExecutor(max_workers=1) as worker:
        pending = worker.submit(setup.duplicates.preview, SOURCE)
        try:
            assert started.wait(5)
            with pytest.raises(ValueError, match="active duplicate operation"):
                setup.duplicates.analyze_original(SOURCE)
            setup.set_deduplication(SOURCE, DeduplicationConfig(True))
            setup.set_deduplication(SOURCE, DeduplicationConfig())
        finally:
            release.set()
        assert pending.result(5) is None
    assert setup.duplicates.preview(SOURCE).audit.removed == 0
    _ingest(selection, ingestion, SOURCE)
    assert setup.duplicates.current_preview(SOURCE) is None


@pytest.mark.parametrize(
    "order_index,descending,expected",
    [
        (1, False, 3),
        (1, True, 2),
        (2, False, 2),
        (2, True, 3),
    ],
)
def test_single_native_order_columns_choose_earliest_latest_or_numeric_extreme(
    order_index, descending, expected
):
    dataset = _native(
        [
            ("Key", "Version", "Time"),
            ("a", 10, datetime(2026, 1, 1)),
            ("a", 2, datetime(2026, 2, 1)),
        ]
    )
    columns = column_choices(dataset)
    config = DeduplicationConfig(
        True,
        DuplicateBasis.KEY,
        (columns[0],),
        Retention.ORDERED,
        (OrderColumn(columns[order_index], descending),),
    )
    audit = prepare_deduplication(dataset, config, PreparationErrorPolicy.STRICT, epoch="1900")
    assert audit.retained_ids().to_list() == [expected]


def test_preview_budget_rejects_exact_population_and_accepts_narrow_full_projection():
    selection, ingestion, _ = _session()
    _ingest(selection, ingestion, SOURCE, b"A,B,C\nx,1,2\nx,2,3\nx,3,4\n")
    setup = ComparisonSetup(
        "comparison-owner",
        selection,
        ingestion,
        duplicate_limits=DuplicateLimits(component_cells=4),
    )
    setup.set_deduplication(SOURCE, DeduplicationConfig(True))
    preview = setup.duplicates.preview(SOURCE)
    assert preview.audit is None and preview.diagnostic.code == "DUPLICATE_LIMIT"
    key = setup.duplicates.choices(SOURCE)[0]
    setup.set_deduplication(SOURCE, DeduplicationConfig(True, DuplicateBasis.KEY, (key,)))
    audit = setup.duplicates.preview(SOURCE).audit
    assert (audit.row_count, audit.removed, audit.retained_ids().to_list()) == (3, 2, [2])


def test_mixed_native_order_requires_explicit_preparation_instead_of_string_fallback():
    dataset = _native([("Key", "Order"), ("a", 9), ("a", "10")])
    key, order = column_choices(dataset)
    config = DeduplicationConfig(
        True, DuplicateBasis.KEY, (key,), Retention.ORDERED, (OrderColumn(order),)
    )
    with pytest.raises(PreparationPending, match="incompatible native kinds"):
        prepare_deduplication(dataset, config, PreparationErrorPolicy.CONTINUE, epoch="1900")
