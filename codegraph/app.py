"""CodeGraph Streamlit application entry point."""

import streamlit as st

from codegraph.components.dashboard import render_dashboard
from codegraph.components.explorer import render_explorer
from codegraph.components.impact_panel import render_impact
from codegraph.components.repository_ui import render_import
from codegraph.config.settings import DATABASE_PATH
from codegraph.database.db import Database
from codegraph.graph.graph_store import GraphStore


def main() -> None:
    """Render one Streamlit run of the application."""
    st.set_page_config(
        page_title="CodeGraph",
        page_icon=":octopus:",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    store = GraphStore(Database(DATABASE_PATH))
    if "selected_repository_id" not in st.session_state:
        repositories = store.list_repositories()
        st.session_state.selected_repository_id = (
            repositories[0]["id"] if repositories else None
        )
    if "selected_symbol_id" not in st.session_state:
        st.session_state.selected_symbol_id = None
    if "impact_results" not in st.session_state:
        st.session_state.impact_results = None

    st.title("CodeGraph")
    st.caption("Understand your code before changing it.")

    with st.sidebar:
        st.header("Repositories")
        render_import(store)
        repositories = store.list_repositories()
        repository_ids = [repo["id"] for repo in repositories]
        selected_id = st.session_state.selected_repository_id
        if repository_ids:
            if selected_id not in repository_ids:
                selected_id = repository_ids[0]
            index = repository_ids.index(selected_id)
            previous_id = st.session_state.selected_repository_id
            selected_id = st.selectbox(
                "Loaded repository",
                repository_ids,
                index=index,
                format_func=lambda repo_id: next(
                    (
                        f"{repo['name']} ({repo['default_branch']})"
                        for repo in repositories
                        if repo["id"] == repo_id
                    ),
                    str(repo_id),
                ),
                key="repository_selector",
            )
            st.session_state.selected_repository_id = selected_id
            if selected_id != previous_id:
                st.session_state.selected_symbol_id = None
                st.session_state.impact_results = None

            if st.button("Delete selected repository"):
                store.delete_repository(selected_id)
                remaining = store.list_repositories()
                st.session_state.selected_repository_id = (
                    remaining[0]["id"] if remaining else None
                )
                st.session_state.selected_symbol_id = None
                st.session_state.impact_results = None
                st.rerun()

    repository_id = st.session_state.get("selected_repository_id")
    if repository_id:
        render_dashboard(store, repository_id)
        tab_explorer, tab_impact = st.tabs(["Code Explorer", "Impact Analysis"])
        with tab_explorer:
            render_explorer(store, repository_id)
        with tab_impact:
            render_impact(store, repository_id)
    else:
        st.info("Import a public GitHub repository or load the demo project.")
