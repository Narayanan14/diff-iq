"""R11 admission and accountability, R12 dashboard parity and scoped R16 work limits."""

from dataclasses import replace
from datetime import date, timedelta
from io import BytesIO
from random import Random
from time import perf_counter

import pytest
from openpyxl import Workbook
from streamlit.testing.v1 import AppTest
from test_app import APP_PATH, action, widget
from test_excel_ingestion import parse
from test_paired_matching import decimal_columns
from test_reconciliation_preparation import csv_pair

from diffiq.domain import normalization_prepare
from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.duplicates import DeduplicationConfig, column_choices
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.normalization import (
    Action,
    ColumnRules,
    EffectiveRule,
    GlobalRules,
    NormalizationSettings,
    Override,
    Role,
    UnicodeForm,
)
from diffiq.domain.normalization_prepare import (
    NormalizationLimit,
    NormalizationLimits,
    prepare_columns,
)
from diffiq.domain.reconciliation import ReconciliationStatus
from diffiq.domain.sources import Side
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings
from diffiq.services.investigation_queries import (
    Category,
    GroupKind,
    GroupSelection,
    InvestigationQuery,
    ResultScope,
    SortBy,
)


def write_transactions(path, *, target):
    random = Random(47)
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Transactions")
    sheet.append(
        (
            "Record ID",
            "Region",
            "Status",
            "Quantity",
            "Price",
            "Active",
            "Booked",
            "Reference",
            "Notes",
            "Category",
            "Adjustment",
        )
    )
    for row in range(1, 25_001):
        note = f"Shipment memo {random.getrandbits(160):040x}"
        sheet.append(
            (
                f"TX-{row:07d}",
                ("East", "North", "West", "South")[row % 4],
                ("Posted", "Pending", "Closed")[row % 3],
                row % 92 + 1,
                (row % 10_000 + 105) / 20,
                row % 5 != 0,
                date(2024, 1, 1) + timedelta(days=row % 720),
                f"REF-{random.getrandbits(40):010x}",
                note if row % 19 else None,
                ("Hardware", "Subscription", "Service")[row % 3],
                row % 42 - int(target and row % 100 == 0),
            )
        )
    book.save(path)


def test_default_excel_workload_publishes_complete_result_and_dashboard(tmp_path):
    app = AppTest.from_file(str(APP_PATH), default_timeout=120).run()
    for side in Side:
        path = tmp_path / f"{side}.xlsx"
        write_transactions(path, target=side is Side.TARGET)
        app.file_uploader(key=f"{side}_upload").upload(path.name, path.read_bytes()).run()
        action(app, side, "Ingest Data")

    setup = app.session_state["comparison_setup"]
    setup.schema.refresh()
    key, *comparisons = setup.mapping().suggestions
    setup.save_mapping(key, compare=False)
    for pair in comparisons:
        setup.save_mapping(pair)
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    app.session_state["workflow_step"] = "Reconciliation"
    app.run()
    widget(app.button, "Execute Reconciliation").click().run()

    assert not app.exception
    assert setup.execution_state.status is ReconciliationStatus.SUCCESS
    published = setup.retained_result()
    assert published.current and published.summary.acceptance.verdict == "NOT_EVALUATED"
    counts = published.counts
    assert (counts.exact_matches, counts.mismatch_pairs, counts.compared_pairs) == (
        24_750,
        250,
        25_000,
    )
    assert counts.source_only == counts.target_only == counts.conversion_error_pairs == 0
    for side, population in ((Side.SOURCE, counts.source), (Side.TARGET, counts.target)):
        assert population.original == population.eligible == 25_000
        assert sum(count for _, count in population.outcomes) == 25_000
        page = setup.result_evidence(
            published.execution_id, f"{side.value.lower()}_records", offset=24_999, limit=1
        )
        assert page.total == 25_000 and page.rows[0][page.columns.index("worksheet_row")] == 25_001
    # Publication verifies that both complete ledgers have the original lineage IDs in order.
    records = published.summary.records
    for rate in (records.overall_rate, records.paired_rate):
        assert (rate.value, rate.numerator, rate.denominator) == (99, 24_750, 25_000)
    columns = published.summary.columns
    assert len(columns) == 10 and all(item.evaluated == 25_000 for item in columns)
    assert [
        (item.mapping.source.label, item.mismatches) for item in columns if item.mismatches
    ] == [("Adjustment", 250)]
    assert {metric.label: metric.value for metric in app.metric} == {
        "Overall match rate": "99.00%",
        "Overall Unmatched Rate": "0.00%",
        "Paired match rate": "99.00%",
        "Total matches": "24,750",
    }
    execution = published.execution_id
    scope = ResultScope(execution, InvestigationQuery(Category.MISMATCH))
    start = perf_counter()
    page = setup.investigate(scope)
    initial = perf_counter() - start
    start = perf_counter()
    last = setup.investigate(scope, offset=225)
    later = perf_counter() - start
    assert page.total == last.total == 250 and last.entries[-1].source_id == 25_001
    scope = ResultScope(
        execution,
        InvestigationQuery(
            Category.COLUMN, column=comparisons[-1], sort=SortBy.MAGNITUDE, descending=True
        ),
    )
    start = perf_counter()
    sorted_page = setup.investigate(scope)
    sorting = perf_counter() - start
    assert sorted_page.total == 25_000 and sorted_page.entries[0].signed_difference == -1
    start = perf_counter()
    cells = setup.inspect_pair_cells(execution, last.entries[-1].reference)
    detail = perf_counter() - start
    assert cells.total == 10 and cells.items[-1].signed_difference == -1
    assert setup.retained_result() == published
    print(
        f"R13 sparse Excel 25,000 x 11 query seconds: initial={initial:.4f} "
        f"exact_sort={sorting:.4f} later={later:.4f} detail={detail:.4f}"
    )


