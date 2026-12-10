"""R10 comparison rule configuration and mode validation."""

import pytest
from test_comparison_setup import _ingest, _session
from test_dataset_ingestion import SOURCE, TARGET

from diffiq.domain.comparison import CheckStatus, ComparisonMode
from diffiq.domain.comparison_rules import (
    ComparisonRules,
    PairOverrides,
    Rounding,
    RuleSettings,
    TemporalTolerance,
    TemporalUnit,
    Threshold,
)
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.normalization import (
    Action,
    ColumnRules,
    NormalizationSettings,
    NumericRules,
    Override,
)


def test_exact_config_parameters_block_invalid_values():
    for value in ("-0.1", "NaN", "1_000", "1e39", 0.1):
        with pytest.raises(ValueError):
            ComparisonRules(absolute=value)
    assert ComparisonRules(absolute="0", relative="150").relative == 150
    for value in (-1, 39, True, "2"):
        with pytest.raises(ValueError):
            Rounding(scale=value)
    assert TemporalTolerance(amount="0.001", unit=TemporalUnit.MILLISECONDS).micros == 1
    with pytest.raises(ValueError, match="microseconds"):
        TemporalTolerance(amount="0.0005", unit=TemporalUnit.MILLISECONDS)


def mapped_setup():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"Key,Amount\na,1\n")
    _ingest(selection, ingestion, TARGET, b"Key,Amount\na,2\n")
    setup.schema.refresh()
    key, amount = setup.mapping().suggestions
    setup.save_mapping(key, compare=False)
    setup.save_mapping(amount)
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    conversion = ColumnRules(conversion=NumericRules(target="Decimal"))
    normalization = NormalizationSettings().with_column(SOURCE, amount.source, conversion)
    setup.stage_normalization(normalization.with_column(TARGET, amount.target, conversion))
    setup.apply_normalization()
    return selection, ingestion, setup, key, amount


def test_version_bound_draft_override_mode_and_independent_key_role():
    selection, ingestion, setup, key, amount = mapped_setup()
    defaults = ComparisonRules(absolute="4", rounding=Rounding(scale=2))
    draft = RuleSettings(defaults).with_pair(
        amount, PairOverrides(absolute=Override[Threshold](action=Action.OVERRIDE, value="1"))
    )
    setup.stage_rules(draft)
    assert setup.settings.rules == RuleSettings()
    assert setup.assess().status is CheckStatus.BLOCKED
    setup.discard_rules()
    assert setup.rule_draft == RuleSettings()
    setup.stage_rules(draft)
    setup.apply_rules()
    rules = dict(setup.effective_rules())
    assert (
        set(rules) == {amount} and rules[amount].absolute == 1 and rules[amount].rounding.scale == 2
    )
    assert setup.settings.key.pairs == (key,)
    setup.set_mode(ComparisonMode.KEYLESS)
    with pytest.raises(ValueError, match="Keyless"):
        setup.effective_rules()
    assert setup.settings.rules == draft
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert setup.effective_rules()[0][1].absolute == 1
    setup.save_mapping(amount, compare=False, replacing=amount)
    assert setup.effective_rules() == ()
    setup.save_mapping(amount, compare=True, replacing=amount)
    _ingest(selection, ingestion, SOURCE, b"Key,Amount\na,3\n")
    with pytest.raises(ValueError, match="current mapped"):
        setup.stage_rules(draft.with_pair(amount, PairOverrides(nulls_equal=False)))
    assert setup.settings.rules == draft
    assert _session("isolated")[2].settings.rules == RuleSettings()
