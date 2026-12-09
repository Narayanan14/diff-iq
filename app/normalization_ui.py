"""Streamlit rule editors and scoped prepared-value evidence for R09."""

from dataclasses import replace
from math import ceil
from typing import cast

import polars as pl
import streamlit as st

from diffiq.domain.duplicates import PreparationErrorPolicy
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.normalization import (
    Action,
    BooleanPreset,
    BooleanRules,
    Case,
    ColumnRules,
    Conversion,
    GlobalRules,
    Grouping,
    NullRules,
    NumericRules,
    Override,
    TemporalRules,
    UnicodeForm,
    Whitespace,
)
from diffiq.domain.normalization_prepare import PreparedDataset
from diffiq.domain.profiling import original_value
from diffiq.domain.sources import Side
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.normalization_analysis import PreparationEvidence


def _pick[T](label: str, items: list[T], current: T, key: str) -> T:
    selected = st.selectbox(
        label,
        items,
        index=items.index(current),
        key=key,
        format_func=lambda item: "Off" if item is None else str(item),
    )
    return current if selected is None and None not in items else cast(T, selected)


def _label(column: ColumnBinding) -> str:
    return f"{column.position}. {column.label[:120]}"


def _lines(label: str, values: tuple[str, ...], key: str) -> tuple[str, ...]:
    return tuple(st.text_area(label, "\n".join(values), key=key, max_chars=8192).splitlines())


def _nulls(saved: NullRules | None, key: str) -> NullRules:
    saved = saved or NullRules()
    return NullRules(
        literals=_lines("Literal null tokens, one per line", saved.literals, key + "_tokens"),
        empty=st.checkbox("Recognize empty strings as null", saved.empty, key=key + "_empty"),
        whitespace_only=st.checkbox(
            "Recognize whitespace-only strings as null",
            saved.whitespace_only,
            key=key + "_whitespace",
        ),
        transformed=st.checkbox(
            "Match literal tokens after string transformations",
            saved.transformed,
            key=key + "_transformed",
        ),
    )


def _global_form(setup: ComparisonSetup, prefix: str) -> None:
    draft = setup.normalization_draft
    saved = draft.defaults
    with st.form(prefix + "_global_form"):
        unicode = _pick(
            "Global Unicode form", [None, *UnicodeForm], saved.unicode, prefix + "_unicode"
        )
        trim = st.checkbox("Global trim whitespace", saved.trim, key=prefix + "_trim")
        whitespace = _pick(
            "Global whitespace handling", [None, *Whitespace], saved.whitespace, prefix + "_spaces"
        )
        case = _pick("Global case", [None, *Case], saved.case, prefix + "_case")
        enabled = st.checkbox(
            "Enable global null rules", saved.nulls is not None, key=prefix + "_null"
        )
        try:
            nulls = _nulls(saved.nulls, prefix + "_gnulls")
        except ValueError as error:
            st.error(str(error))
            st.form_submit_button("Stage global normalization")
            return
        if st.form_submit_button("Stage global normalization"):
            try:
                setup.stage_normalization(
                    replace(
                        draft,
                        defaults=GlobalRules(
                            unicode=unicode,
                            trim=trim,
                            whitespace=whitespace,
                            case=case,
                            nulls=nulls if enabled else None,
                        ),
                    )
                )
                st.rerun()
            except ValueError as error:
                st.error(str(error))


def _option[T](label: str, values: list[T], saved: Override[T], key: str) -> T | Action:
    items: list[T | Action] = [Action.INHERIT, Action.DISABLE, *values]
    current: T | Action = saved.value if saved.value is not None else saved.action
    return _pick(label, items, current, key)


def _override[T](model: type[Override[T]], option: T | Action) -> Override[T]:
    if isinstance(option, Action):
        return model(action=option)
    return model(action=Action.OVERRIDE, value=option)


