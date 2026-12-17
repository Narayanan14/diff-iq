"""Shared controls and evidence formatting for the investigation sections."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
from math import floor
from typing import Any, Literal, cast

import polars as pl
import streamlit as st
from streamlit.elements.arrow import DataframeState

from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.comparison_operands import ComparisonOperand, Domain, decode_semantic
from diffiq.domain.comparison_rules import MICROS_PER_DAY
from diffiq.domain.mapping import ColumnBinding, ColumnPair
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.services.investigation_evidence import RecordRef
from diffiq.services.investigation_pairs import (
    KeyComponent,
    OperandPreview,
    ProjectionPage,
    ValuePreview,
)
from diffiq.services.investigation_queries import SortBy

type TableRow = dict[str, object]
ValueView = Literal["Original", "Prepared", "Both"]
VALUE_VIEWS: tuple[ValueView, ...] = ("Original", "Prepared", "Both")
PREFERENCES = "investigation_preferences"
CELL_LABELS = {
    Outcome.EXACT: "Exact match",
    Outcome.NORMALIZED: "Matched after normalization",
    Outcome.ROUNDED: "Matched after rounding",
    Outcome.TOLERANCE: "Within tolerance",
    Outcome.NULL: "Null match",
    Outcome.VALUE_MISMATCH: "Value mismatch",
    Outcome.NULL_MISMATCH: "Null mismatch",
    Outcome.ERROR: "Conversion error",
}
RECORD_LABELS = {
    RecordOutcome.EXACT: "Exact match",
    RecordOutcome.RULES: "Match with rules",
    RecordOutcome.MISMATCH: "Mismatch",
    RecordOutcome.ERROR: "Conversion error",
    RecordOutcome.SOURCE_ONLY: "Source only",
    RecordOutcome.TARGET_ONLY: "Target only",
    RecordOutcome.INVALID_KEY: "Invalid key",
    RecordOutcome.DUPLICATE_EXCLUDED: "Duplicate excluded",
    RecordOutcome.DUPLICATE_UNRESOLVED: "Duplicate unresolved",
    RecordOutcome.DEDUPLICATED: "Deduplicated",
}


def preferences(store: str = PREFERENCES) -> dict[str, object]:
    return cast(dict[str, object], st.session_state.setdefault(store, {}))


@dataclass(frozen=True)
class Controls:
    prefix: str
    store: str = PREFERENCES

    def child(self, name: str) -> "Controls":
        return Controls(f"{self.prefix}/{name}", self.store)

    def key(self, name: str) -> str:
        return f"{self.prefix}/{name}"

    def seed(self, name: str, value: object) -> None:
        key = self.key(name)
        preferences(self.store)[key] = value
        st.session_state[key] = value

    def remember(self, name: str) -> None:
        key = self.key(name)
        preferences(self.store)[key] = st.session_state[key]

    def input(self, name: str, default: object) -> dict[str, Any]:
        key = self.key(name)
        if key not in st.session_state:
            st.session_state[key] = preferences(self.store).get(key, default)
        return {"key": key, "on_change": self.remember, "args": (name,)}

    def reset(self) -> None:
        for key in tuple(preferences(self.store)):
            if key.startswith(self.prefix + "/"):
                preferences(self.store).pop(key)
        for widget_key in tuple(st.session_state):
            if isinstance(widget_key, str) and widget_key.startswith(self.prefix + "/"):
                st.session_state.pop(widget_key)

    def tabs(self, *names: str) -> Iterator[str]:
        tabs = st.tabs(names, **self.input("tab", names[0]))
        for name, tab in zip(names, tabs, strict=True):
            if tab.open:
                with tab:
                    yield name

    def search(self, keyed: bool) -> str:
        label = (
            "Search by key or original row"
            if keyed
            else "Search by original row or record reference"
        )
        return cast(str, st.text_input(label, max_chars=256, **self.input("search", "")))

    def values(self) -> ValueView:
        return cast(
            ValueView,
            st.radio("Values", VALUE_VIEWS, horizontal=True, **self.input("values", "Original")),
        )

    def order(
        self, *, keyed: bool, mismatches: bool = False, numeric: bool = False
    ) -> tuple[SortBy, bool]:
        options = [SortBy.REFERENCE]
        if keyed:
            options.append(SortBy.KEY)
        if mismatches:
            options.append(SortBy.MISMATCHES)
        if numeric:
            options.append(SortBy.MAGNITUDE)
        if preferences(self.store).get(self.key("sort"), SortBy.REFERENCE) not in options:
            self.seed("sort", SortBy.REFERENCE)
        selected = st.selectbox("Sort by", options, **self.input("sort", SortBy.REFERENCE))
        return selected, st.checkbox("Descending", **self.input("descending", False))


def table(rows: list[TableRow], *, key: str | None = None, select: bool = False) -> int | None:
    if not rows:
        return None
    frame = pl.DataFrame(rows, infer_schema_length=None)
    options: dict[str, Any] = {
        "hide_index": True,
        "key": key,
        "height": min(420, 40 + 36 * len(rows)),
    }
    if not select:
        st.dataframe(frame, **options)
        return None
    event = cast(
        DataframeState,
        st.dataframe(frame, on_select="rerun", selection_mode="single-row", **options),
    )
    selected = event.selection.rows
    return selected[0] if len(selected) == 1 and 0 <= selected[0] < len(rows) else None


def table_key(
    controls: Controls, scope: object, offset: int, limit: int, identities: object
) -> str:
    # Browser positions refer to the original payload, including after client sorting.
    # An old event cannot map to another identity list, scope, page or execution.
    digest = sha256(repr((scope, offset, limit, identities)).encode()).hexdigest()[:24]
    return controls.key(f"grid-{digest}")


def pager(controls: Controls, total: int, limit: int, *, key: str = "page") -> None:
    st.number_input(
        "Page",
        min_value=1,
        max_value=max(1, (total + limit - 1) // limit),
        step=1,
        key=controls.key(key),
    )


def offset(controls: Controls, limit: int, key: str = "page") -> int:
    return (int(st.session_state.get(controls.key(key), 1)) - 1) * limit


def list_page[Q, T](
    controls: Controls,
    query: Q,
    fetch: Callable[[int, int], ProjectionPage[Q, T]],
    describe: str,
    *,
    extra: Callable[[], str] | None = None,
) -> tuple[ProjectionPage[Q, T], int]:
    limit = st.selectbox("Entries per page", (10, 25, 50, 100), **controls.input("size", 25))
    scope_key = controls.key("page_query")
    if st.session_state.get(scope_key) != (query, limit):
        st.session_state[scope_key] = (query, limit)
        st.session_state[controls.key("page")] = 1
    page = fetch(offset(controls, limit), limit)
    displayed = page.page_range
    if displayed:
        lower, upper = displayed
        st.caption(f"Showing {lower:,}–{upper:,} of {page.total:,} {describe}.")
    else:
        st.info(f"No {describe} match the current filters.")
    if extra:
        st.caption(extra())
    pager(controls, page.total, limit)
    return page, limit


def label(mapping: ColumnPair, *, positions: bool = False) -> str:
    source, target = mapping.source, mapping.target
    if positions:
        return f"{field_label(source)} ↔ {field_label(target)}"
    return source.label if source.label == target.label else f"{source.label} ↔ {target.label}"


def field_label(binding: ColumnBinding) -> str:
    return f"{binding.label} [{binding.position}]"


def locator(ref: RecordRef) -> int:
    location = ref.location
    return location.worksheet_row or location.record or ref.ingested_row


def readable(value: str) -> str:
    return value.replace("_", " ").capitalize()


def _preview(value: ValuePreview) -> str:
    if value.text is None:
        return "Null"
    return value.text + (f"… ({value.characters:,} characters)" if value.has_more else "")


def values(operand: ComparisonOperand | OperandPreview, view: ValueView, prefix: str) -> TableRow:
    if isinstance(operand, OperandPreview):
        original, prepared = _preview(operand.original), _preview(operand.prepared)
        failed = operand.state.value in ("CONVERSION_ERROR", "EXCEL_CELL_ERROR")
    else:
        original = str(operand.original.value) if operand.original is not None else "Null"
        prepared = operand.prepared_value if operand.prepared_value is not None else "Null"
        failed = operand.failed
    if failed:
        prepared = "Unavailable"
    if view == "Both":
        return {f"{prefix} original": original, f"{prefix} prepared": prepared}
    return {prefix: original if view == "Original" else prepared}


def keys_row(keys: tuple[KeyComponent, ...], view: ValueView) -> TableRow:
    names = [label(key.mapping) for key in keys]
    row: TableRow = {}
    reserved = {
        "Comparison column",
        "Source value",
        "Target value",
        "Source value original",
        "Target value original",
        "Source value prepared",
        "Target value prepared",
        "Source row",
        "Target row",
        "Working position",
        "Dataset side",
        "Original row",
        "Outcome",
        "Group",
        "Mismatched columns",
        "Columns with differences",
        "Conversion errors",
        "Affected key component",
        "Issue",
        "Action",
        "Reason",
        "Original value",
        "Affected column",
        "Expected type",
        "Match reason",
        "Source occurrences",
        "Target occurrences",
        "Resolution",
    }
    for key, name in zip(keys, names, strict=True):
        if names.count(name) > 1 or name in reserved or f"{name} prepared" in names:
            name = f"Key · {label(key.mapping, positions=True)}"
        while name in row or f"{name} prepared" in row:
            name = f"Key · {name}"
        original = _preview(key.source.original) if key.source is not None else None
        target = _preview(key.target.original) if key.target is not None else None
        available = key.source or key.target
        assert available is not None
        if view != "Prepared":
            row[name] = (
                f"{original} ↔ {target}"
                if original is not None and target is not None and original != target
                else original
                if original is not None
                else target
            )
        if view != "Original":
            row[f"{name} prepared" if view == "Both" else name] = _preview(available.prepared)
    return row


def comparand_row(
    source: ComparisonOperand | OperandPreview,
    target: ComparisonOperand | OperandPreview,
    view: ValueView,
) -> TableRow:
    return {**values(source, view, "Source value"), **values(target, view, "Target value")}


def exact(value: Fraction | None) -> str:
    if value is None:
        return "N/A"
    denominator = value.denominator
    for factor in (2, 5):
        while denominator % factor == 0:
            denominator //= factor
    if denominator != 1:
        return str(value)
    with localcontext() as context:
        context.prec = len(str(abs(value.numerator))) + len(str(value.denominator)) * 4 + 2
        return format(Decimal(value.numerator) / Decimal(value.denominator), "f")


def signature_value(token: str) -> str:
    value = decode_semantic(token)
    if value is None or value.domain is Domain.NULL:
        return "Null"
    if not isinstance(value.value, Fraction):
        return str(value.value)
    if value.domain is Domain.DATE and 1 <= value.value <= datetime.max.toordinal():
        return datetime.fromordinal(int(value.value)).date().isoformat()
    if value.domain in (Domain.LOCAL, Domain.INSTANT):
        micros = floor(value.value)
        days, within_day = divmod(micros, MICROS_PER_DAY)
        if not 1 <= days <= datetime.max.toordinal():
            return exact(value.value)
        parsed = datetime.fromordinal(days) + timedelta(microseconds=within_day)
        if value.domain is Domain.INSTANT:
            parsed = parsed.replace(tzinfo=UTC)
        remainder = value.value - micros
        return parsed.isoformat() + (f" + {exact(remainder)} µs" if remainder else "")
    return exact(value.value)
