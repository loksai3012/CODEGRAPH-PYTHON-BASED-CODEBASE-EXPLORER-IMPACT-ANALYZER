"""Repository Python-file discovery."""

from pathlib import Path

IGNORED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "site-packages",
    "build",
    "dist",
    "node_modules",
}


def scan_python_files(root: Path) -> list[Path]:
    """Return supported Python source files below root, in stable order."""
    root = root.resolve()
    files: list[Path] = []
    for path in root.rglob("*"):
        try:
            relative = path.relative_to(root)
        except ValueError:
            continue
        if path.is_symlink() or not path.is_file() or path.suffix.lower() != ".py":
            continue
        if any(part in IGNORED_DIRECTORIES for part in relative.parts[:-1]):
            continue
        if any(
            part.lower() in {"generated", "generated_files"}
            for part in relative.parts[:-1]
        ):
            continue
        if path.name.lower().startswith(("generated_", "_generated")):
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(root).as_posix())
