"""Safe AST parsing helpers."""

import ast
import tokenize
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AnalysisWarning:
    file_path: str
    line_number: int | None
    warning_type: str
    message: str


@dataclass
class ParsedPythonFile:
    file_path: str
    tree: ast.Module
    warnings: list[AnalysisWarning] = field(default_factory=list)


def parse_python_file(path: Path, relative_path: str | None = None) -> ParsedPythonFile:
    path = Path(path)
    display_path = relative_path or path.as_posix()
    try:
        with tokenize.open(path) as source_file:
            text = source_file.read()
        tree = ast.parse(text, filename=display_path)
        return ParsedPythonFile(display_path, tree)
    except (UnicodeDecodeError, LookupError):
        warning = AnalysisWarning(
            display_path, None, "encoding_error", "File could not be decoded as UTF-8."
        )
        return ParsedPythonFile(
            display_path, ast.Module(body=[], type_ignores=[]), [warning]
        )
    except OSError:
        warning = AnalysisWarning(
            display_path, None, "read_error", "File could not be read."
        )
        return ParsedPythonFile(
            display_path, ast.Module(body=[], type_ignores=[]), [warning]
        )
    except SyntaxError as exc:
        warning = AnalysisWarning(
            display_path,
            exc.lineno,
            "syntax_error",
            f"Could not parse Python syntax: {exc.msg}",
        )
        return ParsedPythonFile(
            display_path, ast.Module(body=[], type_ignores=[]), [warning]
        )
