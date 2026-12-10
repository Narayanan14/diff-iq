"""Streamlit settings and prescribed-cell diagnostics for comparison rules."""

from collections.abc import Callable
from dataclasses import replace

import streamlit as st

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_operands import ComparisonOperand
from diffiq.domain.comparison_rules import (
    Combination,
    ComparisonRules,
    PairOverrides,
    Rounding,
    RoundingMode,
    TemporalTolerance,
    TemporalUnit,
    Threshold,
    threshold,
)
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.normalization import Action, Override
from diffiq.domain.sources import Side
from diffiq.services.comparison_probe import ComparisonProbe
from diffiq.services.comparison_setup import ComparisonSetup

_INHERIT = "Inherit"


def _label(pair: ColumnPair) -> str:
    return f"{pair.source.position}. {pair.source.label[:90]} → {pair.target.position}. {pair.target.label[:90]}"


def _select[T](label: str, values: list[T], selected: T, key: str) -> T:
    return st.selectbox(label, values, index=values.index(selected), key=key) or selected


def _initial[T](setting: Override[T], format_value: Callable[[T], str]) -> str:
    if setting.action is Action.INHERIT:
        return _INHERIT
    return "" if setting.value is None else format_value(setting.value)


def _resolve[T](model: type[Override[T]], value: str, parse: Callable[[str], T]) -> Override[T]:
    if value == _INHERIT:
        return model()
    if value == "":
        return model(action=Action.DISABLE)
    return model(action=Action.OVERRIDE, value=parse(value))


def _rounding(scale: str, convention: RoundingMode) -> Rounding:
    if not scale.isascii() or not scale.isdecimal():
        raise ValueError("Enter a whole rounding scale from 0 to 38.")
    return Rounding(scale=int(scale), convention=convention)


def _edit_global(setup: ComparisonSetup, prefix: str) -> None:
    defaults = setup.rule_draft.defaults
    with st.form(prefix + "_global"):
        scale = st.text_input(
            "Global rounding scale",
            "" if defaults.rounding is None else str(defaults.rounding.scale),
            max_chars=2,
            help="Leave blank to disable.",
        )
        convention = _select(
            "Global rounding convention",
            list(RoundingMode),
            defaults.rounding.convention if defaults.rounding else RoundingMode.HALF_EVEN,
            prefix + "_convention",
        )
        absolute = st.text_input(
            "Global absolute tolerance",
            "" if defaults.absolute is None else str(defaults.absolute),
            max_chars=256,
        )
        relative = st.text_input(
            "Global relative tolerance (%)",
            "" if defaults.relative is None else str(defaults.relative),
            max_chars=256,
        )
        temporal = st.text_input(
            "Global temporal tolerance",
            str(defaults.temporal.amount) if defaults.temporal else "",
            max_chars=256,
        )
        unit = _select(
            "Global temporal unit",
            list(TemporalUnit),
            defaults.temporal.unit if defaults.temporal else TemporalUnit.DAYS,
            prefix + "_unit",
        )
        combination = _select(
            "Global combination", list(Combination), defaults.combination, prefix + "_combination"
        )
        nulls = st.checkbox("Global null equality", defaults.nulls_equal, key=prefix + "_nulls")
        if st.form_submit_button("Stage global comparison rules"):
            try:
                rules = ComparisonRules.model_validate(
                    {
                        "rounding": _rounding(scale, convention) if scale else None,
                        "absolute": absolute or None,
                        "relative": relative or None,
                        "temporal": {"amount": temporal, "unit": unit} if temporal else None,
                        "combination": combination,
                        "nulls_equal": nulls,
                    }
                )
                setup.stage_rules(replace(setup.rule_draft, defaults=rules))
                st.rerun()
            except ValueError as error:
                st.error(str(error))


def _edit_pair(setup: ComparisonSetup, pair: ColumnPair, prefix: str) -> None:
    saved = next(
        (item.overrides for item in setup.rule_draft.pairs if item.pair == pair), PairOverrides()
    )
    key = f"{prefix}_{pair.source.version}_{pair.source.internal_id}_{pair.target.version}_{pair.target.internal_id}"
    st.caption(
        "Enter Inherit to use the global setting. Leave a field blank to disable that operation."
    )
    with st.form(key + "_override"):
        scale = st.text_input(
            "Pair rounding scale",
            _initial(saved.rounding, lambda value: str(value.scale)),
            max_chars=7,
        )
        convention = _select(
            "Pair rounding convention",
            list(RoundingMode),
            saved.rounding.value.convention if saved.rounding.value else RoundingMode.HALF_EVEN,
            key + "_convention",
        )
        absolute = st.text_input(
            "Pair absolute tolerance", _initial(saved.absolute, str), max_chars=256
        )
        relative = st.text_input(
            "Pair relative tolerance (%)", _initial(saved.relative, str), max_chars=256
        )
        temporal = st.text_input(
            "Pair temporal tolerance",
            _initial(saved.temporal, lambda value: str(value.amount)),
            max_chars=256,
        )
        unit = _select(
            "Pair temporal unit",
            list(TemporalUnit),
            saved.temporal.value.unit if saved.temporal.value else TemporalUnit.DAYS,
            key + "_unit",
        )
        combination = _select(
            "Pair combination",
            [_INHERIT, *Combination],
            saved.combination or _INHERIT,
            key + "_combine",
        )
        nulls = _select(
            "Pair null equality",
            [_INHERIT, "Enabled", "Disabled"],
            _INHERIT
            if saved.nulls_equal is None
            else "Enabled"
            if saved.nulls_equal
            else "Disabled",
            key + "_nulls",
        )
        if st.form_submit_button("Stage pair comparison rules"):
            try:
                rules = PairOverrides(
                    rounding=_resolve(
                        Override[Rounding], scale, lambda value: _rounding(value, convention)
                    ),
                    absolute=_resolve(Override[Threshold], absolute, threshold),
                    relative=_resolve(Override[Threshold], relative, threshold),
                    temporal=_resolve(
                        Override[TemporalTolerance],
                        temporal,
                        lambda value: TemporalTolerance.model_validate(
                            {"amount": value, "unit": unit}
                        ),
                    ),
                    combination=None if combination == _INHERIT else Combination(combination),
                    nulls_equal=None if nulls == _INHERIT else nulls == "Enabled",
                )
                setup.stage_rules(setup.rule_draft.with_pair(pair, rules))
                st.rerun()
            except (ArithmeticError, ValueError) as error:
                st.error(
                    "Enter a valid exact tolerance."
                    if isinstance(error, ArithmeticError)
                    else str(error)
                )


