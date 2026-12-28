"""Code explorer and symbol graph."""

from pathlib import Path

import streamlit as st

from codegraph.graph.graph_store import GraphStore
from codegraph.graph.graph_visualizer import create_graph_figure


def render_explorer(store: GraphStore, repository_id: int) -> None:
    nodes = store.get_nodes(repository_id)
    edges = store.get_edges(repository_id)
    repository = store.get_repository(repository_id)
    symbols = [node for node in nodes if node.type in {"FUNCTION", "CLASS", "METHOD"}]
    labels = {f"{node.name} — {node.file_path}": node.id for node in symbols}

    st.subheader("Code explorer")
    left, right = st.columns([1, 2])
    with left:
        query = st.text_input("Search symbols", key="symbol_search")
        matching = [
            node
            for node in symbols
            if query.lower() in node.name.lower() or query.lower() in node.file_path.lower()
        ]
        matching_labels = [f"{node.name} — {node.file_path}" for node in matching]
        selected_label = st.selectbox(
            "Selected symbol",
            matching_labels,
            index=0 if matching_labels else None,
            key="symbol_selector",
        )
        selected_id = labels.get(selected_label)
        if selected_id:
            st.session_state.selected_symbol_id = selected_id

        if st.session_state.get("selected_symbol_id"):
            selected = next(
                (node for node in nodes if node.id == st.session_state.selected_symbol_id),
                None,
            )
            if selected:
                st.markdown(f"**{selected.name}**")
                st.caption(f"{selected.type} • {selected.file_path}:{selected.start_line}")
                incoming = [
                    edge
                    for edge in edges
                    if edge.relationship_type == "CALLS" and edge.target == selected.id
                ]
                outgoing = [
                    edge
                    for edge in edges
                    if edge.relationship_type == "CALLS" and edge.source == selected.id
                ]
                st.caption("Direct callers")
                st.write(
                    ", ".join(
                        next((node.name for node in nodes if node.id == edge.source), edge.source)
                        for edge in incoming
                    )
                    or "None"
                )
                st.caption("Direct callees")
                st.write(
                    ", ".join(
                        next((node.name for node in nodes if node.id == edge.target), edge.target)
                        for edge in outgoing
                    )
                    or "None"
                )
                source_path = Path(repository["local_path"]) / selected.file_path
                if source_path.exists():
                    lines = source_path.read_text(encoding="utf-8").splitlines()
                    start = max(0, selected.start_line - 1)
                    end = min(len(lines), selected.end_line)
                    st.code("\n".join(lines[start:end]), language="python")

    with right:
        figure = create_graph_figure(nodes, edges, st.session_state.get("selected_symbol_id"))
        event = st.plotly_chart(
            figure,
            on_select="rerun",
            selection_mode="points",
            key="codegraph_plot",
            width="stretch",
        )
        if event and getattr(event, "selection", None):
            point_ids = event.selection.points
            if point_ids:
                point_id = point_ids[0].get("customdata")
                if point_id:
                    st.session_state.selected_symbol_id = point_id
