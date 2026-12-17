"""Navigation callbacks for the existing Streamlit workflow tabs."""

import streamlit as st

from diffiq.services.export_settings import ExportIntent

EXPORT_TAB = "Export & Reporting"
EXPORT_HANDOFF = "export_handoff"


def workspace_key(key: str) -> str:
    generation = st.session_state.get("_workspace_generation", 0)
    return f"{key}_workspace_{generation}" if generation else key


def navigate(destination: str) -> None:
    st.session_state[workspace_key("workflow_step")] = destination


def export_shortcut(label: str, key: str, intent: ExportIntent) -> None:
    def open_export() -> None:
        st.session_state[EXPORT_HANDOFF] = intent
        navigate(EXPORT_TAB)

    st.button(label, key=key, on_click=open_export)