def _display(value: object) -> str:
    if value is None:
        return "—"
    text = str(value)
    return text if len(text) <= 256 else text[:256] + "… [display shortened]"


def _view(item: ComparisonOperand) -> dict[str, object]:
    return {
        "Record ID": item.record_id,
        "Original": _display(item.original.value if item.original else None),
        "Normalized": _display(item.prepared_value),
        "State": item.state.value,
        "Reason": item.reason,
        "Normalization rules": item.normalization.string.model_dump(
            mode="json", exclude_defaults=True
        )
        if item.normalization
        else {},
        "Conversion": item.normalization.conversion.model_dump(mode="json", exclude_defaults=True)
        if item.normalization and item.normalization.conversion
        else None,
    }


def _show_probe(probe: ComparisonProbe) -> None:
    result = probe.result
    st.text(result.outcome.value)
    st.text(result.explanation)
    st.json(
        {
            "Source": _view(result.source),
            "Target": _view(result.target),
            "Original locators": probe.locators(),
            "Rules": result.rules.model_dump(mode="json", exclude_none=True),
            "Rounded values": [str(item) for item in result.rounded] if result.rounded else None,
            "Unrounded difference": _display(result.difference),
            "Difference unit": result.difference_unit,
            "Relative difference (%)": _display(result.relative_percent),
            "Tolerance checks": dict(result.checks),
        },
        expanded=False,
    )


def _probe(setup: ComparisonSetup, effective: dict[ColumnPair, ComparisonRules]) -> None:
    counts = tuple(setup.probe_rows(side) for side in Side)
    if setup.settings.mode is ComparisonMode.KEYLESS or not effective or not all(counts):
        return
    panel = st.expander("Evaluate selected values", key="r10_probe_open", on_change="rerun")
    if not panel.open:
        return
    with panel:
        pair = st.selectbox("Evaluation pair", tuple(effective), format_func=_label)
        rows = tuple(
            st.number_input(f"{side.value} ingested row", min_value=1, max_value=count, value=1) - 1
            for side, count in zip(Side, counts, strict=True)
        )
        if pair is None:
            return
        positions = (rows[0], rows[1])
        if st.button("Evaluate cells"):
            try:
                setup.compare_values(pair, positions)
            except ValueError as error:
                st.error(str(error))
        result = setup.current_probe(pair, positions)
        if result is not None:
            _show_probe(result)


def show_comparison_rules(setup: ComparisonSetup) -> None:
    generation = st.session_state.get("comparison_editor_generation", 0)
    prefix = f"comparison_rules_{generation}"
    panel = st.expander("Comparison rule settings", key="r10_editor_open", on_change="rerun")
    if panel.open:
        with panel:
            _edit_global(setup, prefix)
            report = setup.mapping()
            pairs = tuple(item.pair for item in report.valid) if report is not None else ()
            if pairs:
                pair = st.selectbox(
                    "Mapped pair for comparison overrides",
                    pairs,
                    format_func=_label,
                    key=prefix + "_pair",
                )
                if pair is not None:
                    _edit_pair(setup, pair, prefix)
            for i, item in enumerate(setup.rule_draft.pairs):
                if item.pair not in pairs:
                    st.text("Stale comparison override · " + _label(item.pair))
                    if st.button("Remove stale comparison override", key=f"{prefix}_remove_{i}"):
                        setup.stage_rules(setup.rule_draft.with_pair(item.pair, PairOverrides()))
                        st.rerun()
            changed = setup.rule_draft != setup.settings.rules
            if changed:
                st.info("Comparison rule changes are staged.")
            apply, discard = st.columns(2)
            if apply.button("Apply comparison rules", disabled=not changed):
                try:
                    setup.apply_rules()
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
            if discard.button("Discard comparison rules", disabled=not changed):
                setup.discard_rules()
                st.session_state["comparison_editor_generation"] = generation + 1
                st.rerun()
    try:
        effective = dict(setup.effective_rules())
    except ValueError as error:
        if panel.open:
            panel.warning(str(error))
        return
    if panel.open and effective:
        panel.json(
            {
                _label(pair): rules.model_dump(mode="json", exclude_none=True)
                for pair, rules in effective.items()
            },
            expanded=False,
        )
    _probe(setup, effective)
