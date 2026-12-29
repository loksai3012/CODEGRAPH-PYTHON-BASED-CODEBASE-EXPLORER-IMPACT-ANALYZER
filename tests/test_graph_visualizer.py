from codegraph.graph.graph_models import Edge, Node
from codegraph.graph.graph_visualizer import create_graph_figure, focused_subgraph


def test_graph_figure_uses_stable_node_ids_and_directed_edge_annotations():
    caller = Node(
        "function:caller:run:1", "FUNCTION", "run", "caller:run", "caller.py", 1, 2
    )
    callee = Node(
        "function:callee:check:1",
        "FUNCTION",
        "check",
        "callee:check",
        "callee.py",
        1,
        2,
    )
    edge = Edge(caller.id, callee.id, "CALLS", "caller.py", 2)

    figure = create_graph_figure([caller, callee], [edge], caller.id)

    point_trace = next(trace for trace in figure.data if trace.mode == "markers")
    assert list(point_trace.customdata[0])[0] == caller.id
    assert list(point_trace.customdata[1])[0] == callee.id
    assert len(figure.layout.annotations) == 1


def test_focused_subgraph_contains_selected_neighborhood_only():
    nodes = [
        Node(f"module:{index}", "MODULE", str(index), str(index), f"{index}.py", 1, 1)
        for index in range(4)
    ]
    edges = [
        Edge(nodes[0].id, nodes[1].id, "IMPORTS", "0.py", 1),
        Edge(nodes[2].id, nodes[3].id, "IMPORTS", "2.py", 1),
    ]

    focused_nodes, focused_edges = focused_subgraph(nodes, edges, nodes[0].id)

    assert {node.id for node in focused_nodes} == {nodes[0].id, nodes[1].id}
    assert focused_edges == [edges[0]]


def test_large_subgraph_keeps_selected_node_visible():
    nodes = [
        Node(f"function:{index}", "FUNCTION", str(index), str(index), "m.py", 1, 1)
        for index in range(82)
    ]
    edges = [Edge(nodes[-1].id, node.id, "CALLS", "m.py", 2) for node in nodes[:-1]]

    focused_nodes, _ = focused_subgraph(nodes, edges, nodes[-1].id, radius=1)

    assert len(focused_nodes) == 80
    assert nodes[-1].id in {node.id for node in focused_nodes}
