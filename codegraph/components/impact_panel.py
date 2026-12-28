"""Potential change-impact display."""

import streamlit as st

from codegraph.graph.graph_store import GraphStore
from codegraph.graph.impact_analyzer import analyze_impact


def render_impact(store: GraphStore, repository_id: int) -> None:
    st.subheader("Change impact")
    target_id = st.session_state.get("selected_symbol_id")
    nodes = store.get_nodes(repository_id)
    edges = store.get_edges(repository_id)
    warnings = store.get_warnings(repository_id)
    target = next((node for node in nodes if node.id == target_id), None)
    depth = st.slider("Maximum impact depth", 1, 3, 2)
    if st.button("Analyze Impact", type="primary"):
        if target and target.type in {"FUNCTION", "METHOD"}:
            st.session_state.impact_results = analyze_impact(
                target.id, nodes, edges, depth
            )
        else:
            st.warning("Select a function or method to analyze impact.")

    results = st.session_state.get("impact_results")
    if not results:
        st.info("Select a function and run impact analysis.")
        return
    target_node = results["target"]
    st.markdown(f"**Target:** {target_node.name if target_node else 'Unknown'}")
    direct = [item for item in results["affected"] if item["depth"] == 1]
    indirect = [item for item in results["affected"] if item["depth"] > 1]

    st.markdown("**Direct impact**")
    if direct:
        for item in direct:
            st.write(
                f"- `{item['node'].name}` ({item['file_path']}:{item['source_line']}) "
                f"`{' -> '.join(item['dependency_path'])}`"
            )
    else:
        st.write("None")
    st.markdown("**Indirect impact**")
    if indirect:
        for item in indirect:
            st.write(
                f"- `{item['node'].name}` (depth {item['depth']}, "
                f"{item['file_path']}:{item['source_line']}) "
                f"`{' -> '.join(item['dependency_path'])}`"
            )
    else:
        st.write("None")
    relevant = [
        warning for warning in warnings
        if warning["warning_type"] in {"unresolved_call", "unresolved_import"}
    ]
    if relevant:
        st.markdown("**Relevant unresolved relationships**")
        for warning in relevant:
            st.caption(
                f"{warning['file_path']}:{warning['line_number']} "
                f"{warning['warning_type']} — {warning['message']}"
            )
