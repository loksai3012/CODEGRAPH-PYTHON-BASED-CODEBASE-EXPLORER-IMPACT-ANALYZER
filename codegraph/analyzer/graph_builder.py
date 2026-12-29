"""Build a directed code-dependency graph from repository Python files."""

from __future__ import annotations

import ast
from pathlib import Path

from codegraph.analyzer.ast_parser import (
    AnalysisWarning,
    parse_python_file,
)
from codegraph.analyzer.call_resolver import resolve_calls
from codegraph.analyzer.import_resolver import resolve_imports
from codegraph.analyzer.repository_scanner import scan_python_files
from codegraph.analyzer.symbol_extractor import (
    extract_symbols,
    python_module_name,
)
from codegraph.graph.graph_models import Edge, Node


def build_graph(
    root: Path,
) -> tuple[list[Node], list[Edge], list[AnalysisWarning], dict[str, int]]:
    """Parse a repository once and return its nodes, edges, warnings, and statistics."""
    root = Path(root).resolve()
    files = scan_python_files(root)
    nodes: list[Node] = []
    warnings: list[AnalysisWarning] = []
    parsed_by_relative: dict[str, ast.Module] = {}

    for path in files:
        relative = path.relative_to(root).as_posix()
        parsed = parse_python_file(path, relative)
        parsed_by_relative[relative] = parsed.tree
        nodes.extend(extract_symbols(parsed))
        warnings.extend(parsed.warnings)

    known_modules = {python_module_name(path) for path in parsed_by_relative}
    known_functions = {
        (python_module_name(node.file_path), node.name)
        for node in nodes
        if node.type == "FUNCTION"
    }
    module_nodes = {
        node.qualified_name: node for node in nodes if node.type == "MODULE"
    }
    imports_by_file = {}
    for relative, tree in parsed_by_relative.items():
        imports, import_warnings = resolve_imports(
            tree, relative, known_modules, known_functions
        )
        imports_by_file[relative] = imports
        warnings.extend(import_warnings)

    edges: list[Edge] = []
    seen_edges: set[tuple[str, str, str, str, int | None]] = set()

    def add_edge(
        source: str,
        target: str,
        relationship: str,
        source_file: str,
        source_line: int | None,
    ) -> None:
        key = (source, target, relationship, source_file, source_line)
        if key in seen_edges:
            return
        seen_edges.add(key)
        edges.append(Edge(source, target, relationship, source_file, source_line))

    for node in nodes:
        if node.type in {"FUNCTION", "CLASS"}:
            owner = module_nodes.get(python_module_name(node.file_path))
            if owner:
                add_edge(owner.id, node.id, "CONTAINS", node.file_path, node.start_line)
        elif node.type == "METHOD":
            class_name = node.qualified_name.rsplit(".", 1)[0]
            owner = next(
                (
                    candidate
                    for candidate in nodes
                    if candidate.type == "CLASS"
                    and candidate.qualified_name == class_name
                ),
                None,
            )
            if owner:
                add_edge(owner.id, node.id, "CONTAINS", node.file_path, node.start_line)

    for relative, tree in parsed_by_relative.items():
        source_module = module_nodes.get(python_module_name(relative))
        for record in imports_by_file[relative]:
            target_module = module_nodes.get(str(record["target"]))
            if source_module and target_module:
                add_edge(
                    source_module.id,
                    target_module.id,
                    "IMPORTS",
                    relative,
                    int(record["line"]),
                )

        call_records, call_warnings = resolve_calls(
            tree,
            relative,
            nodes,
            known_modules,
            imports_by_file[relative],
        )
        warnings.extend(call_warnings)
        for record in call_records:
            add_edge(
                str(record["source"]),
                str(record["target"]),
                "CALLS",
                str(record["source_file"]),
                int(record["source_line"]),
            )

    warnings = list(
        {
            (w.file_path, w.line_number, w.warning_type, w.message): w for w in warnings
        }.values()
    )
    warnings.sort(
        key=lambda warning: (
            warning.file_path,
            warning.line_number or 0,
            warning.warning_type,
            warning.message,
        )
    )
    stats = {
        "python_files": len(files),
        "functions": sum(node.type == "FUNCTION" for node in nodes),
        "classes": sum(node.type == "CLASS" for node in nodes),
        "methods": sum(node.type == "METHOD" for node in nodes),
        "resolved_imports": sum(edge.relationship_type == "IMPORTS" for edge in edges),
        "resolved_calls": sum(edge.relationship_type == "CALLS" for edge in edges),
        "unresolved_calls": sum(
            warning.warning_type == "unresolved_call" for warning in warnings
        ),
        "warnings": len(warnings),
    }
    return nodes, edges, warnings, stats
