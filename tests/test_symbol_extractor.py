import ast

from codegraph.analyzer.ast_parser import ParsedPythonFile
from codegraph.analyzer.symbol_extractor import extract_symbols


def test_extracts_functions_async_classes_methods_and_source_lines():
    source = """\
async def load():
    return None

class Service:
    def run(self, value):
        return value
"""
    nodes = extract_symbols(ParsedPythonFile("pkg/service.py", ast.parse(source)))

    assert [(node.type, node.name, node.start_line) for node in nodes] == [
        ("MODULE", "pkg.service", 1),
        ("FUNCTION", "load", 1),
        ("CLASS", "Service", 4),
        ("METHOD", "run", 5),
    ]
    assert nodes[-1].end_line == 6
    assert nodes[1].parameters == ()
    assert nodes[-1].parameters == ("self", "value")


def test_extracts_positional_only_keyword_only_and_variadic_parameters():
    nodes = extract_symbols(
        ParsedPythonFile(
            "service.py",
            ast.parse("def configure(name, /, *items, required, **options): pass\n"),
        )
    )

    assert nodes[1].parameters == ("name", "*items", "required", "**options")


def test_duplicate_function_names_in_modules_get_distinct_ids():
    first = extract_symbols(
        ParsedPythonFile("first.py", ast.parse("def handle(): pass\n"))
    )
    second = extract_symbols(
        ParsedPythonFile("second.py", ast.parse("def handle(): pass\n"))
    )

    assert first[1].id != second[1].id
