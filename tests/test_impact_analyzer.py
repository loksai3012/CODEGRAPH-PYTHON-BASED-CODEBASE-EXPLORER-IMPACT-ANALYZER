from pathlib import Path

from codegraph.analyzer.graph_builder import build_graph
from codegraph.graph.impact_analyzer import analyze_impact


def test_demo_bfs_depth_paths_and_unrelated_exclusion(demo_repository: Path):
    nodes, edges, _, _ = build_graph(demo_repository)
    target = next(node for node in nodes if node.name == "verify_token")

    result = analyze_impact(target.id, nodes, edges, max_depth=2)

    actual = {(entry["node"].name, entry["depth"]) for entry in result["affected"]}
    assert actual == {("login_user", 1), ("refresh_session", 1), ("handle_login", 2)}
    assert not any(
        entry["node"].name == "generate_report" for entry in result["affected"]
    )
    assert all(entry["dependency_path"][0] == target.id for entry in result["affected"])


def test_depth_limit_recursion_and_cycles_terminate(tmp_path: Path):
    (tmp_path / "cycle.py").write_text(
        "def first(): return second()\n"
        "def second(): return first()\n"
        "def recurse(): return recurse()\n"
    )
    nodes, edges, _, _ = build_graph(tmp_path)
    first = next(node for node in nodes if node.name == "first")

    result = analyze_impact(first.id, nodes, edges, max_depth=1)

    assert {(item["node"].name, item["depth"]) for item in result["affected"]} == {
        ("second", 1)
    }
    recursive = next(node for node in nodes if node.name == "recurse")
    assert analyze_impact(recursive.id, nodes, edges, 3)["affected"] == []
