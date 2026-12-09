"""R04 comparison settings, prerequisites and version fences."""

from dataclasses import replace

import pytest
from test_dataset_ingestion import MANUAL, SOURCE, TARGET, make_session, select

from diffiq.domain.comparison import CheckStatus, ComparisonMode, ModeValidationEvidence
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.dataset_ingestion import AttemptStatus


def _session(owner="comparison-owner"):
    selection, ingestion, _ = make_session(owner=owner)
    return selection, ingestion, ComparisonSetup(owner, selection, ingestion)


def _ingest(selection, ingestion, side, content=b"A,B\n1,2\n3,4\n"):
    select(selection, side, content)
    ingestion.set_draft(side, MANUAL)
    assert ingestion.ingest(side).status is AttemptStatus.SUCCEEDED


def test_default_mode_stable_identifiers_revision_and_session_isolation():
    _, _, setup = _session()
    _, _, other = _session("independent-owner")
    initial = setup.settings
    assert initial.mode is ComparisonMode.KEY_BASED and initial.revision == 0
    assert setup.set_mode("row_position").mode is ComparisonMode.ROW_POSITION
    assert setup.settings.revision == 1
    assert setup.set_mode(ComparisonMode.ROW_POSITION) is setup.settings
    assert setup.settings.revision == 1
    assert setup.set_mode("keyless").mode is ComparisonMode.KEYLESS
    assert setup.settings.revision == 2
    with pytest.raises(ValueError):
        setup.set_mode("fuzzy")
    assert setup.settings.revision == 2
    assert other.settings == initial


def test_ingestion_and_comparison_readiness_use_independent_evidence():
    selection, ingestion, setup = _session()
    assert setup.assess().status is CheckStatus.BLOCKED
    _ingest(selection, ingestion, SOURCE)
    _ingest(selection, ingestion, TARGET)
    assert ingestion.ready
    pending = setup.assess()
    assert pending.status is CheckStatus.PENDING
    assert any(
        "mappings" in check.message and check.status is CheckStatus.PENDING
        for check in pending.checks
    )
    assert setup.schema.refresh().report is not None
    assert setup.assess().status is CheckStatus.BLOCKED
    pair = setup.mapping().suggestions[0]
    setup.save_mapping(pair)
    assert setup.assess().status is CheckStatus.BLOCKED
    setup.set_keys((pair,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    keyed = ModeValidationEvidence(setup.assess().basis, rules_valid=True)
    assert setup.assess(keyed).status is CheckStatus.PASSED
    setup.save_mapping(pair, replacing=pair, compare=False)
    assert setup.assess().status is CheckStatus.BLOCKED
    setup.save_mapping(pair, replacing=pair)
    assert (
        setup.assess(replace(keyed, basis=setup.assess().basis, rules_valid=False)).status
        is CheckStatus.BLOCKED
    )

    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert setup.assess(keyed).status is CheckStatus.PENDING
    position = replace(keyed, basis=setup.assess().basis, keys_valid=False)
    assert setup.assess(position).status is CheckStatus.PASSED
    assert all("keys" not in check.message for check in setup.assess(position).checks)

    setup.set_mode(ComparisonMode.KEYLESS)
    keyless = replace(position, basis=setup.assess().basis)
    assert setup.assess(keyless).status is CheckStatus.PENDING
    valid = replace(
        keyless, numeric_tolerance_enabled=False, temporal_tolerance_enabled=False, nulls_equal=True
    )
    assert setup.assess(valid).status is CheckStatus.PASSED
    for configured in (
        replace(valid, numeric_tolerance_enabled=True),
        replace(valid, temporal_tolerance_enabled=True),
        replace(valid, nulls_equal=False),
    ):
        assert setup.assess(configured).status is CheckStatus.BLOCKED
    conflict = replace(
        valid, numeric_tolerance_enabled=True, temporal_tolerance_enabled=True, nulls_equal=False
    )
    blocked = [
        check.message
        for check in setup.assess(conflict).checks
        if check.status is CheckStatus.BLOCKED
    ]
    assert blocked == [
        "Disable numeric tolerance for keyless comparison.",
        "Disable temporal tolerance for keyless comparison.",
        "Enable null-to-null equality for keyless comparison.",
    ]
    assert conflict.numeric_tolerance_enabled and conflict.temporal_tolerance_enabled
    assert conflict.nulls_equal is False

    setup.set_mode(ComparisonMode.KEY_BASED)
    assert setup.settings.key.pairs == (pair,)
    assert setup.assess(keyed).status is CheckStatus.PENDING
    setup.set_keys((), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    assert setup.assess().status is CheckStatus.BLOCKED


@pytest.mark.parametrize("side", [SOURCE, TARGET])
@pytest.mark.parametrize("transition", ["replace", "remove", "reingest", "failed_apply"])
def test_dataset_transitions_preserve_settings_and_reject_old_validation(side, transition):
    selection, ingestion, setup = _session()
    for current in (SOURCE, TARGET):
        _ingest(selection, ingestion, current)
    other = TARGET if side is SOURCE else SOURCE
    unaffected = ingestion.get(other).dataset
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert setup.schema.refresh().report is not None
    setup.save_mapping(setup.mapping().suggestions[0])
    settings = setup.settings
    previous = setup.assess().basis
    evidence = ModeValidationEvidence(previous, mappings_valid=True, rules_valid=True)
    assert setup.schema.refresh().report is not None
    assert setup.assess(evidence).status is CheckStatus.PASSED

    if transition == "replace":
        _ingest(selection, ingestion, side, b"NewA,NewB\n5,6\n")
    elif transition == "remove":
        selection.remove(side)
    else:
        footer = 1 if transition == "reingest" else 100
        ingestion.set_draft(side, replace(MANUAL, footer_rows=footer))
        draft = setup.assess(evidence)
        assert draft.basis == previous
        assert draft.status is CheckStatus.BLOCKED
        attempt = ingestion.apply_and_reingest(side)
        expected = AttemptStatus.SUCCEEDED if transition == "reingest" else AttemptStatus.FAILED
        assert attempt.status is expected

    current = setup.assess(evidence)
    assert setup.settings is settings
    assert current.basis != previous
    assert ingestion.get(other).dataset is unaffected
    expected_status = (
        CheckStatus.PENDING if transition in ("replace", "reingest") else CheckStatus.BLOCKED
    )
    assert current.status is expected_status
    assert any(
        "mappings" in check.message and check.status is CheckStatus.PENDING
        for check in current.checks
    )


def test_unbound_evidence_cannot_cross_sessions():
    _, _, setup = _session()
    _, _, other = _session("second-owner")
    setup.set_mode(ComparisonMode.KEYLESS)
    other.set_mode(ComparisonMode.KEYLESS)
    supplied = ModeValidationEvidence(setup.assess().basis, numeric_tolerance_enabled=True)
    assert any("Disable numeric" in check.message for check in setup.assess(supplied).checks)
    assert all("Disable numeric" not in check.message for check in other.assess(supplied).checks)
