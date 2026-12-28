from codegraph.analyzer.graph_builder import build_graph
from codegraph.graph.impact_analyzer import analyze_impact


def test_demo_impact_depth_two():
    nodes, edges, _, _ = build_graph("codegraph/examples/demo_repository")
    target = next(node for node in nodes if node.name == "verify_token")
    result = analyze_impact(target.id, nodes, edges, 2)
    affected = {(item["node"].name, item["depth"]) for item in result["affected"]}
    assert affected == {("login_user", 1), ("refresh_session", 1), ("handle_login", 2)}
