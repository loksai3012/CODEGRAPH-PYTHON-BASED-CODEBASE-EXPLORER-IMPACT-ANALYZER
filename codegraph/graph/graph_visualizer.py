"""Deterministic Plotly graph visualization."""

import math

import plotly.graph_objects as go

from codegraph.graph.graph_models import Edge, Node

TYPE_COLORS = {
    "MODULE": "#9B8AFB",
    "FUNCTION": "#45B7D1",
    "CLASS": "#F59E0B",
    "METHOD": "#C084FC",
}


def focused_subgraph(
    nodes: list[Node], edges: list[Edge], selected_id: str | None, radius: int = 1
) -> tuple[list[Node], list[Edge]]:
    if not selected_id:
        selected_ids = {node.id for node in nodes[:40]}
    else:
        neighbors = {selected_id}
        frontier = {selected_id}
        for _ in range(radius):
            found = set()
            for edge in edges:
                if edge.source in frontier:
                    found.add(edge.target)
                if edge.target in frontier:
                    found.add(edge.source)
            neighbors.update(found)
            frontier = found
        selected_ids = neighbors
    focused_nodes = [node for node in nodes if node.id in selected_ids][:80]
    allowed = {node.id for node in focused_nodes}
    focused_edges = [edge for edge in edges if edge.source in allowed and edge.target in allowed]
    return focused_nodes, focused_edges


def create_graph_figure(
    nodes: list[Node], edges: list[Edge], selected_id: str | None = None
) -> go.Figure:
    nodes, edges = focused_subgraph(nodes, edges, selected_id)
    figure = go.Figure()
    positions: dict[str, tuple[float, float]] = {}
    count = max(1, len(nodes))
    for index, node in enumerate(nodes):
        angle = 2 * math.pi * index / count
        positions[node.id] = (0.5 + 0.42 * math.cos(angle), 0.5 + 0.42 * math.sin(angle))

    for edge in edges:
        if edge.source not in positions or edge.target not in positions:
            continue
        x0, y0 = positions[edge.source]
        x1, y1 = positions[edge.target]
        figure.add_trace(
            go.Scatter(
                x=[x0, x1, None],
                y=[y0, y1, None],
                mode="lines",
                line={"width": 1.2, "color": "#697386"},
                hoverinfo="skip",
                showlegend=False,
            )
        )

    for node_type in ("MODULE", "CLASS", "FUNCTION", "METHOD"):
        typed = [node for node in nodes if node.type == node_type]
        if not typed:
            continue
        xs = [positions[node.id][0] for node in typed]
        ys = [positions[node.id][1] for node in typed]
        sizes = [24 if node.id == selected_id else 16 for node in typed]
        colors = [TYPE_COLORS[node_type] for _ in typed]
        figure.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers",
                marker={"size": sizes, "color": colors, "line": {"width": 2, "color": "#FFFFFF"}},
                text=[node.name for node in typed],
                customdata=[node.id for node in typed],
                hovertemplate="<b>%{text}</b><br>Type: "
                + node_type
                + "<br>File: %{customdata}<extra></extra>",
                name=node_type,
            )
        )

    figure.update_layout(
        template="plotly_dark",
        height=560,
        margin={"l": 20, "r": 20, "t": 30, "b": 20},
        showlegend=True,
        legend={"orientation": "h", "x": 0, "y": 1.05},
        xaxis={"visible": False},
        yaxis={"visible": False},
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        dragmode="pan",
    )
    return figure
