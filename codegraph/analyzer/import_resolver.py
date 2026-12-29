"""Resolve imports only against modules and functions in the analyzed repository."""

from __future__ import annotations

import ast

from codegraph.analyzer.ast_parser import AnalysisWarning
from codegraph.analyzer.symbol_extractor import python_module_name

ImportRecord = dict[str, str | int | None]


def resolve_imports(
    tree: ast.Module,
    file_path: str,
    known_modules: set[str],
    known_functions: set[tuple[str, str]] | None = None,
) -> tuple[list[ImportRecord], list[AnalysisWarning]]:
    """Resolve supported imports without consulting Python's installed packages."""
    current_module = python_module_name(file_path)
    is_package = file_path.replace("\\", "/").endswith("/__init__.py") or (
        file_path == "__init__.py"
    )
    package = current_module if is_package else current_module.rpartition(".")[0]
    functions = known_functions or set()
    imports: list[ImportRecord] = []
    warnings: list[AnalysisWarning] = []

    for item in tree.body:
        if isinstance(item, ast.Import):
            for alias in item.names:
                target = alias.name
                if target in known_modules:
                    imports.append(
                        {
                            "type": "module",
                            "target": target,
                            "alias": alias.asname or target.split(".")[0],
                            "explicit_alias": alias.asname is not None,
                            "imported_name": None,
                            "line": item.lineno,
                        }
                    )
                else:
                    warnings.append(
                        AnalysisWarning(
                            file_path,
                            item.lineno,
                            "unresolved_import",
                            f"Import '{target}' is not a Python module in this "
                            "repository.",
                        )
                    )
            continue
        if not isinstance(item, ast.ImportFrom):
            continue

        invalid_relative = False
        if item.level:
            base_parts = package.split(".") if package else []
            remove_count = item.level - 1
            if not base_parts or (remove_count >= len(base_parts) and remove_count):
                invalid_relative = True
                target_base = ""
            else:
                target_base = ".".join(base_parts[: len(base_parts) - remove_count])
            target_base = ".".join(
                part for part in (target_base, item.module or "") if part
            )
        else:
            target_base = item.module or ""

        for alias in item.names:
            imported_name = alias.name
            if invalid_relative:
                warnings.append(
                    AnalysisWarning(
                        file_path,
                        item.lineno,
                        "unresolved_import",
                        "Relative import exceeds the current package boundary.",
                    )
                )
                continue
            target_module = (
                f"{target_base}.{imported_name}" if target_base else imported_name
            )
            if imported_name == "*":
                warnings.append(
                    AnalysisWarning(
                        file_path,
                        item.lineno,
                        "unsupported_wildcard_import",
                        "Wildcard imports are not resolved.",
                    )
                )
            elif target_module in known_modules:
                imports.append(
                    {
                        "type": "module",
                        "target": target_module,
                        "alias": alias.asname or imported_name,
                        "imported_name": None,
                        "explicit_alias": alias.asname is not None,
                        "line": item.lineno,
                    }
                )
            elif (
                target_base in known_modules
                and (
                    target_base,
                    imported_name,
                )
                in functions
            ):
                imports.append(
                    {
                        "type": "function",
                        "target": target_base,
                        "alias": alias.asname or imported_name,
                        "imported_name": imported_name,
                        "explicit_alias": False,
                        "line": item.lineno,
                    }
                )
            else:
                full_target = (
                    f"{target_base}.{imported_name}" if target_base else imported_name
                )
                warnings.append(
                    AnalysisWarning(
                        file_path,
                        item.lineno,
                        "unresolved_import",
                        f"Import '{full_target}' is not resolvable inside this "
                        "repository.",
                    )
                )
    return imports, warnings
