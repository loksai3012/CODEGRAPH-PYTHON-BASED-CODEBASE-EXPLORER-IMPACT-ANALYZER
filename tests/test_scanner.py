from pathlib import Path

from codegraph.analyzer.repository_scanner import scan_python_files


def test_scans_only_supported_python_files_and_ignores_generated_dirs(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "entry.py").write_text("def main(): pass\n")
    (tmp_path / "src" / "notes.txt").write_text("not Python")
    (tmp_path / ".venv" / "lib").mkdir(parents=True)
    (tmp_path / ".venv" / "lib" / "ignored.py").write_text("")
    (tmp_path / "generated").mkdir()
    (tmp_path / "generated" / "built.py").write_text("")
    (tmp_path / "generated_output.py").write_text("")

    files = scan_python_files(tmp_path)

    assert [path.relative_to(tmp_path).as_posix() for path in files] == ["src/entry.py"]


def test_scanner_does_not_follow_python_symlinks(tmp_path: Path):
    outside = tmp_path.parent / "outside.py"
    outside.write_text("def hidden(): pass\n")
    (tmp_path / "linked.py").symlink_to(outside)

    assert scan_python_files(tmp_path) == []
