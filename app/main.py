"""Streamlit entry point for the DiffIQ application foundation."""

import streamlit as st

from diffiq import __version__


def main() -> None:
    """Show the product identity and current availability."""
    st.set_page_config(page_title="DiffIQ", layout="centered")
    st.title("DiffIQ")
    st.subheader("Compare. Validate. Reconcile.")
    st.write(
        "DiffIQ is a configurable data reconciliation platform for comparing datasets, "
        "validating consistency, and investigating discrepancies."
    )
    st.caption(f"Version {__version__}")
    st.info("The application foundation is initialized. Reconciliation is not yet available.")


if __name__ == "__main__":
    main()
