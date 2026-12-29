import ast

from codegraph.analyzer.import_resolver import resolve_imports


def test_resolves_imports_aliases_modules_and_relative_imports():
    tree = ast.parse(
        "from .utils import helper as run_helper\nimport pkg.tokens as tokens\n"
    )

    imports, warnings = resolve_imports(
        tree,
        "pkg/service.py",
        {"pkg.service", "pkg.utils", "pkg.tokens"},
        {("pkg.utils", "helper")},
    )

    assert [
        (record["type"], record["target"], record["alias"]) for record in imports
    ] == [
        ("function", "pkg.utils", "run_helper"),
        ("module", "pkg.tokens", "tokens"),
    ]
    assert warnings == []


def test_unresolved_and_wildcard_imports_produce_warnings():
    tree = ast.parse("from third_party import client\nfrom pkg import *\n")

    imports, warnings = resolve_imports(tree, "consumer.py", {"consumer", "pkg"})

    assert imports == []
    assert {warning.warning_type for warning in warnings} == {
        "unresolved_import",
        "unsupported_wildcard_import",
    }


def test_root_module_cannot_resolve_relative_imports_to_an_unrelated_module():
    tree = ast.parse("from .utils import helper\n")

    imports, warnings = resolve_imports(
        tree, "consumer.py", {"consumer", "utils"}, {("utils", "helper")}
    )

    assert imports == []
    assert [warning.warning_type for warning in warnings] == ["unresolved_import"]


def test_function_local_imports_are_not_treated_as_module_global():
    tree = ast.parse("def scoped():\n    from helpers import run\n    return run()\n")

    imports, warnings = resolve_imports(
        tree, "consumer.py", {"consumer", "helpers"}, {("helpers", "run")}
    )

    assert imports == []
    assert warnings == []
