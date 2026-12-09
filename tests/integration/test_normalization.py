"""R09 versioned configuration, settings cascade, and typed preparation acceptance."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from test_comparison_setup import _ingest, _session
from test_dataset_ingestion import SOURCE, TARGET

from diffiq.domain.comparison import CheckStatus, ComparisonMode
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    OrderColumn,
    PreparationErrorPolicy,
    Retention,
)
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.normalization import (
    Action,
    BooleanRules,
    Case,
    ColumnRules,
    GlobalRules,
    NormalizationSettings,
    NullRules,
    NumericRules,
    Override,
    Role,
    UnicodeForm,
    Whitespace,
)
from diffiq.domain.schema import SchemaPolicy
from diffiq.services import duplicate_analysis


def test_global_and_independent_overrides_follow_all_active_roles_and_drafts():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"K,A,Side\n x , X , ABC\n")
    _ingest(selection, ingestion, TARGET, b"K,A\n x ,Y\n")
    setup.schema.refresh()
    k, a = setup.mapping().suggestions
    setup.save_mapping(k, compare=False)
    setup.save_mapping(a)
    setup.set_keys((k,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    key, ordinary, side = setup.duplicates.choices(SOURCE)
    saved = setup.settings.normalization
    draft = NormalizationSettings(GlobalRules(trim=True, case=Case.LOWER, unicode=UnicodeForm.NFC))
    draft = draft.with_column(SOURCE, key, ColumnRules(case=Override[Case](action=Action.DISABLE)))
    draft = draft.with_column(
        SOURCE,
        side,
        ColumnRules(
            unicode=Override[UnicodeForm](action=Action.OVERRIDE, value=UnicodeForm.NFKC),
        ),
    )
    setup.stage_normalization(draft)
    assert setup.settings.normalization == saved
    assert any("Apply or discard normalization" in item.message for item in setup.assess().checks)
    setup.discard_normalization()
    assert setup.normalization_draft == saved
    setup.stage_normalization(draft)
    setup.apply_normalization()
    entries = {entry.column: entry for entry in setup.normalization_rules(SOURCE)}
    assert entries[key].roles == (Role.KEY,)
    assert entries[key].string == GlobalRules(trim=True, unicode=UnicodeForm.NFC)
    assert entries[ordinary].string == draft.defaults
    assert side not in entries
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert key not in {entry.column for entry in setup.normalization_rules(SOURCE)}
    setup.set_deduplication(SOURCE, DeduplicationConfig(True, DuplicateBasis.KEY, (side,)))
    entries = {entry.column: entry for entry in setup.normalization_rules(SOURCE)}
    assert entries[side].roles == (Role.DEDUP_KEY,)
    assert entries[side].string == GlobalRules(trim=True, case=Case.LOWER, unicode=UnicodeForm.NFKC)
    assert setup.settings.normalization == draft
    assert _session("other")[2].settings.normalization == saved


def test_activation_checks_token_overlap_and_stale_binding():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE)
    key = setup.duplicates.choices(SOURCE)[0]
    conflict = ColumnRules(conversion=BooleanRules(true_tokens=("YES",), false_tokens=("yes",)))
    draft = NormalizationSettings(GlobalRules(case=Case.LOWER)).with_column(SOURCE, key, conflict)
    setup.stage_normalization(draft)
    setup.apply_normalization()
    setup.set_deduplication(SOURCE, DeduplicationConfig(True, DuplicateBasis.KEY, (key,)))
    assert any("tokens overlap" in check.message for check in setup.assess().checks)
    valid = draft.with_column(SOURCE, key, ColumnRules(conversion=NumericRules(target="Integer")))
    setup.stage_normalization(valid)
    setup.apply_normalization()
    assert any(
        check.status is CheckStatus.PENDING and "conversions" in check.message
        for check in setup.assess().checks
    )
    _ingest(selection, ingestion, SOURCE)
    assert setup.settings.normalization == valid
    with pytest.raises(ValueError, match="Rebind the edited"):
        setup.stage_normalization(valid.with_column(SOURCE, key, conflict))


def test_invalid_settings_rejected_structurally():
    with pytest.raises(ValueError, match="distinct numeric separators"):
        NumericRules(target="Decimal", decimal=",", separator=",")
    with pytest.raises(ValueError, match="only for Override"):
        Override[Whitespace](action=Action.DISABLE, value=Whitespace.COLLAPSE)
    with pytest.raises(ValueError, match="disjoint"):
        BooleanRules(true_numbers=("1",), false_numbers=("1.00",))


def test_normalized_dedup_collision_typed_order_and_original_diagnostics_scope():
    selection, ingestion, setup = _session()
    left = b"K,Sort\n A ,2\na,10\nB,1\n"
    _ingest(selection, ingestion, SOURCE, left)
    _ingest(selection, ingestion, TARGET, left)
    setup.schema.refresh()
    key_pair, ordinary = setup.mapping().suggestions
    setup.save_mapping(key_pair, compare=False)
    setup.save_mapping(ordinary)
    setup.set_keys((key_pair,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    original_keys = setup.keys.run()
    key, order = setup.duplicates.choices(SOURCE)
    setup.set_deduplication(
        SOURCE,
        DeduplicationConfig(
            True,
            DuplicateBasis.KEY,
            (key,),
            Retention.ORDERED,
            (OrderColumn(order, descending=True),),
        ),
    )
    setup.set_deduplication(TARGET, DeduplicationConfig(True))
    original = setup.duplicates.analyze_original(SOURCE)
    right_preview = setup.duplicates.preview(TARGET)
    assert setup.duplicates.preview(SOURCE).audit.removed == 0
    draft = NormalizationSettings(GlobalRules(trim=True, case=Case.LOWER)).with_column(
        SOURCE, order, ColumnRules(conversion=NumericRules(target="Integer"))
    )
    setup.stage_normalization(draft)
    with pytest.raises(ValueError, match="Apply or discard applicable"):
        setup.duplicates.preview(SOURCE)
    assert setup.duplicates.current_preview(TARGET) is right_preview
    setup.apply_normalization()
    preview = setup.duplicates.preview(SOURCE)
    assert preview.key_collisions == 1
    assert preview.audit.retained_ids().to_list() == [3, 4]
    assert preview.prepared.columns[0].column(order.internal_id).cells["value"].to_list() == [
        "2",
        "1E+1",
        "1",
    ]
    values = setup.duplicates.preview_normalization(SOURCE)
    assert values.evidence.reconciliation_collisions == 1
    assert setup.keys.current() is original_keys
    assert setup.duplicates.original(SOURCE) is original
    assert ingestion.get(SOURCE).dataset.values.to_series().to_list() == [" A ", "a", "B"]
    assert setup.duplicates.current_preview(TARGET) is right_preview
    for retention, survivors in ((Retention.FIRST, [2, 4]), (Retention.LAST, [3, 4])):
        setup.set_deduplication(
            SOURCE, DeduplicationConfig(True, DuplicateBasis.KEY, (key,), retention)
        )
        assert setup.duplicates.preview(SOURCE).audit.retained_ids().to_list() == survivors


def test_overlapping_strict_schema_gate_runs_before_dedup_even_under_continuation():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"Key,Value\na,10\na,bad\n")
    _ingest(selection, ingestion, TARGET, b"Key,Value\na,10\n")
    setup.set_schema(policy=SchemaPolicy.STRICT)
    setup.schema.refresh()
    k_pair, v_pair = setup.mapping().suggestions
    setup.save_mapping(k_pair)
    setup.save_mapping(v_pair)
    setup.set_keys((k_pair,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_deduplication(SOURCE, DeduplicationConfig(True, DuplicateBasis.KEY, (k_pair.source,)))
    override = ColumnRules(conversion=NumericRules(target="Integer"))
    current = (
        NormalizationSettings()
        .with_column(SOURCE, v_pair.source, override)
        .with_column(TARGET, v_pair.target, override)
    )
    setup.stage_normalization(current)
    setup.apply_normalization()
    assert any(
        check.status is CheckStatus.PENDING and "Required Strict" in check.message
        for check in setup.assess().checks
    )
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    no_removal = setup.duplicates.preview(SOURCE)
    assert no_removal.audit is None and no_removal.prepared.strict_check == "Blocked"
    assert no_removal.diagnostic.code == "STRICT_SCHEMA_CONVERSION_FAILED"
    column = no_removal.prepared.columns[0]
    detail = column.diagnostic_page(v_pair.source.internal_id, 0, 1).row(0, named=True)
    assert (detail["record_id"], detail["original"], detail["expected_type"], detail["reason"]) == (
        3,
        "bad",
        "Integer",
        "INVALID_NUMERIC_SYNTAX",
    )
    repair = ColumnRules(
        conversion=NumericRules(target="Integer"),
        nulls=Override[NullRules](action=Action.OVERRIDE, value=NullRules(literals=("bad",))),
    )
    setup.stage_normalization(current.with_column(SOURCE, v_pair.source, repair))
    setup.apply_normalization()
    okay = setup.duplicates.preview(SOURCE)
    assert okay.prepared.strict_check == "Passed" and okay.audit.retained_ids().to_list() == [2]
    _ingest(selection, ingestion, TARGET, b"Key,Value\na,12\n")
    assert setup.duplicates.current_preview(SOURCE) is None


def test_normalized_order_errors_preserve_group_and_retry_policy():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"K,Sort\na,9\na,broken\nb,10\nb,2\n")
    key, order = setup.duplicates.choices(SOURCE)
    config = DeduplicationConfig(
        True, DuplicateBasis.KEY, (key,), Retention.ORDERED, (OrderColumn(order),)
    )
    setup.set_deduplication(SOURCE, config)
    setup.stage_normalization(
        NormalizationSettings().with_column(
            SOURCE, order, ColumnRules(conversion=NumericRules(target="Integer"))
        )
    )
    setup.apply_normalization()
    strict = setup.duplicates.preview(SOURCE)
    assert strict.audit.blocked and strict.audit.removed == 0
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    assert setup.duplicates.current_preview(SOURCE) is None
    result = setup.duplicates.preview(SOURCE)
    assert result.audit.retained_ids().to_list() == [2, 3, 5]
    assert result.audit.unresolved_groups == 1


def test_reverted_normalization_edit_fences_inflight_preview(monkeypatch):
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"K,V\n A ,x\nA,y\n")
    key = setup.duplicates.choices(SOURCE)[0]
    setup.set_deduplication(SOURCE, DeduplicationConfig(True, DuplicateBasis.KEY, (key,)))
    initial = NormalizationSettings(GlobalRules(trim=True))
    setup.stage_normalization(initial)
    setup.apply_normalization()
    started, resume = Event(), Event()
    execute = duplicate_analysis.execute_plan

    def paused(*args, **kwargs):
        started.set()
        assert resume.wait(5)
        return execute(*args, **kwargs)

    monkeypatch.setattr(duplicate_analysis, "execute_plan", paused)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(setup.duplicates.preview, SOURCE)
        try:
            assert started.wait(5)
            setup.stage_normalization(NormalizationSettings())
            setup.apply_normalization()
            setup.stage_normalization(initial)
            setup.apply_normalization()
        finally:
            resume.set()
        assert pending.result(5) is None
    assert setup.duplicates.current_preview(SOURCE) is None
    assert setup.duplicates.preview(SOURCE).key_collisions == 1


def test_normalized_composite_keys_keep_failed_and_missing_components_separate():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"Group,Part\na,01\na,1\na,bad\na,N/A\na,\n")
    left, part = setup.duplicates.choices(SOURCE)
    setup.set_deduplication(SOURCE, DeduplicationConfig(True, DuplicateBasis.KEY, (left, part)))
    rules = ColumnRules(
        conversion=NumericRules(target="Integer"),
        nulls=Override[NullRules](action=Action.OVERRIDE, value=NullRules(literals=("N/A",))),
    )
    setup.stage_normalization(NormalizationSettings().with_column(SOURCE, part, rules))
    setup.apply_normalization()
    assert setup.duplicates.preview(SOURCE).audit.blocked
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    outcome = setup.duplicates.preview(SOURCE)
    assert outcome.key_collisions == 1
    assert outcome.audit.retained_ids().to_list() == [2, 4, 5, 6]
    audit = outcome.audit.page(0, 10)
    assert audit.filter(audit["conversion_failed"])["record_id"].to_list() == [4]
    assert audit.filter(audit["missing_key"])["record_id"].to_list() == [5, 6]
    cells = outcome.prepared.columns[0].column(part.internal_id).cells
    assert cells["state"].to_list()[2:] == [
        "CONVERSION_ERROR",
        "NORMALIZED_NULL",
        "ORIGINAL_NULL",
    ]
