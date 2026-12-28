"""Resolve basic repository-local Python imports."""

import ast

from codegraph.analyzer.ast_parser import AnalysisWarning
from codegraph.analyzer.symbol_extractor import python_module_name


def resolve_imports(
    tree: ast.Module, file_path: str, known_modules: set[str]
) -> tuple[list[dict], list[AnalysisWarning]]:
    """Return resolved import records and warnings."""
    current = python_module_name(file_path)
    package_parts = current.split(".") if "." in current else current.split(".")
    if file_path.replace("\\", "/").endswith("/__init__.py") or file_path.endswith("__init__.py"):
        package = current
    else:
        package = ".".join(package_parts[:-1]) if "." in current else ""
    imports: list[dict] = []
    warnings: list[AnalysisWarning] = []

    for item in ast.walk(tree):
        if isinstance(item, ast.Import):
            for alias in item.names:
                target = alias.name
                if target in known_modules:
                    imports.append(
                        {
                            "type": "module",
                            "target": target,
                            "alias": alias.asname or target.split(".")[0],
                            "line": item.lineno,
                            "imported_name": None,
                        }
                    )
                else:
                    warnings.append(
                        AnalysisWarning(
                            file_path,
                            item.lineno,
                            "unresolved_import",
                            f"Import '{target}' is not a Python module in this repository.",
                        )
                    )
        elif isinstance(item, ast.ImportFrom):
            if item.level:
                base_parts = package.split(".") if package else []
                up = item.level - 1
                if up:
                    base_parts = base_parts[: max(0, len(base_parts) - up)]
                base = ".".join(base_parts)
                target_base = ".".join(part for part in [base, item.module] if part)
            else:
                target_base = item.module or ""
            for alias in item.names:
                if alias.name == "*":
                    warnings.append(
                        AnalysisWarning(
                            file_path,
                            item.lineno,
                            "unsupported_wildcard_import",
                            "Wildcard imports are not resolved.",
                        )
                    )
                    continue
                target = f"{target_base}.{alias.name}" if target_base else alias.name
                if target in known_modules or alias.name in known_modules:
                    pass
                if target_base in known_modules:
                    imports.append(
                        {
                            "type": "function",
                            "target": target_base,
                            "alias": alias.asname or alias.name,
                            "imported_name": alias.name,
                            "line": item.lineno,
                        }
                    )
                elif target in known_modules:
                    imports.append(
                        {
                            "type": "module",
                            "target": target,
                            "alias": alias.asname or alias.name,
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
                            f"Import '{target}' is not resolvable inside this repository.",
                        )
                    )
    return imports, warnings
