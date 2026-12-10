"""Minimal R11 execution and retained-result presentation."""

import streamlit as st

from diffiq.domain.comparison import CheckStatus, ComparisonMode
from diffiq.domain.execution import ExecutionFailure, ExecutionStage, Severity
from diffiq.domain.reconciliation import ReconciliationStatus
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.reconciliation_results import RetainedResult

_STAGE_LABELS = {
    ExecutionStage.ADMISSION: "Checking execution admission",
    ExecutionStage.PREPARATION: "Preparing inputs",
    ExecutionStage.MATCHING: "Matching and classifying records",
    ExecutionStage.PUBLICATION: "Verifying and publishing the result",
}


def workspace_key(key: str) -> str:
    generation = st.session_state.get("_workspace_generation", 0)
    return f"{key}_workspace_{generation}" if generation else key


def _show_counts(result: RetainedResult) -> None:
    counts = result.counts
    st.subheader("Authoritative result")
    if not result.current:
        st.warning("Retained result is stale. It belongs to the input versions and settings below.")
    st.text(f"Published status: {result.status.value}")
    st.text(f"Execution ID: {result.execution_id}")
    st.text(f"Result mode: {result.settings.mode.value.replace('_', ' ').title()}")
    st.text(f"Source snapshot: {result.source.filename} · {result.source.version}")
    st.text(f"Target snapshot: {result.target.filename} · {result.target.version}")
    st.text(f"Exact matches: {counts.exact_matches}")
    st.text(f"Matches with rules: {counts.rule_matches}")
    st.text(f"Source only: {counts.source_only} · Target only: {counts.target_only}")
    if result.settings.mode is ComparisonMode.KEYLESS:
        st.caption("Keyless results count occurrences and provide no paired-cell evidence.")
    elif counts.compared_pairs is not None:
        st.text(
            f"Compared pairs: {counts.compared_pairs} · Mismatched pairs: {counts.mismatch_pairs}"
        )
        st.text(f"Conversion-error pairs: {counts.conversion_error_pairs}")
    st.table(
        [
            {
                "Population": label,
                "Original": side.original,
                "Eligible": side.eligible,
                "Deduplicated": side.deduplicated,
                "Quality excluded": side.quality_excluded,
            }
            for label, side in (("Source", counts.source), ("Target", counts.target))
        ]
    )
    if result.diagnostics:
        with st.expander("Published result diagnostics"):
            for item in result.diagnostics:
                st.text(f"{item.code} · {item.message}")


def show_reconciliation(setup: ComparisonSetup) -> None:
    st.header("Reconciliation")
    assessment = setup.review_execution()
    for check in assessment.checks:
        if check.status is not CheckStatus.PASSED:
            st.text(f"{check.status.value} · {check.message}")
    if st.button(
        "Execute Reconciliation",
        disabled=setup.execution_active or assessment.status is CheckStatus.BLOCKED,
        type="primary",
    ):
        progress = st.empty()

        def show_stage(stage: ExecutionStage) -> None:
            progress.info(_STAGE_LABELS[stage])

        setup.execute_reconciliation(assessment.basis, show_stage)
        progress.empty()

    state = setup.execution_state
    if state is not None and state.status is not None:
        message = f"Latest attempt: {state.status.value}"
        if isinstance(state.status, ExecutionFailure):
            st.error(message)
        elif state.status is ReconciliationStatus.SUCCESS_WITH_WARNINGS:
            st.warning(message)
        else:
            st.success(message)
        for item in state.diagnostics:
            if item.severity is not Severity.INFORMATION:
                st.text(f"{item.code} · {item.message}")
    if setup.evicted_result is not None:
        st.warning(
            "A previous result was evicted to make room for reconciliation. "
            "Its evidence is unavailable. Re-run its inputs to recreate it."
        )
    result = setup.retained_result()
    if result is not None:
        _show_counts(result)


def show_clear_session(setup: ComparisonSetup) -> None:
    if setup.execution_active:
        st.caption("Clearing is unavailable while reconciliation is active.")
        return
    with st.expander("Clear session"):
        st.caption("Remove this session’s inputs, settings and reconciliation result.")
        confirmed = st.checkbox(
            "Confirm clearing this session", key=workspace_key("confirm_clear_session")
        )
        if st.button("Clear session data", disabled=not confirmed):
            try:
                cleared = setup.clear_session(confirmed=confirmed)
            except ValueError as error:
                st.error(str(error))
                return
            if cleared:
                generation = st.session_state.get("_workspace_generation", 0) + 1
                st.session_state.clear()
                st.session_state["_workspace_generation"] = generation
                st.rerun()
