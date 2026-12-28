from codegraph.analyzer.graph_builder import build_graph


def test_demo_graph_exact_calls():
    nodes, edges, _, stats = build_graph("codegraph/examples/demo_repository")
    names = {node.id: node.name for node in nodes}
    calls = {
        (names[edge.source], names[edge.target])
        for edge in edges
        if edge.relationship_type == "CALLS"
    }
    assert calls == {
        ("login_user", "verify_token"),
        ("handle_login", "login_user"),
        ("refresh_session", "verify_token"),
    }
    assert stats["python_files"] == 5
