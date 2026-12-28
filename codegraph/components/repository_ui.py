"""Repository import controls."""

import shutil
from pathlib import Path

import streamlit as st

from codegraph.analyzer.graph_builder import build_graph
from codegraph.analyzer.repository_importer import RepositoryImportError, import_repository
from codegraph.config.settings import DATA_DIR
from codegraph.graph.graph_store import GraphStore


def load_demo(store: GraphStore) -> int:
    source = Path(__file__).resolve().parents[1] / "examples" / "demo_repository"
    destination = DATA_DIR / "repositories" / "demo-codegraph"
    if destination.exists():
        shutil.rmtree(destination)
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
    if col1.button("Analyze Repository", type="primary", width="stretch"):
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
                st.success(f"Imported {metadata['name']} on branch {metadata['default_branch']}")
            except RepositoryImportError as exc:
                status.update(label="Import failed", state="error")
                st.error(str(exc))
            except Exception:
                status.update(label="Import failed", state="error")
                st.error(
                    "Repository indexing failed. The source may contain "
                    "invalid or unsupported files."
                )

    if col2.button("Load Demo Project", width="stretch"):
        try:
            repository_id = load_demo(store)
            st.session_state.selected_repository_id = repository_id
            st.session_state.selected_symbol_id = None
            st.session_state.impact_results = None
            st.success("Demo project loaded.")
        except Exception as exc:
            st.error(f"Could not load demo project: {exc}")
