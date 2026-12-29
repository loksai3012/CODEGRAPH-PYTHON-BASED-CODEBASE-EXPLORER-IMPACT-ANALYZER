"""Code explorer and symbol graph."""

from pathlib import Path

import streamlit as st

from codegraph.graph.graph_store import GraphStore
from codegraph.graph.graph_visualizer import create_graph_figure


def render_explorer(store: GraphStore, repository_id: int) -> None:
    pending_selection_key = f"pending_graph_selection_{repository_id}"
    pending_selection = st.session_state.pop(pending_selection_key, None)
    if pending_selection:
        st.session_state.selected_symbol_id = pending_selection
        st.session_state[f"symbol_selector_{repository_id}"] = pending_selection
        st.session_state["symbol_search"] = ""
        st.session_state.impact_results = None

    nodes = store.get_nodes(repository_id)
    edges = store.get_edges(repository_id)
    repository = store.get_repository(repository_id)
    symbols = [node for node in nodes if node.type in {"FUNCTION", "CLASS", "METHOD"}]
    labels = {
        node.id: f"{node.qualified_name} — {node.file_path}:{node.start_line}"
        for node in symbols
    }

    st.subheader("Code explorer")
    module_paths = sorted({node.file_path for node in nodes if node.type == "MODULE"})
    selected_file = st.selectbox(
        "Python modules",
        module_paths,
        index=None,
        placeholder="Choose a Python file",
        key=f"module_file_selector_{repository_id}",
    )
    if selected_file:
        st.caption(f"Selected module: `{selected_file}`")

    left, right = st.columns([1, 2])
    with left:
        query = st.text_input("Search symbols", key="symbol_search")
        matching = [
            node
            for node in symbols
            if query.lower() in node.name.lower()
            or query.lower() in node.qualified_name.lower()
            or query.lower() in node.file_path.lower()
        ]
        matching_ids = [node.id for node in matching]
        current_id = st.session_state.get("selected_symbol_id")
        selected_index = (
            matching_ids.index(current_id) if current_id in matching_ids else 0
        )
        selected_id = st.selectbox(
            "Selected symbol",
            matching_ids,
            index=selected_index if matching_ids else None,
            format_func=lambda symbol_id: labels[symbol_id],
            placeholder="Search or choose a symbol",
            key=f"symbol_selector_{repository_id}",
        )
        if selected_id:
            if selected_id != st.session_state.get("selected_symbol_id"):
                st.session_state.selected_symbol_id = selected_id
                st.session_state.impact_results = None

        if st.session_state.get("selected_symbol_id"):
            selected = next(
                (
                    node
                    for node in nodes
                    if node.id == st.session_state.selected_symbol_id
                ),
                None,
            )
            if selected:
                st.markdown(f"**{selected.name}**")
                st.caption(
                    f"{selected.type} • {selected.file_path}:{selected.start_line}"
                )
                if selected.parameters:
                    st.caption(f"Parameters: {', '.join(selected.parameters)}")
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
                        next(
                            (node.name for node in nodes if node.id == edge.source),
                            edge.source,
                        )
                        for edge in incoming
                    )
                    or "None"
                )
                st.caption("Direct callees")
                st.write(
                    ", ".join(
                        next(
                            (node.name for node in nodes if node.id == edge.target),
                            edge.target,
                        )
                        for edge in outgoing
                    )
                    or "None"
                )
                root = Path(repository["local_path"]).resolve()
                source_path = (root / selected.file_path).resolve()
                if source_path.is_relative_to(root) and source_path.is_file():
                    try:
                        lines = source_path.read_text(encoding="utf-8").splitlines()
                        start = max(0, selected.start_line - 1)
                        end = min(len(lines), selected.end_line)
                        st.code("\n".join(lines[start:end]), language="python")
                    except (OSError, UnicodeDecodeError):
                        st.warning("Source preview is unavailable for this file.")

    with right:
        figure = create_graph_figure(
            nodes, edges, st.session_state.get("selected_symbol_id")
        )
        event = st.plotly_chart(
            figure,
            on_select="rerun",
            selection_mode="points",
            key=f"codegraph_plot_{repository_id}",
            use_container_width=True,
        )
        if event and getattr(event, "selection", None):
            point_ids = event.selection.points
            if point_ids:
                point_id = point_ids[0].get("customdata")
                if isinstance(point_id, list | tuple):
                    point_id = point_id[0] if point_id else None
                last_selection_key = f"last_graph_selection_{repository_id}"
                if point_id and point_id != st.session_state.get(last_selection_key):
                    st.session_state[last_selection_key] = point_id
                    st.session_state[pending_selection_key] = point_id
            else:
                st.session_state[f"last_graph_selection_{repository_id}"] = None