def _conversion(target: str, saved: Conversion | None, key: str) -> Conversion | None:
    if target in ("Integer", "Decimal"):
        numeric = saved if isinstance(saved, NumericRules) else NumericRules(target="Integer")
        return NumericRules(
            target="Integer" if target == "Integer" else "Decimal",
            decimal=st.text_input(
                "Decimal separator", numeric.decimal, key=key + "_decimal", max_chars=1
            ),
            separator=st.text_input(
                "Grouping separator (optional)",
                numeric.separator or "",
                key=key + "_separator",
                max_chars=1,
            )
            or None,
            grouping=_pick(
                "Grouping convention", list(Grouping), numeric.grouping, key + "_grouping"
            ),
            scientific=st.checkbox(
                "Allow scientific notation", numeric.scientific, key=key + "_scientific"
            ),
        )
    if target in ("Date", "Datetime"):
        temporal = saved if isinstance(saved, TemporalRules) else TemporalRules(target="Date")
        return TemporalRules(
            target="Date" if target == "Date" else "Datetime",
            format=st.text_input(
                "Explicit input format (optional)",
                temporal.format or "",
                key=key + "_format",
                max_chars=80,
            )
            or None,
            source_zone=st.text_input(
                "Source timezone for naive values (optional)",
                temporal.source_zone or "",
                key=key + "_source_zone",
                max_chars=80,
            )
            or None,
            target_zone=st.text_input(
                "Target timezone", temporal.target_zone, key=key + "_target_zone", max_chars=80
            ),
            as_instant=st.checkbox(
                "Require instant interpretation", temporal.as_instant, key=key + "_instant"
            ),
        )
    if target == "Boolean":
        boolean = saved if isinstance(saved, BooleanRules) else BooleanRules()
        return BooleanRules.model_validate(
            {
                "preset": _pick(
                    "Boolean preset", list(BooleanPreset), boolean.preset, key + "_preset"
                ),
                "true_tokens": _lines("True text tokens", boolean.true_tokens, key + "_true"),
                "false_tokens": _lines("False text tokens", boolean.false_tokens, key + "_false"),
                "ignore_case": st.checkbox(
                    "Boolean tokens ignore case", boolean.ignore_case, key=key + "_ignore"
                ),
                "true_numbers": _lines(
                    "True native numeric tokens",
                    tuple(map(str, boolean.true_numbers)),
                    key + "_true_n",
                ),
                "false_numbers": _lines(
                    "False native numeric tokens",
                    tuple(map(str, boolean.false_numbers)),
                    key + "_false_n",
                ),
            }
        )
    return None


def _column_form(setup: ComparisonSetup, prefix: str) -> None:
    side = _pick("Normalization side", list(Side), Side.SOURCE, prefix + "_side")
    choices = setup.duplicates.choices(side)
    if not choices:
        st.caption("Ingest this dataset to edit column overrides.")
        return
    column = st.selectbox(
        "Normalization column", choices, format_func=_label, key=f"{prefix}_{side}_col"
    )
    if column is None:
        return
    draft = setup.normalization_draft
    saved = next(
        (entry.rules for entry in draft.overrides if entry.side is side and entry.column == column),
        ColumnRules(),
    )
    base = f"{prefix}_{side}_{column.version}_{column.internal_id}"
    target = _pick(
        "Conversion type",
        ["No conversion", "Integer", "Decimal", "Date", "Datetime", "Boolean"],
        saved.conversion.target if saved.conversion else "No conversion",
        base + "_conversion",
    )
    with st.form(base + "_column_form_" + target):
        unicode = _option(
            "Column Unicode form", list(UnicodeForm), saved.unicode, base + "_unicode"
        )
        trim = _option("Column trim whitespace", [True, False], saved.trim, base + "_trim")
        spaces = _option(
            "Column whitespace handling", list(Whitespace), saved.whitespace, base + "_spaces"
        )
        case = _option("Column case", list(Case), saved.case, base + "_case")
        null_action = _pick("Column null rules", list(Action), saved.nulls.action, base + "_null")
        try:
            nulls = _nulls(saved.nulls.value, base + "_nulls")
            conversion = _conversion(target, saved.conversion, base + "_" + target)
        except ValueError as error:
            st.error(str(error))
            st.form_submit_button("Stage column normalization")
            return
        if st.form_submit_button("Stage column normalization"):
            try:
                rules = ColumnRules(
                    unicode=_override(Override[UnicodeForm], unicode),
                    trim=_override(Override[bool], trim),
                    whitespace=_override(Override[Whitespace], spaces),
                    case=_override(Override[Case], case),
                    nulls=Override[NullRules](
                        action=null_action, value=nulls if null_action is Action.OVERRIDE else None
                    ),
                    conversion=conversion,
                )
                setup.stage_normalization(draft.with_column(side, column, rules))
                st.rerun()
            except ValueError as error:
                st.error(str(error))


def _editor_generation() -> str:
    return "normalization_" + str(st.session_state.get("normalization_editor_generation", 0))


