"""R06 mapping checkpoint over real ingested schema evidence."""

from dataclasses import replace

import pytest
from test_comparison_setup import _ingest, _session
from test_dataset_ingestion import MANUAL, SOURCE, TARGET

from diffiq.domain.comparison import CheckStatus, ComparisonMode
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.schema import NameMatching, SchemaPolicy, TypeFinding


def _inputs(left=b"ID,X\n1,a\n", right=b"id,Y\n1,b\n"):
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, left)
    _ingest(selection, ingestion, TARGET, right)
    assert setup.schema.refresh().report is not None
    return selection, ingestion, setup


def test_suggestions_are_advisory_and_editing_preserves_choices_across_case_policy():
    _, _, setup = _inputs()
    report = setup.mapping()
    (suggestion,) = report.suggestions
    assert report.ordinary_count == 0
    assert setup.assess().status is CheckStatus.BLOCKED
    custom = ColumnPair(suggestion.source, report.target[1])
    setup.save_mapping(custom)
    setup.set_schema(name_matching=NameMatching.SENSITIVE)
    setup.schema.refresh()
    assert not setup.mapping().suggestions
    assert setup.mapping().valid[0].pair == custom
    setup.save_mapping(suggestion, replacing=custom)
    assert setup.mapping().valid[0].pair == suggestion
    setup.remove_mapping(suggestion)
    assert setup.mapping().ordinary_count == 0


def test_strict_resolution_preserves_original_findings_and_requires_ordinary_scope():
    _, _, setup = _inputs()
    setup.set_schema(policy=SchemaPolicy.STRICT)
    original = setup.schema.refresh().report
    report = setup.mapping()
    (suggestion,) = report.suggestions
    setup.save_mapping(suggestion)
    assert setup.assess().status is CheckStatus.BLOCKED
    setup.exclude_column(SOURCE, report.source[1])
    setup.exclude_column(TARGET, report.target[1])
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert setup.assess().status is CheckStatus.PENDING
    assert setup.schema.current().report is original
    assert original.source_only and original.target_only
    assert len(setup.mapping().exclusions) == 2
    setup.save_mapping(suggestion, replacing=suggestion, compare=False)
    assert setup.mapping().ordinary_count == 0
    assert setup.assess().status is CheckStatus.BLOCKED


def test_exact_duplicate_casefold_and_generated_collisions_can_be_bound_by_id():
    _, _, setup = _inputs(
        b"A,a,D,D,column_6,\n1,2,3,4,5,6\n",
        b"A,A,D,D,column_6,column_6\nx,y,z,w,5,6\n",
    )
    setup.set_schema(policy=SchemaPolicy.STRICT)
    original = setup.schema.refresh().report
    report = setup.mapping()
    assert not report.suggestions and len(original.ambiguous) == 3
    for left, right in zip(report.source, report.target, strict=True):
        setup.save_mapping(ColumnPair(left, right))
    assert setup.mapping().ordinary_count == 6
    assert setup.mapping().unresolved == ()
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert setup.assess().status is CheckStatus.PENDING
    assert original.source[-1].descriptor.generated
    assert any(finding is TypeFinding.DIFFERENT for _, finding in setup.mapping().type_findings)


def test_conflicting_edits_and_invalid_endpoints_are_atomic():
    _, _, setup = _inputs()
    left, right = setup.mapping().source, setup.mapping().target
    pair = ColumnPair(left[0], right[0])
    setup.save_mapping(pair)
    settings = setup.settings
    for candidate in (
        ColumnPair(left[1], right[0]),
        ColumnPair(left[0], right[1]),
        ColumnPair(replace(left[1], internal_id="unknown"), right[1]),
    ):
        with pytest.raises(ValueError):
            setup.save_mapping(candidate)
    with pytest.raises(ValueError):
        setup.exclude_column(SOURCE, left[0])
    assert setup.settings is settings
    setup.exclude_column(SOURCE, left[1])
    with pytest.raises(ValueError, match="Remove the unmatched"):
        setup.save_mapping(ColumnPair(left[1], right[1]))


@pytest.mark.parametrize("transition", ["replace", "reingest"])
def test_stale_binding_requires_explicit_rebinding(transition):
    selection, ingestion, setup = _inputs()
    (old,) = setup.mapping().suggestions
    setup.save_mapping(old)
    if transition == "replace":
        _ingest(selection, ingestion, SOURCE, b"ID,X\n3,c\n")
    else:
        ingestion.set_draft(SOURCE, replace(MANUAL, footer_rows=1))
        assert setup.mapping().valid[0].pair == old
        assert setup.assess().status is CheckStatus.BLOCKED
        ingestion.apply_and_reingest(SOURCE)
    assert setup.settings.mapping.mapped[0].pair == old
    setup.schema.refresh()
    assert setup.mapping().invalid[0].pair == old
    with pytest.raises(ValueError, match="current datasets"):
        setup.save_mapping(old, replacing=old)
    (new,) = setup.mapping().suggestions
    assert new.source.version != old.source.version and new.target == old.target
    setup.save_mapping(new, replacing=old)
    assert not setup.mapping().invalid and setup.mapping().valid[0].pair == new
