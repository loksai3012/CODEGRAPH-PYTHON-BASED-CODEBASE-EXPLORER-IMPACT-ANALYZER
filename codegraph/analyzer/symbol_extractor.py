"""Extract modules, top-level functions, classes and methods."""

import ast
from pathlib import Path

from codegraph.analyzer.ast_parser import ParsedPythonFile
from codegraph.graph.graph_models import Node


def python_module_name(file_path: str) -> str:
    value = file_path.replace("\\", "/")
    if value.endswith(".py"):
        value = value[:-3]
    if value.endswith("/__init__"):
        value = value[:-9]
    parts = [part for part in value.split("/") if part]
    return ".".join(parts) if parts else "module"


def _parameter_names(
    definition: ast.FunctionDef | ast.AsyncFunctionDef,
) -> tuple[str, ...]:
    args = definition.args
    parameters = [argument.arg for argument in (*args.posonlyargs, *args.args)]
    if args.vararg:
        parameters.append(f"*{args.vararg.arg}")
    elif args.kwonlyargs:
        parameters.append("*")
    parameters.extend(argument.arg for argument in args.kwonlyargs)
    if args.kwarg:
        parameters.append(f"**{args.kwarg.arg}")
    return tuple(parameters)


def extract_symbols(parsed: ParsedPythonFile) -> list[Node]:
    tree = parsed.tree
    file_path = parsed.file_path
    module_name = python_module_name(file_path)
    module_id = f"module:{module_name}"
    nodes = [
        Node(
            module_id,
            "MODULE",
            module_name,
            module_name,
            file_path,
            1,
            max((getattr(n, "end_lineno", 1) for n in tree.body), default=1),
        )
    ]

    for item in tree.body:
        if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef):
            name = item.name
            qualified = f"{module_name}:{name}" if module_name else name
            node_id = f"function:{module_name}:{name}:{item.lineno}"
            nodes.append(
                Node(
                    node_id,
                    "FUNCTION",
                    name,
                    qualified,
                    file_path,
                    item.lineno,
                    item.end_lineno or item.lineno,
                    _parameter_names(item),
                )
            )
        elif isinstance(item, ast.ClassDef):
            qualified_class = f"{module_name}.{item.name}"
            class_id = f"class:{module_name}:{item.name}:{item.lineno}"
            nodes.append(
                Node(
                    class_id,
                    "CLASS",
                    item.name,
                    qualified_class,
                    file_path,
                    item.lineno,
                    item.end_lineno or item.lineno,
                )
            )
            for member in item.body:
                if isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef):
                    qualified_method = f"{qualified_class}.{member.name}"
                    method_id = (
                        f"method:{module_name}:"
                        f"{item.name}.{member.name}:{member.lineno}"
                    )
                    nodes.append(
                        Node(
                            method_id,
                            "METHOD",
                            member.name,
                            qualified_method,
                            file_path,
                            member.lineno,
                            member.end_lineno or member.lineno,
                            _parameter_names(member),
                        )
                    )
    return nodes


def extract_nodes_for_files(files: list[tuple[Path, str]]) -> tuple[list[Node], list]:
    """Files are (disk_path, relative_path) pairs."""
    nodes: list[Node] = []
    warnings = []
    from codegraph.analyzer.ast_parser import parse_python_file

    for disk_path, relative_path in files:
        parsed = parse_python_file(disk_path, relative_path)
        nodes.extend(extract_symbols(parsed))
        warnings.extend(parsed.warnings)
    return nodes, warnings