def test_investigation_adverse_discrepancy_and_occurrence_populations():
    header = "amount,group," + ",".join(f"extra{i}" for i in range(9)) + "\n"
    suffix = ",group," + ",".join("tiny" for _ in range(9)) + "\n"
    source = (header + "".join(str(index) + suffix for index in range(25_000))).encode()
    target = (header + "".join(str(index * 2 + 1) + suffix for index in range(25_000))).encode()
    setup = csv_pair(source, target)
    setup.set_mode(ComparisonMode.ROW_POSITION)
    amount, group, *extra = setup.mapping().suggestions
    for pair in [group, *extra]:
        setup.save_mapping(pair, replacing=pair, compare=False)
    decimal_columns(setup, (amount,))
    setup.execute_reconciliation(setup.review_execution().basis)
    first = setup.retained_result()
    assert first is not None, setup.execution_state
    scope = ResultScope(first.execution_id, InvestigationQuery(Category.MISMATCH))
    start = perf_counter()
    page = setup.investigate(scope)
    initial = perf_counter() - start
    assert page.total == 25_000
    scope = ResultScope(
        first.execution_id,
        InvestigationQuery(
            Category.MISMATCH, column=amount, sort=SortBy.MAGNITUDE, descending=True
        ),
    )
    start = perf_counter()
    last = setup.investigate(scope, offset=24_975)
    sorting = perf_counter() - start
    assert last.entries[-1].signed_difference == 1
    start = perf_counter()
    detail = setup.inspect_pair_cells(first.execution_id, last.entries[-1].reference)
    detail_time = perf_counter() - start
    assert detail.items[0].signed_difference == 1
    setup.set_mode(ComparisonMode.KEYLESS)
    setup.save_mapping(amount, replacing=amount, compare=False)
    setup.save_mapping(group, replacing=group, compare=True)
    setup.execute_reconciliation(setup.review_execution().basis)
    second = setup.retained_result()
    assert second is not None and second.execution_id != first.execution_id, setup.execution_state
    scope = ResultScope(second.execution_id, InvestigationQuery(Category.ALL))
    start = perf_counter()
    groups = setup.investigate(scope)
    group_time = perf_counter() - start
    assert groups.total == 1 and groups.entries[0].exact_matches == 25_000
    scope = ResultScope(
        second.execution_id,
        InvestigationQuery(
            Category.ORIGINALS,
            group=GroupSelection(GroupKind.SIGNATURE, groups.entries[0].reference),
        ),
    )
    start = perf_counter()
    contributors = setup.investigate(scope, offset=49_975)
    contributor_time = perf_counter() - start
    assert contributors.total == 50_000 and contributors.entries[-1].target_id == 25_001
    print(
        f"R13 dense CSV 25,000 x 11 query seconds: initial={initial:.4f} "
        f"exact_sort_later={sorting:.4f} detail={detail_time:.4f} "
        f"signature={group_time:.4f} contributor_later={contributor_time:.4f}"
    )


