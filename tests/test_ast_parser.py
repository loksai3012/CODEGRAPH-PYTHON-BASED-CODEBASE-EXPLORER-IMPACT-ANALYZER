from pathlib import Path

from codegraph.analyzer.ast_parser import parse_python_file


def test_parses_python_and_preserves_relative_file_path(tmp_path: Path):
    source = tmp_path / "source.py"
    source.write_text("def greeting():\n    return 'hello'\n")

    parsed = parse_python_file(source, "pkg/source.py")

    assert parsed.file_path == "pkg/source.py"
    assert parsed.tree.body[0].name == "greeting"
    assert parsed.warnings == []


def test_malformed_python_returns_warning_and_does_not_raise(tmp_path: Path):
    source = tmp_path / "broken.py"
    source.write_text("def broken(:\n")

    parsed = parse_python_file(source, "broken.py")

    assert parsed.tree.body == []
    assert parsed.warnings[0].warning_type == "syntax_error"
    assert parsed.warnings[0].line_number == 1


def test_unreadable_file_returns_warning_and_does_not_raise(tmp_path: Path):
    parsed = parse_python_file(tmp_path / "missing.py", "missing.py")

    assert parsed.tree.body == []
    assert parsed.warnings[0].warning_type == "read_error"


def test_honors_python_source_encoding_cookie(tmp_path: Path):
    source = tmp_path / "latin.py"
    source.write_bytes("# coding: latin-1\nlabel = 'caf\xe9'\n".encode("latin-1"))

    parsed = parse_python_file(source, "latin.py")

    assert parsed.tree.body[0].value.value == "caf\N{LATIN SMALL LETTER E WITH ACUTE}"
    assert parsed.warnings == []
