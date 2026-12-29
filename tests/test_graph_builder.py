import shutil
from pathlib import Path

from codegraph.analyzer.graph_builder import build_graph


def test_demo_pipeline_builds_expected_graph_without_unrelated_calls(
    demo_repository: Path, tmp_path: Path
):
    source = tmp_path / "demo"
    shutil.copytree(demo_repository, source)

    nodes, edges, warnings, stats = build_graph(source)
    by_id = {node.id: node.qualified_name for node in nodes}
    calls = {
        (by_id[edge.source], by_id[edge.target])
        for edge in edges
        if edge.relationship_type == "CALLS"
    }

    assert stats["python_files"] == 5
    assert stats["resolved_imports"] == 3
    assert stats["resolved_calls"] == 3
    assert calls == {
        ("auth_service:login_user", "auth_tokens:verify_token"),
        ("auth_controller:handle_login", "auth_service:login_user"),
        ("session_service:refresh_session", "auth_tokens:verify_token"),
    }
    assert not any("generate_report" in pair for pair in calls)
    assert any(edge.relationship_type == "CONTAINS" for edge in edges)
    assert warnings == []


def test_circular_imports_and_malformed_files_do_not_stop_analysis(tmp_path: Path):
    (tmp_path / "left.py").write_text(
        "from right import second\ndef first(): return second()\n"
    )
    (tmp_path / "right.py").write_text(
        "from left import first\ndef second(): return first()\n"
    )
    (tmp_path / "broken.py").write_text("def broken(:\n")

    nodes, edges, warnings, stats = build_graph(tmp_path)

    assert stats["python_files"] == 3
    assert sum(edge.relationship_type == "CALLS" for edge in edges) == 2
    assert any(warning.warning_type == "syntax_error" for warning in warnings)
    assert {node.name for node in nodes if node.type == "FUNCTION"} == {
        "first",
        "second",
    }


def test_same_named_functions_in_separate_modules_resolve_independently(
    tmp_path: Path,
):
    (tmp_path / "one.py").write_text("def run(): return 1\n")
    (tmp_path / "two.py").write_text("def run(): return 2\n")
    (tmp_path / "caller.py").write_text(
        "from one import run as run_one\n"
        "from two import run as run_two\n"
        "def execute():\n"
        "    run_one()\n"
        "    run_two()\n"
    )

    nodes, edges, _, _ = build_graph(tmp_path)
    functions = [node for node in nodes if node.type == "FUNCTION"]
    run_ids = {node.id for node in functions if node.name == "run"}
    calls = {
        edge.target
        for edge in edges
        if edge.relationship_type == "CALLS"
        and next(node for node in nodes if node.id == edge.source).name == "execute"
    }

    assert len(run_ids) == 2
    assert calls == run_ids