def test_lightweight_excel_evidence_matches_the_reference_kernel_without_cell_callbacks(
    monkeypatch,
):
    workbook = Workbook()
    workbook.active.title = "Visible Sheet"
    for value in ("X", " text ", True, False, 2, 1.25, date(2026, 2, 13), "#N/A", None):
        workbook.active.append((value, "Guard"))
    out = BytesIO()
    workbook.save(out)
    dataset = parse(out.getvalue(), ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    binding = column_choices(dataset)[0]
    rule = EffectiveRule(
        binding, (Role.COMPARISON, Role.KEY, Role.DEDUP_KEY, Role.ORDER), GlobalRules()
    )
    originals = dataset.values[binding.internal_id]
    expected = [normalization_prepare._value_kernel(rule, "1900")(raw) for raw in originals]

    def unexpected_kernel(*args):
        pytest.fail("Inactive normalization entered the Python value kernel")

    monkeypatch.setattr(normalization_prepare, "_value_kernel", unexpected_kernel)
    prepared = prepare_columns(
        dataset, (rule,), epoch="1900", evidence_columns={binding.internal_id}
    )
    assert prepared.columns[0].cells.to_dicts() == expected
    assert prepared.columns[0].failure_count == 1
    assert prepared.columns[0].observed_formats == ()
    assert dataset.values[binding.internal_id].equals(originals)


def test_preparation_byte_boundary_charges_inactive_evidence_and_active_unicode_by_path():
    setup = csv_pair(b"k,v\na,\xef\xac\x81\n", b"k,v\na,fi\n")
    dataset = setup._ingestion.get(Side.SOURCE).dataset
    binding = column_choices(dataset)[1]
    unchanged = EffectiveRule(binding, (Role.COMPARISON,), GlobalRules())
    expensive = replace(unchanged, string=GlobalRules(unicode=UnicodeForm.NFKC))
    size = int(dataset.values[binding.internal_id].estimated_size())
    for rule, cost in ((unchanged, 4 * size + 128), (expensive, 96 * size + 512)):
        kwargs = {"epoch": "1900", "evidence_columns": frozenset({binding.internal_id})}
        assert prepare_columns(
            dataset, (rule,), limits=NormalizationLimits(work_bytes=cost), **kwargs
        )
        with pytest.raises(NormalizationLimit, match="work budget"):
            prepare_columns(
                dataset, (rule,), limits=NormalizationLimits(work_bytes=cost - 1), **kwargs
            )


def test_admission_bounds_charge_exact_dedup_all_columns_and_ignore_dormant_rules():
    setup = csv_pair(b"k,v\na,data\nb,longer-unused-data\n", b"k,v\na,data\nb,longer-unused-data\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    _, unused = setup.mapping().suggestions
    setup.save_mapping(unused, replacing=unused, compare=False)

    def estimate():
        admission = setup.admit_execution()
        assert admission.plan is not None
        setup.release_execution(admission.plan)
        return admission.plan.estimated_work_bytes

    base = estimate()
    settings = NormalizationSettings().with_column(
        Side.SOURCE,
        unused.source,
        ColumnRules(unicode=Override(action=Action.OVERRIDE, value=UnicodeForm.NFKC)),
    )
    setup.stage_normalization(settings)
    setup.apply_normalization()
    assert estimate() == base
    setup.set_deduplication(Side.SOURCE, DeduplicationConfig(enabled=True))
    source = setup._ingestion.get(Side.SOURCE).dataset
    # Exact dedup uses both originals, including the unused column. Its dormant rule stays inert.
    assert estimate() == base + 6 * int(source.values.estimated_size()) + 2 * (72 * 2 + 256)
    exact_cost = estimate()
    setup._probe_limits = NormalizationLimits(work_bytes=exact_cost, component_cells=6)
    assert estimate() == exact_cost
    setup._probe_limits = NormalizationLimits(work_bytes=exact_cost, component_cells=5)
    assert setup.admit_execution().diagnostics[0].code == "EXECUTION_LIMIT"
    setup._probe_limits = NormalizationLimits(work_bytes=exact_cost - 1)
    assert setup.admit_execution().diagnostics[0].code == "EXECUTION_LIMIT"
    setup.set_deduplication(Side.SOURCE, DeduplicationConfig())
    setup.save_mapping(unused, replacing=unused)
    setup._probe_limits = NormalizationLimits()
    assert estimate() > exact_cost


@pytest.mark.parametrize("mode", list(ComparisonMode))
def test_default_preparation_preserves_mode_outcomes_and_previous_result_on_budget_failure(mode):
    setup = csv_pair(b"k,v\na,A\nb,B\n", b"k,v\na,A\nb,C\n")
    setup.set_mode(mode)
    key, _ = setup.mapping().suggestions
    setup.save_mapping(key, replacing=key, compare=False)
    if mode is ComparisonMode.KEY_BASED:
        setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    state = setup.execute_reconciliation(setup.review_execution().basis)
    assert state.status is ReconciliationStatus.SUCCESS
    published = setup.retained_result()
    assert published.counts.exact_matches == 1
    if mode is ComparisonMode.KEYLESS:
        assert published.counts.source_only == published.counts.target_only == 1
        assert published.counts.compared_pairs is None
    else:
        assert published.counts.mismatch_pairs == 1
        assert published.counts.compared_pairs == 2
    setup._probe_limits = NormalizationLimits(work_bytes=1)
    rejected = setup.execute_reconciliation(setup.review_execution().basis)
    assert rejected.diagnostics[0].code == "EXECUTION_LIMIT"
    assert setup.retained_result() == published and setup.evicted_result is None
