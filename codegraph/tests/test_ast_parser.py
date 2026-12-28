from codegraph.analyzer.ast_parser import parse_python_file


def test_malformed_file_records_warning(tmp_path):
    path = tmp_path / "broken.py"
    path.write_text("def broken(:\n", encoding="utf-8")
    parsed = parse_python_file(path, "broken.py")
    assert parsed.warnings
    assert parsed.warnings[0].warning_type == "syntax_error"
