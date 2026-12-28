from codegraph.analyzer.ast_parser import parse_python_file
from codegraph.analyzer.symbol_extractor import extract_symbols


def test_extract_function_class_and_method():
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "sample.py"
        path.write_text(
            "async def load():\n    pass\n\nclass Worker:\n    def run(self):\n        pass\n",
            encoding="utf-8",
        )
        nodes = extract_symbols(parse_python_file(path, "sample.py"))
    names = {node.type: node.name for node in nodes}
    assert names["FUNCTION"] == "load"
    assert names["CLASS"] == "Worker"
    assert names["METHOD"] == "run"
