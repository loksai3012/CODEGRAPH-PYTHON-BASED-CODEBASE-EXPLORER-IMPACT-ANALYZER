from codegraph.analyzer.repository_scanner import scan_python_files


def test_demo_scanner_finds_five_python_files():
    files = scan_python_files("codegraph/examples/demo_repository")
    assert len(files) == 5
