"""Acceptance draft controls displayed during execution review."""

from dataclasses import replace
from decimal import Decimal, InvalidOperation

import streamlit as st

from diffiq.domain.acceptance_config import AcceptanceMode
from diffiq.domain.comparison import ComparisonMode
from diffiq.services.comparison_setup import ComparisonSetup


def _count(text: str) -> int | None:
    if not text.strip():
        return None
    if not text.strip().isascii() or not text.strip().isdecimal():
        raise ValueError("Maximum counts must be nonnegative whole numbers.")
    return int(text)


def show_acceptance_controls(setup: ComparisonSetup, key: str) -> bool:
    draft = setup.acceptance_draft
    keyless = setup.settings.mode is ComparisonMode.KEYLESS
    disabled = setup.execution_active
    generation = st.session_state.get(f"{key}_revision", 0)
    token = f"{key}_{generation}"
    st.subheader("Acceptance settings")
    modes = list(AcceptanceMode)
    mode = st.selectbox(
        "Acceptance mode",
        modes,
        index=modes.index(draft.mode),
        key=f"{token}_mode",
        disabled=disabled,
    )
    candidate = replace(draft, mode=mode)
    error = None
    if mode is AcceptanceMode.CONFIGURABLE:

        def threshold(label: str, suffix: str, value: Decimal | int | None) -> str:
            return st.text_input(
                label,
                value="" if value is None else str(value),
                key=f"{token}_{suffix}",
                disabled=disabled,
                max_chars=128,
            )

        minimum = threshold("Minimum overall match percentage", "overall", draft.minimum_overall)
        mismatch = ""
        if keyless:
            saved = draft.maximum_mismatches
            if saved is not None:
                st.caption(
                    f"Maximum mismatched pairs is dormant in keyless mode (saved value {saved})."
                )
        else:
            mismatch = threshold("Maximum mismatched pairs", "mismatch", draft.maximum_mismatches)
        source = threshold("Maximum source-only count", "source", draft.maximum_source_only)
        target = threshold("Maximum target-only count", "target", draft.maximum_target_only)
        allow = st.checkbox(
            "Allow data-quality exclusions",
            value=draft.allow_quality_exclusions,
            key=f"{token}_quality",
            disabled=disabled,
        )
        st.caption("Leave a threshold blank to omit it. Enter 0 to require zero.")
        try:
            candidate = replace(
                candidate,
                minimum_overall=Decimal(minimum.strip()) if minimum.strip() else None,
                maximum_mismatches=draft.maximum_mismatches if keyless else _count(mismatch),
                maximum_source_only=_count(source),
                maximum_target_only=_count(target),
                allow_quality_exclusions=allow,
            )
            candidate.validate(keyless=keyless)
        except InvalidOperation:
            error = "Enter a valid decimal percentage or leave it blank."
        except ValueError as exc:
            error = str(exc)

    if not disabled and candidate != draft:
        setup.stage_acceptance(candidate)
    if error:
        st.error(error)
    pending = error is not None or candidate != setup.settings.acceptance
    apply, discard = st.columns(2)
    if apply.button(
        "Apply acceptance settings",
        key=f"{token}_apply",
        disabled=disabled or not pending or error is not None,
    ):
        setup.apply_acceptance()
        return False
    if discard.button(
        "Discard acceptance edits", key=f"{token}_discard", disabled=disabled or not pending
    ):
        setup.discard_acceptance()
        st.session_state[f"{key}_revision"] = generation + 1
        st.rerun()
    return pending
