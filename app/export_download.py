"""Bounded delivery over the owning Streamlit session's component channel."""

from base64 import b64encode
from uuid import UUID

import streamlit as st

from diffiq.services.export_service import Artifact, ExportRejected, ExportService

_DOWNLOAD = st.components.v2.component(
    "diffiq_artifact_download",
    html='<button type="button"></button>',
    js="""
export default function({ parentElement, data, setTriggerValue }) {
    const button = parentElement.querySelector('button');
    button.textContent = data.name;
    button.onclick = () => setTriggerValue('request', true);
    if (!data.body || button.dataset.delivered === data.delivery) return;
    button.dataset.delivered = data.delivery;
    const bytes = Uint8Array.from(atob(data.body), char => char.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], { type: 'application/octet-stream' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = data.name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}
""",
)


def artifact_download(exports: ExportService, generation: UUID, artifact: Artifact) -> None:
    """Render one file action and reauthorize the exact file on each click."""
    key = f"download_{artifact.id}"
    request_key = f"{key}_requested"
    counter_key = f"{key}_delivered"

    def request() -> None:
        st.session_state[request_key] = True

    data: dict[str, str] = {"name": artifact.name}
    if st.session_state.pop(request_key, False):
        try:
            info, body = exports.download(generation, artifact.id)
        except ExportRejected:
            st.warning("This export file is no longer available.")
        else:
            counter = st.session_state.get(counter_key, 0) + 1
            st.session_state[counter_key] = counter
            data = {
                "name": info.name,
                "body": b64encode(body).decode("ascii"),
                "delivery": str(counter),
            }
    _DOWNLOAD(key=key, data=data, on_request_change=request)
