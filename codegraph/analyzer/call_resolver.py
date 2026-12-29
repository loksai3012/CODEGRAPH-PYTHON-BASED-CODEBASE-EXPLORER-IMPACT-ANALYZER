"""Conservative static resolution for top-level functions and simple methods."""

from __future__ import annotations

import ast
import builtins

from codegraph.analyzer.ast_parser import AnalysisWarning
from codegraph.analyzer.import_resolver import ImportRecord, resolve_imports
from codegraph.analyzer.symbol_extractor import python_module_name
from codegraph.graph.graph_models import Node

CallRecord = dict[str, str | int]


def _attribute_parts(expression: ast.expr) -> list[str] | None:
    parts: list[str] = []
    while isinstance(expression, ast.Attribute):
        parts.append(expression.attr)
        expression = expression.value
    if isinstance(expression, ast.Name):
        parts.append(expression.id)
        return list(reversed(parts))
    return None


class _CallCollector(ast.NodeVisitor):
    """Collect calls from one function body, excluding nested definitions."""

    def __init__(self) -> None:
        self.calls: list[ast.Call] = []
        self.bound_names: set[str] = set()
        self.assigned_names: set[str] = set()

    def visit_Call(self, node: ast.Call) -> None:
        self.calls.append(node)
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Store):
            self.bound_names.add(node.id)
            self.assigned_names.add(node.id)

    def visit_Import(self, node: ast.Import) -> None:
        self.bound_names.update(
            alias.asname or alias.name.split(".")[0] for alias in node.names
        )

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        self.bound_names.update(
            alias.asname or alias.name for alias in node.names if alias.name != "*"
        )

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        return

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        return

    def visit_Lambda(self, node: ast.Lambda) -> None:
        return

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        return


def _function_scopes(tree: ast.Module):
    for item in tree.body:
        if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef):
            yield item, None
        elif isinstance(item, ast.ClassDef):
            for member in item.body:
                if isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef):
                    yield member, item.name


def resolve_calls(
    tree: ast.Module,
    file_path: str,
    nodes: list[Node],
    known_modules: set[str] | None = None,
    imports: list[ImportRecord] | None = None,
) -> tuple[list[CallRecord], list[AnalysisWarning]]:
    """Resolve same-module, imported-function, module-qualified, and self calls."""
    known_modules = known_modules or set()
    import_records, import_warnings = (
        (imports, [])
        if imports is not None
        else resolve_imports(tree, file_path, known_modules)
    )
    function_aliases: dict[str, tuple[str, str]] = {}
    module_aliases: dict[str, tuple[str, bool]] = {}
    for record in import_records:
        alias = str(record["alias"])
        if record["type"] == "function":
            function_aliases[alias] = (
                str(record["target"]),
                str(record["imported_name"]),
            )
        else:
            module_aliases[alias] = (
                str(record["target"]),
                bool(record.get("explicit_alias")),
            )

    functions_by_name: dict[str, list[Node]] = {}
    methods_by_class: dict[tuple[str, str], list[Node]] = {}
    functions_by_module: dict[tuple[str, str], list[Node]] = {}
    for node in nodes:
        if node.type == "FUNCTION":
            functions_by_module.setdefault(
                (python_module_name(node.file_path), node.name), []
            ).append(node)
            if node.file_path == file_path:
                functions_by_name.setdefault(node.name, []).append(node)
        elif node.type == "METHOD":
            class_name = node.qualified_name.rsplit(".", 2)[-2]
            methods_by_class.setdefault((class_name, node.name), []).append(node)

    records: list[CallRecord] = []
    warnings = list(import_warnings)
    warning_keys: set[tuple[str, int, str]] = set()
    for definition, class_name in _function_scopes(tree):
        if class_name is None:
            caller_candidates = [
                node
                for node in functions_by_name.get(definition.name, [])
                if node.start_line == definition.lineno
            ]
        else:
            caller_candidates = [
                node
                for node in methods_by_class.get((class_name, definition.name), [])
                if node.file_path == file_path and node.start_line == definition.lineno
            ]
        if len(caller_candidates) != 1:
            continue
        caller = caller_candidates[0]

        collector = _CallCollector()
        for statement in definition.body:
            collector.visit(statement)
        collector.bound_names.update(
            argument.arg
            for argument in (
                *definition.args.posonlyargs,
                *definition.args.args,
                *definition.args.kwonlyargs,
            )
        )
        if definition.args.vararg:
            collector.bound_names.add(definition.args.vararg.arg)
        if definition.args.kwarg:
            collector.bound_names.add(definition.args.kwarg.arg)
        for call in collector.calls:
            target: Node | None = None
            unresolved_name: str | None = None
            if isinstance(call.func, ast.Name):
                name = call.func.id
                if name in collector.bound_names:
                    unresolved_name = name
                elif name in function_aliases:
                    module, imported_name = function_aliases[name]
                    candidates = functions_by_module.get((module, imported_name), [])
                    target = candidates[0] if len(candidates) == 1 else None
                elif name in functions_by_name:
                    candidates = functions_by_name[name]
                    target = candidates[0] if len(candidates) == 1 else None
                if target is None and name not in dir(builtins):
                    unresolved_name = name
            elif isinstance(call.func, ast.Attribute):
                parts = _attribute_parts(call.func)
                if (
                    parts
                    and parts[0] == "self"
                    and "self" not in collector.assigned_names
                    and class_name
                    and len(parts) == 2
                ):
                    candidates = methods_by_class.get((class_name, parts[1]), [])
                    candidates = [
                        item for item in candidates if item.file_path == file_path
                    ]
                    target = candidates[0] if len(candidates) == 1 else None
                    if target is None:
                        unresolved_name = ".".join(parts)
                elif (
                    parts
                    and parts[0] not in collector.bound_names
                    and parts[0] in module_aliases
                ):
                    imported_module, explicit_alias = module_aliases[parts[0]]
                    module_suffix = parts[1:-1]
                    called_module = [parts[0], *module_suffix]
                    target_parts = imported_module.split(".")
                    if (
                        not explicit_alias
                        and called_module[: len(target_parts)] == target_parts
                    ):
                        target_module = ".".join(called_module)
                    elif explicit_alias:
                        target_module = ".".join(
                            part for part in (imported_module, *module_suffix) if part
                        )
                    else:
                        target_module = ""
                    candidates = functions_by_module.get((target_module, parts[-1]), [])
                    target = candidates[0] if len(candidates) == 1 else None
                    if target is None:
                        unresolved_name = ".".join(parts)
                else:
                    unresolved_name = (
                        ".".join(parts) if parts else "complex_attribute_call"
                    )
            else:
                unresolved_name = "complex_call"

            if target is not None:
                records.append(
                    {
                        "source": caller.id,
                        "target": target.id,
                        "source_file": file_path,
                        "source_line": call.lineno,
                    }
                )
            elif unresolved_name:
                key = (caller.id, call.lineno, unresolved_name)
                if key not in warning_keys:
                    warning_keys.add(key)
                    warnings.append(
                        AnalysisWarning(
                            file_path,
                            call.lineno,
                            "unresolved_call",
                            f"Call '{unresolved_name}' could not be resolved "
                            "confidently.",
                        )
                    )
    return records, warnings
