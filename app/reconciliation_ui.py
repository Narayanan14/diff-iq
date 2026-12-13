"""Review and run reconciliation, then show the published result."""

import streamlit as st
from acceptance_ui import show_acceptance_controls
from investigation_ui import show_investigation
from results_dashboard import show_dashboard

from diffiq.domain.comparison import CheckStatus
from diffiq.domain.execution import ExecutionFailure, ExecutionStage, Severity
from diffiq.domain.reconciliation import ReconciliationStatus
from diffiq.services.comparison_setup import ComparisonSetup

_STAGE_LABELS = {
    ExecutionStage.ADMISSION: "Checking execution admission",
    ExecutionStage.PREPARATION: "Preparing inputs",
    ExecutionStage.MATCHING: "Matching and classifying records",
    ExecutionStage.PUBLICATION: "Verifying and publishing the result",
}


def workspace_key(key: str) -> str:
    generation = st.session_state.get("_workspace_generation", 0)
    return f"{key}_workspace_{generation}" if generation else key


def show_reconciliation(setup: ComparisonSetup) -> None:
    st.header("Reconciliation")
    acceptance_pending = show_acceptance_controls(setup, workspace_key("acceptance"))
    assessment = setup.review_execution()
    for check in assessment.checks:
        if check.status is not CheckStatus.PASSED:
            st.text(f"{check.status.value} · {check.message}")
    if st.button(
        "Execute Reconciliation",
        disabled=setup.execution_active
        or acceptance_pending
        or assessment.status is CheckStatus.BLOCKED,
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
        show_dashboard(setup, result)
        show_investigation(setup, result)
    else:
        st.session_state.pop("result_investigation_intent", None)
        st.session_state.pop("result_investigation_origin", None)
        for key in ("investigation_active_id", "investigation_navigation", "investigation_query"):
            st.session_state.pop(key, None)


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
