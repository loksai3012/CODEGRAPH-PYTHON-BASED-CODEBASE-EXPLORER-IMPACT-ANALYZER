"""Repository statistics dashboard."""

import streamlit as st

from codegraph.graph.graph_store import GraphStore


def render_dashboard(store: GraphStore, repository_id: int) -> None:
    repository = store.get_repository(repository_id)
    nodes = store.get_nodes(repository_id)
    edges = store.get_edges(repository_id)
    warnings = store.get_warnings(repository_id)
    cols = st.columns(4)
    stats = [
        (
            "Python files",
            len({node.file_path for node in nodes if node.type == "MODULE"}),
        ),
        ("Functions", sum(node.type == "FUNCTION" for node in nodes)),
        ("Classes", sum(node.type == "CLASS" for node in nodes)),
        ("Methods", sum(node.type == "METHOD" for node in nodes)),
    ]
    for column, (label, value) in zip(cols, stats, strict=False):
        column.metric(label, value)

    cols = st.columns(4)
    second_stats = [
        (
            "Resolved imports",
            sum(edge.relationship_type == "IMPORTS" for edge in edges),
        ),
        ("Resolved calls", sum(edge.relationship_type == "CALLS" for edge in edges)),
        (
            "Unresolved calls",
            sum(w["warning_type"] == "unresolved_call" for w in warnings),
        ),
        ("Warnings", len(warnings)),
    ]
    for column, (label, value) in zip(cols, second_stats, strict=False):
        column.metric(label, value)
    st.caption(
        f"{repository['name']}  •  branch {repository['default_branch']}  •  "
        f"{repository['indexed_at']}"
    )
