"""Conservative static function-call resolution."""

import ast
import builtins

from codegraph.analyzer.ast_parser import AnalysisWarning
from codegraph.analyzer.import_resolver import resolve_imports
from codegraph.analyzer.symbol_extractor import python_module_name
from codegraph.graph.graph_models import Node


def _scope_name(function_name: str, class_name: str | None, module_name: str) -> str:
    if class_name:
        return f"{module_name}.{class_name}.{function_name}"
    return f"{module_name}:{function_name}"


def resolve_calls(
    tree: ast.Module, file_path: str, nodes: list[Node], known_modules: set[str] | None = None
) -> tuple[list[dict], list[AnalysisWarning]]:
    """Resolve supported calls and return records and unresolved-call warnings."""
    known_modules = known_modules or set()
    module_name = python_module_name(file_path)
    imports, import_warnings = resolve_imports(tree, file_path, known_modules)

    function_aliases: dict[str, str] = {}
    module_aliases: dict[str, str] = {}
    for record in imports:
        alias = record["alias"]
        if record["type"] == "function":
            function_aliases[alias] = f"{record['target']}:{record['imported_name']}"
        else:
            module_aliases[alias] = record["target"]

    same_module: dict[str, Node] = {}
    for node in nodes:
        if node.type == "FUNCTION" and node.file_path == file_path:
            same_module[node.name] = node

    records: list[dict] = []
    warnings = list(import_warnings)
    for item in ast.walk(tree):
        if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        class_name = None
        for ancestor in ast.walk(tree):
            if isinstance(ancestor, ast.ClassDef) and any(
                member is item for member in ancestor.body
            ):
                class_name = ancestor.name
                break

        caller = next(
            (
                node
                for node in nodes
                if node.file_path == file_path
                and node.name == item.name
                and (
                    (
                        node.type == "METHOD"
                        and node.qualified_name.endswith(f"{class_name}.{item.name}")
                    )
                    if class_name
                    else node.type == "FUNCTION"
                )
                and node.start_line == item.lineno
            ),
            None,
        )
        if caller is None:
            continue

        unresolved_for_scope: set[tuple[str, int]] = set()
        for call in (child for child in ast.walk(item) if isinstance(child, ast.Call)):
            target_node = None
            unresolved_name = None
            if isinstance(call.func, ast.Name):
                name = call.func.id
                if name in function_aliases:
                    alias_target = function_aliases[name]
                    module, imported_name = alias_target.rsplit(":", 1)
                    candidates = [
                        node
                        for node in nodes
                        if node.type == "FUNCTION"
                        and node.file_path != file_path
                        and node.qualified_name == f"{module}:{imported_name}"
                    ]
                    target_node = candidates[0] if candidates else None
                elif name in same_module:
                    target_node = same_module[name]
                else:
                    unresolved_name = name
            elif isinstance(call.func, ast.Attribute):
                if isinstance(call.func.value, ast.Name):
                    owner = call.func.value.id
                    attr = call.func.attr
                    if owner in module_aliases:
                        target_module = module_aliases[owner]
                        candidates = [
                            node
                            for node in nodes
                            if node.type == "FUNCTION"
                            and node.qualified_name == f"{target_module}:{attr}"
                        ]
                        target_node = candidates[0] if candidates else None
                    elif owner == "self" and class_name:
                        candidates = [
                            node
                            for node in nodes
                            if node.type == "METHOD"
                            and node.qualified_name == f"{module_name}.{class_name}.{attr}"
                        ]
                        target_node = candidates[0] if candidates else None
                    else:
                        unresolved_name = f"{owner}.{attr}"
                else:
                    unresolved_name = "complex_attribute_call"

            if target_node is not None:
                records.append(
                    {
                        "source": caller.id,
                        "target": target_node.id,
                        "source_file": file_path,
                        "source_line": call.lineno,
                    }
                )
            elif unresolved_name:
                if unresolved_name in set(dir(builtins)):
                    continue
                key = (unresolved_name, call.lineno)
                if key not in unresolved_for_scope:
                    unresolved_for_scope.add(key)
                    warnings.append(
                        AnalysisWarning(
                            file_path,
                            call.lineno,
                            "unresolved_call",
                            f"Call '{unresolved_name}' could not be resolved confidently.",
                        )
                    )

    return records, warnings
