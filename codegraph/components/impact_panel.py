"""Potential change-impact display."""

import streamlit as st

from codegraph.graph.graph_store import GraphStore
from codegraph.graph.impact_analyzer import analyze_impact


def render_impact(store: GraphStore, repository_id: int) -> None:
    st.subheader("Change impact")
    nodes = store.get_nodes(repository_id)
    edges = store.get_edges(repository_id)
    warnings = store.get_warnings(repository_id)
    target_id = st.session_state.get("selected_symbol_id")
    target = next((node for node in nodes if node.id == target_id), None)
    depth = st.slider("Maximum impact depth", 1, 3, 2)
    if st.button("Analyze Impact", type="primary"):
        if target and target.type in {"FUNCTION", "METHOD"}:
            st.session_state.impact_results = analyze_impact(
                target.id, nodes, edges, depth
            )
        else:
            st.warning("Choose a function or method in Code Explorer first.")

    results = st.session_state.get("impact_results")
    if not results:
        if target and target.type in {"FUNCTION", "METHOD"}:
            st.info("Click Analyze Impact to view potential callers of this function.")
        else:
            st.info("Choose a function or method in Code Explorer to analyze.")
        return
    target_node = results["target"]
    if (
        results["max_depth"] != depth
        or target_node is None
        or target_node.id != target_id
    ):
        st.info("The selected function or depth changed. Run impact analysis again.")
        return
    st.markdown(
        f"**Target:** `{target_node.qualified_name if target_node else 'Unknown'}`"
    )
    st.caption(
        "Potential impact based only on dependencies resolved statically; "
        "runtime behavior may differ."
    )
    direct = [item for item in results["affected"] if item["depth"] == 1]
    indirect = [item for item in results["affected"] if item["depth"] > 1]
    node_names = {node.id: node.qualified_name for node in nodes}

    st.markdown("**Direct impact**")
    if direct:
        for item in direct:
            path = " → ".join(
                node_names.get(node_id, node_id) for node_id in item["dependency_path"]
            )
            st.write(
                f"- `{item['node'].qualified_name}` "
                f"({item['file_path']}:{item['source_line']}) — path: "
                f"`{path}`"
            )
    else:
        st.write("None")
    st.markdown("**Indirect impact**")
    if indirect:
        for item in indirect:
            path = " → ".join(
                node_names.get(node_id, node_id) for node_id in item["dependency_path"]
            )
            st.write(
                f"- `{item['node'].qualified_name}` (depth {item['depth']}, "
                f"{item['file_path']}:{item['source_line']}) "
                f"`{path}`"
            )
    else:
        st.write("None")
    relevant_files = ({target_node.file_path} if target_node is not None else set()) | {
        item["file_path"] for item in results["affected"]
    }
    relevant = [
        warning
        for warning in warnings
        if warning["warning_type"] in {"unresolved_call", "unresolved_import"}
        and warning["file_path"] in relevant_files
    ]
    if relevant:
        st.markdown("**Relevant unresolved relationships**")
        for warning in relevant:
            st.caption(
                f"{warning['file_path']}:{warning['line_number']} "
                f"{warning['warning_type']} — {warning['message']}"
            )
    affected_files = sorted({item["file_path"] for item in results["affected"]})
    st.markdown("**Affected source files**")
    st.write(", ".join(f"`{path}`" for path in affected_files) or "None")
