"""Repository import controls."""

import logging
import shutil
from pathlib import Path
from uuid import uuid4

import streamlit as st

from codegraph.analyzer.graph_builder import build_graph
from codegraph.analyzer.repository_importer import (
    RepositoryImportError,
    import_repository,
)
from codegraph.config.settings import DATA_DIR
from codegraph.graph.graph_store import GraphStore

LOGGER = logging.getLogger(__name__)


def load_demo(store: GraphStore) -> int:
    source = Path(__file__).resolve().parents[1] / "examples" / "demo_repository"
    repository_root = DATA_DIR / "repositories"
    repository_root.mkdir(parents=True, exist_ok=True)
    destination = repository_root / f"demo-codegraph-{uuid4().hex[:12]}"
    shutil.copytree(source, destination)
    nodes, edges, warnings, _ = build_graph(destination)
    metadata = {
        "name": "codegraph-demo",
        "url": "demo://codegraph-demo",
        "default_branch": "main",
        "commit_hash": "local-demo",
        "local_path": str(destination),
    }
    return store.save_analysis(metadata, nodes, edges, warnings)


def render_import(store: GraphStore) -> None:
    st.text_input(
        "Public GitHub repository URL",
        key="repository_url",
        placeholder="https://github.com/owner/repository",
    )
    col1, col2 = st.columns(2)
    if col1.button("Analyze Repository", type="primary", use_container_width=True):
        url = st.session_state.get("repository_url", "")
        with st.status("Importing and indexing repository...", expanded=True) as status:
            try:
                status.write("Validating GitHub URL")
                metadata = import_repository(url)
                status.write("Scanning Python source files")
                from codegraph.analyzer.graph_builder import build_graph

                nodes, edges, warnings, _ = build_graph(metadata["local_path"])
                status.write("Saving dependency graph")
                repository_id = store.save_analysis(metadata, nodes, edges, warnings)
                st.session_state.selected_repository_id = repository_id
                st.session_state.selected_symbol_id = None
                st.session_state.impact_results = None
                status.update(label="Repository indexed", state="complete")
                st.success(
                    f"Imported {metadata['name']} on branch "
                    f"{metadata['default_branch']}"
                )
            except RepositoryImportError as exc:
                status.update(label="Import failed", state="error")
                st.error(str(exc))
            except Exception:
                LOGGER.exception("Unexpected repository indexing failure")
                status.update(label="Import failed", state="error")
                st.error(
                    "Repository indexing failed. Check that its Python files "
                    "are readable and supported."
                )

    if col2.button("Load Demo Project", use_container_width=True):
        try:
            repository_id = load_demo(store)
            st.session_state.selected_repository_id = repository_id
            st.session_state.selected_symbol_id = None
            st.session_state.impact_results = None
            st.success("Demo project loaded.")
        except Exception:
            LOGGER.exception("Could not load the bundled demo project")
            st.error("Could not load the demo project. Check application storage.")
