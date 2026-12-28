"""Build the in-memory dependency graph from extracted repository data."""

import ast
from pathlib import Path

from codegraph.analyzer.ast_parser import AnalysisWarning, parse_python_file
from codegraph.analyzer.call_resolver import resolve_calls
from codegraph.analyzer.import_resolver import resolve_imports
from codegraph.analyzer.repository_scanner import scan_python_files
from codegraph.analyzer.symbol_extractor import extract_symbols, python_module_name
from codegraph.graph.graph_models import Edge, Node


def build_graph(root: Path) -> tuple[list[Node], list[Edge], list[AnalysisWarning], dict]:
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

    known_modules = {python_module_name(relative) for relative in parsed_by_relative}
    known_modules.update(
        ".".join(python_module_name(relative).split(".")[:-1])
        for relative in parsed_by_relative
        if "/" in relative or "." in python_module_name(relative)
    )
    known_modules.discard("")

    edges: list[Edge] = []
    seen_edges: set[tuple[str, str, str, int | None]] = set()

    def add_edge(
        source: str,
        target: str,
        relationship: str,
        file: str,
        line: int | None,
        status: str = "resolved",
    ) -> None:
        key = (source, target, relationship, line)
        if key not in seen_edges:
            seen_edges.add(key)
            edges.append(Edge(source, target, relationship, file, line, status))

    modules = {node.qualified_name: node for node in nodes if node.type == "MODULE"}
    for node in nodes:
        if node.type in {"FUNCTION", "CLASS"}:
            module = modules.get(python_module_name(node.file_path))
            if module:
                add_edge(module.id, node.id, "CONTAINS", node.file_path, node.start_line)
        elif node.type == "METHOD":
            prefix = node.qualified_name.rsplit(".", 1)[0]
            owner = next(
                (item for item in nodes if item.type == "CLASS" and item.qualified_name == prefix),
                None,
            )
            if owner:
                add_edge(owner.id, node.id, "CONTAINS", node.file_path, node.start_line)

    for relative, tree in parsed_by_relative.items():
        import_records, import_warnings = resolve_imports(tree, relative, known_modules)
        warnings.extend(import_warnings)
        source_module = modules.get(python_module_name(relative))
        if source_module:
            for record in import_records:
                target_module = modules.get(record["target"])
                if target_module:
                    add_edge(
                        source_module.id, target_module.id, "IMPORTS", relative, record["line"]
                    )

        records, call_warnings = resolve_calls(tree, relative, nodes, known_modules)
        warnings.extend(call_warnings)
        for record in records:
            add_edge(
                record["source"],
                record["target"],
                "CALLS",
                record["source_file"],
                record["source_line"],
            )

    stats = {
        "python_files": len(files),
        "functions": sum(node.type == "FUNCTION" for node in nodes),
        "classes": sum(node.type == "CLASS" for node in nodes),
        "methods": sum(node.type == "METHOD" for node in nodes),
        "resolved_imports": sum(edge.relationship_type == "IMPORTS" for edge in edges),
        "resolved_calls": sum(edge.relationship_type == "CALLS" for edge in edges),
        "unresolved_calls": sum(w.warning_type == "unresolved_call" for w in warnings),
        "warnings": len(warnings),
    }
    return nodes, edges, warnings, stats
