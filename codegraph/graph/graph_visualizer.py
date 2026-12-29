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
TYPE_SYMBOLS = {
    "MODULE": "square",
    "FUNCTION": "circle",
    "CLASS": "diamond",
    "METHOD": "hexagon",
}


def focused_subgraph(
    nodes: list[Node], edges: list[Edge], selected_id: str | None, radius: int = 1
) -> tuple[list[Node], list[Edge]]:
    known_ids = {node.id for node in nodes}
    if not selected_id or selected_id not in known_ids:
        selected_ids = {node.id for node in nodes[:40]}
        selected_id = None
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
    candidates = [node for node in nodes if node.id in selected_ids]
    focused_nodes = candidates[:80]
    if (
        selected_id
        and selected_id in selected_ids
        and all(node.id != selected_id for node in focused_nodes)
    ):
        selected_node = next(node for node in candidates if node.id == selected_id)
        focused_nodes[-1] = selected_node
    allowed = {node.id for node in focused_nodes}
    focused_edges = [
        edge for edge in edges if edge.source in allowed and edge.target in allowed
    ]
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
        positions[node.id] = (
            0.5 + 0.42 * math.cos(angle),
            0.5 + 0.42 * math.sin(angle),
        )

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
        figure.add_annotation(
            x=x0 + (x1 - x0) * 0.84,
            y=y0 + (y1 - y0) * 0.84,
            ax=x0 + (x1 - x0) * 0.72,
            ay=y0 + (y1 - y0) * 0.72,
            xref="x",
            yref="y",
            axref="x",
            ayref="y",
            showarrow=True,
            arrowhead=3,
            arrowsize=1,
            arrowwidth=1.2,
            arrowcolor="#697386",
            text="",
        )

    connected_ids = {selected_id} if selected_id else set()
    for edge in edges:
        if edge.source == selected_id:
            connected_ids.add(edge.target)
        elif edge.target == selected_id:
            connected_ids.add(edge.source)
    for node_type in ("MODULE", "CLASS", "FUNCTION", "METHOD"):
        typed = [node for node in nodes if node.type == node_type]
        if not typed:
            continue
        xs = [positions[node.id][0] for node in typed]
        ys = [positions[node.id][1] for node in typed]
        sizes = [
            24 if node.id == selected_id else 19 if node.id in connected_ids else 16
            for node in typed
        ]
        colors = [
            "#F97316"
            if node.id == selected_id
            else "#22C55E"
            if node.id in connected_ids
            else TYPE_COLORS[node_type]
            for node in typed
        ]
        figure.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers",
                marker={
                    "size": sizes,
                    "color": colors,
                    "symbol": TYPE_SYMBOLS[node_type],
                    "line": {"width": 2, "color": "#FFFFFF"},
                },
                text=[node.name for node in typed],
                customdata=[
                    [node.id, node.file_path, node.type, node.qualified_name]
                    for node in typed
                ],
                hovertemplate=(
                    "<b>%{text}</b><br>Type: %{customdata[2]}"
                    "<br>File: %{customdata[1]}"
                    "<br>Qualified name: %{customdata[3]}<extra></extra>"
                ),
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
