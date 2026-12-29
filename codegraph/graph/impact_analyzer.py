"""BFS-based potential change-impact analysis."""

from collections import deque

from codegraph.graph.graph_models import Edge, Node


def analyze_impact(
    target_id: str, nodes: list[Node], edges: list[Edge], max_depth: int = 3
) -> dict:
    """Find upstream CALLS callers up to max_depth."""
    max_depth = max(1, min(3, int(max_depth)))
    node_by_id = {node.id: node for node in nodes}
    reverse_adjacency: dict[str, list[str]] = {}
    calls: list[Edge] = []
    for edge in edges:
        if edge.relationship_type == "CALLS":
            calls.append(edge)
            reverse_adjacency.setdefault(edge.target, []).append(edge.source)

    queue = deque([(target_id, 0)])
    visited = {target_id}
    parent: dict[str, str | None] = {target_id: None}
    depth: dict[str, int] = {target_id: 0}

    while queue:
        node_id, node_depth = queue.popleft()
        if node_depth >= max_depth:
            continue
        for caller_id in sorted(set(reverse_adjacency.get(node_id, []))):
            if caller_id not in visited:
                visited.add(caller_id)
                parent[caller_id] = node_id
                depth[caller_id] = node_depth + 1
                queue.append((caller_id, node_depth + 1))

    affected = []
    for node_id in sorted(
        visited - {target_id}, key=lambda value: (depth[value], value)
    ):
        node = node_by_id.get(node_id)
        if not node:
            continue
        path_ids = []
        cursor = node_id
        while cursor is not None:
            path_ids.append(cursor)
            cursor = parent.get(cursor)
        path_ids.reverse()
        affected.append(
            {
                "node": node,
                "symbol_id": node.id,
                "file_path": node.file_path,
                "source_line": node.start_line,
                "depth": depth[node_id],
                "dependency_path": path_ids,
            }
        )
    return {
        "target": node_by_id.get(target_id),
        "affected": affected,
        "max_depth": max_depth,
    }