def show_normalization(setup: ComparisonSetup) -> None:
    st.subheader("Normalization")
    policy = setup.settings.duplicates.errors
    selected = _pick(
        "Conversion and preparation errors",
        list(PreparationErrorPolicy),
        policy,
        "preparation_failure_policy",
    )
    if selected != policy:
        setup.set_preparation_error_policy(selected)
    prefix = _editor_generation()
    with st.expander("Normalization settings"):
        _global_form(setup, prefix)
        _column_form(setup, prefix)
        draft = setup.normalization_draft
        for entry in draft.overrides:
            if entry.column not in setup.duplicates.choices(entry.side):
                st.text(f"Stale {entry.side} override · {_label(entry.column)}")
                if st.button(
                    "Remove stale override",
                    key=f"remove_norm_{entry.side}_{entry.column.version}_{entry.column.internal_id}",
                ):
                    setup.stage_normalization(
                        draft.with_column(entry.side, entry.column, ColumnRules())
                    )
                    st.rerun()
        unapplied = draft != setup.settings.normalization
        if unapplied:
            st.info("Normalization changes are staged.")
        actions = st.columns(2)
        if actions[0].button("Apply normalization changes", disabled=not unapplied):
            try:
                setup.apply_normalization()
                st.rerun()
            except ValueError as error:
                st.error(str(error))
        if actions[1].button("Discard normalization changes", disabled=not unapplied):
            setup.discard_normalization()
            st.session_state["normalization_editor_generation"] = (
                st.session_state.get("normalization_editor_generation", 0) + 1
            )
            st.rerun()
        _show_effective(setup)
    for side, container in zip(Side, st.columns(2), strict=True):
        with container:
            if st.button(
                f"Preview {side.value.lower()} normalization",
                disabled=not setup.duplicates.choices(side),
            ):
                try:
                    setup.duplicates.preview_normalization(side)
                except ValueError as error:
                    st.error(str(error))
            study = setup.duplicates.current_normalization(side)
            if study is not None:
                if study.diagnostic is not None:
                    st.error(study.diagnostic.message)
                if study.blocked:
                    st.error("Normalization preparation is blocked. Review the column diagnostics.")
                if study.evidence is not None:
                    show_preparation(study.evidence, f"normal_{side}_{study.revision}")


def _show_effective(setup: ComparisonSetup) -> None:
    for side in Side:
        try:
            active = setup.normalization_rules(side)
        except ValueError as error:
            st.warning(str(error))
            continue
        effective = [
            {
                "Column": _label(rule.column),
                "Roles": [role.value for role in rule.roles],
                "Operations": rule.string.model_dump(mode="json", exclude_defaults=True),
                "Conversion": rule.conversion.model_dump(mode="json", exclude_defaults=True)
                if rule.conversion
                else None,
            }
            for rule in active
            if rule.changes_values
        ]
        if effective:
            st.text(f"{side} effective normalization")
            st.json(effective, expanded=False)


def show_preparation(evidence: PreparationEvidence, key: str) -> None:
    st.text(f"Prepared cells with failures {evidence.failed_cells:,}")
    if evidence.strict_check != "Not applicable":
        st.text(f"Required Strict schema conversions · {evidence.strict_check}")
    if evidence.reconciliation_collisions:
        st.warning(
            f"Pre-removal reconciliation-key collision groups {evidence.reconciliation_collisions:,}"
        )
    for prepared in evidence.columns:
        if prepared.columns:
            _show_prepared_columns(prepared, key)


def _original_display(value: object) -> str:
    item = original_value(value)
    if item is None:
        return "NULL"
    text = str(item.value)
    return text if len(text) <= 256 else text[:256] + "… [display shortened]"


def _show_prepared_columns(prepared: PreparedDataset[object], key: str) -> None:
    side = prepared.dataset.identity.side
    base = f"{key}_{side}_{prepared.version}"
    choices = tuple(item.rule.column for item in prepared.columns)
    column = st.selectbox(f"{side} prepared column", choices, format_func=_label, key=base + "_col")
    if column is None:
        return
    values = prepared.column(column.internal_id)
    if values is None:
        return
    count = values.failure_count
    st.text(
        f"{_label(column)} · Failures {count:,} · Expected {values.rule.conversion.target if values.rule.conversion else 'original kind'}"
    )
    if values.observed_formats:
        st.text("Observed formats · " + ", ".join(values.observed_formats))
    if not prepared.dataset.row_count:
        return
    errors = st.checkbox(
        "Only failed values",
        value=bool(count),
        disabled=not count,
        key=base + "_" + column.internal_id + "_errors",
    )
    page_size = 25
    rows = count if errors else prepared.dataset.row_count
    page = st.number_input(
        "Prepared values page",
        min_value=1,
        max_value=ceil(rows / page_size),
        value=1,
        key=f"{base}_{column.internal_id}_{errors}_page",
    )
    offset = (page - 1) * page_size
    if errors:
        detail = prepared.diagnostic_page(column.internal_id, offset, page_size)
    else:
        detail = (
            prepared.dataset.lineage.slice(offset, page_size)
            .hstack(
                values.cells.select("kind", "value", "state", "reason").slice(offset, page_size)
            )
            .with_columns(
                prepared.dataset.values[column.internal_id]
                .slice(offset, page_size)
                .alias("original")
            )
        )
    detail = detail.with_columns(
        pl.Series("original", [_original_display(item) for item in detail["original"]])
    )
    if "value" in detail.columns:
        detail = detail.with_columns(
            pl.when(pl.col("value").str.len_chars() > 256)
            .then(pl.col("value").str.slice(0, 256) + pl.lit("… [display shortened]"))
            .otherwise("value")
            .alias("value")
        )
    st.dataframe(detail, hide_index=True, width="stretch")
