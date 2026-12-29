from pathlib import Path

from codegraph.analyzer.graph_builder import build_graph


def call_pairs(root: Path) -> set[tuple[str, str]]:
    nodes, edges, _, _ = build_graph(root)
    by_id = {node.id: node.qualified_name for node in nodes}
    return {
        (by_id[edge.source], by_id[edge.target])
        for edge in edges
        if edge.relationship_type == "CALLS"
    }


def test_resolves_alias_module_calls_and_simple_self_calls(tmp_path: Path):
    (tmp_path / "tokens.py").write_text("def verify(): return True\n")
    (tmp_path / "service.py").write_text(
        "from tokens import verify as check\n"
        "import tokens as token_module\n"
        "def login():\n"
        "    check()\n"
        "    token_module.verify()\n"
        "class Auth:\n"
        "    def validate(self): return True\n"
        "    def submit(self): return self.validate()\n"
    )

    calls = call_pairs(tmp_path)

    assert ("service:login", "tokens:verify") in calls
    assert ("service.Auth.submit", "service.Auth.validate") in calls
    _, edges, _, _ = build_graph(tmp_path)
    assert len([edge for edge in edges if edge.relationship_type == "CALLS"]) == 3
    assert len(calls) == 2


def test_unresolved_dynamic_call_is_a_warning_not_a_fabricated_edge(tmp_path: Path):
    (tmp_path / "dynamic.py").write_text(
        "def invoke(target):\n"
        "    callback = getattr(target, 'run')\n"
        "    return callback()\n"
    )

    nodes, edges, warnings, _ = build_graph(tmp_path)

    assert not [edge for edge in edges if edge.relationship_type == "CALLS"]
    assert any(warning.warning_type == "unresolved_call" for warning in warnings)
    assert any(node.name == "invoke" for node in nodes)


def test_unaliased_package_module_import_resolves_qualified_call(tmp_path: Path):
    package = tmp_path / "pkg"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "mod.py").write_text("def run(): return True\n")
    (tmp_path / "caller.py").write_text(
        "import pkg.mod\ndef main(): return pkg.mod.run()\n"
    )

    calls = call_pairs(tmp_path)

    assert ("caller:main", "pkg.mod:run") in calls


def test_function_parameter_and_local_import_shadow_module_alias(tmp_path: Path):
    (tmp_path / "target.py").write_text("def run(): return True\n")
    (tmp_path / "caller.py").write_text(
        "from target import run as invoke\n"
        "def shadowed(invoke): return invoke()\n"
        "def local_import():\n"
        "    from target import run\n"
        "    return run()\n"
    )

    nodes, edges, warnings, _ = build_graph(tmp_path)

    assert not [edge for edge in edges if edge.relationship_type == "CALLS"]
    assert sum(warning.warning_type == "unresolved_call" for warning in warnings) == 2
