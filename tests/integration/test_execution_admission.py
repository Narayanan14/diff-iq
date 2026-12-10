"""R11-AC-001 and R07-AC-003: real-input admission and immutable execution basis."""

from dataclasses import FrozenInstanceError, replace

import pytest
from test_comparison_probe import pinned_inputs
from test_comparison_setup import _ingest

from diffiq.domain.comparison import CheckStatus, ComparisonMode
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.normalization import ColumnRules, NormalizationSettings, TemporalRules
from diffiq.domain.normalization_prepare import NormalizationLimits
from diffiq.domain.schema import SchemaPolicy
from diffiq.domain.sources import Side


def test_excluded_text_date_key_is_blocked_until_explicit_compatible_conversion():
    _, _, setup, amount, day = pinned_inputs()
    setup.stage_normalization(NormalizationSettings())
    setup.apply_normalization()
    setup.set_schema(policy=SchemaPolicy.STRICT)
    setup.schema.refresh()
    setup.save_mapping(day, replacing=day, compare=False)
    setup.set_keys((day,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    assert setup.assess().status is CheckStatus.BLOCKED
    rejected = setup.admit_execution()
    assert rejected.plan is None
    assert any("Day / Day requires compatible" in item.message for item in rejected.diagnostics)

    setup.stage_normalization(
        NormalizationSettings().with_column(
            Side.SOURCE, day.source, ColumnRules(conversion=TemporalRules(target="Date"))
        )
    )
    assert setup.admit_execution().plan is None
    setup.apply_normalization()
    setup.set_keys((day,), invalid_policy=InvalidKeyPolicy.STRICT)
    plan = setup.admit_execution().plan
    assert plan is not None
    assert plan.assessment.status is CheckStatus.PENDING
    assert plan.keys == (day,)
    assert tuple(pair for pair, _ in plan.rules) == (amount,)
    assert plan.required_conversions[0].pair == day
    assert setup.admit_execution().diagnostics[0].code == "EXECUTION_ACTIVE"
    with pytest.raises(FrozenInstanceError):
        setattr(plan, "keys", ())


def test_composite_current_mapping_version_and_dormant_role():
    selection, ingestion, setup, amount, day = pinned_inputs()
    setup.save_mapping(day, replacing=day, compare=False)
    setup.set_keys((day, amount), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    plan = setup.admit_execution().plan
    assert plan is not None and plan.keys == (day, amount)
    assert setup.execution_is_current(plan)
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert not setup.execution_is_current(plan)
    setup.set_mode(ComparisonMode.KEY_BASED)
    assert not setup.execution_is_current(plan)
    setup.release_execution(plan)
    assert setup.admit_execution(plan.assessment.basis).diagnostics[0].code == "STALE_SETUP"

    setup.set_mode(ComparisonMode.ROW_POSITION)
    current = setup.admit_execution().plan
    assert current is not None and current.keys == ()
    assert setup.settings.key.pairs == (day, amount)
    assert not setup.execution_is_current(replace(current))
    setup.release_execution(plan)
    assert setup.execution_is_current(current)
    _ingest(selection, ingestion, Side.SOURCE, b"Amount,Day\n1,2026-04-01\n")
    assert not setup.execution_is_current(current)
    assert current.source.original.row_count == 4
    setup.release_execution(current)
    setup.schema.refresh()
    assert setup.admit_execution().plan is None  # Old mappings remain bound to the old version.


def test_admission_resource_and_session_boundaries():
    _, _, bounded, _, _ = pinned_inputs(normalization_limits=NormalizationLimits(component_cells=1))
    bounded.set_mode(ComparisonMode.ROW_POSITION)
    assert bounded.admit_execution().diagnostics[0].code == "EXECUTION_LIMIT"
    _, _, other, _, _ = pinned_inputs()
    other.set_mode(ComparisonMode.ROW_POSITION)
    plan = other.admit_execution().plan
    assert plan is not None and not bounded.execution_is_current(plan)
    assert bounded.admit_execution(plan.assessment.basis).diagnostics[0].code == "STALE_SETUP"
