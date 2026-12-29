import zipfile
from io import BytesIO
from pathlib import Path
from urllib.request import Request

import pytest

from codegraph.analyzer import repository_importer as importer
from codegraph.analyzer.repository_importer import (
    RepositoryImportError,
    _extract_python_files,
    parse_github_url,
)


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/owner/repo",
        "https://github.com.evil.test/owner/repo",
        "https://github.com/owner/repo/tree/main",
        "https://user@github.com/owner/repo",
        "https://github.com/owner/../repo",
    ],
)
def test_rejects_noncanonical_urls(url: str):
    with pytest.raises(RepositoryImportError):
        parse_github_url(url)


def test_accepts_public_repository_url_and_trailing_slash():
    assert parse_github_url("https://github.com/example/project/") == (
        "example",
        "project",
    )


def test_archive_extracts_python_only_and_blocks_path_traversal(tmp_path: Path):
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("project-main/src/app.py", "def run(): pass\n")
        archive.writestr("project-main/README.md", "ignored")
    buffer.seek(0)
    output = tmp_path / "output"
    output.mkdir()

    with zipfile.ZipFile(buffer) as archive:
        _extract_python_files(archive, output)

    assert (output / "src" / "app.py").is_file()
    assert not (output / "README.md").exists()

    malicious = BytesIO()
    with zipfile.ZipFile(malicious, "w") as archive:
        archive.writestr("project/../escape.py", "bad")
    malicious.seek(0)
    with zipfile.ZipFile(malicious) as archive:
        with pytest.raises(RepositoryImportError, match="unsafe file path"):
            _extract_python_files(archive, output)


def test_archive_rejects_symlinks_and_oversized_python_files(
    tmp_path: Path, monkeypatch
):
    output = tmp_path / "output"
    output.mkdir()
    symlink_archive = BytesIO()
    with zipfile.ZipFile(symlink_archive, "w") as archive:
        info = zipfile.ZipInfo("project/link.py")
        info.create_system = 3
        info.external_attr = 0o120777 << 16
        archive.writestr(info, "target.py")
    symlink_archive.seek(0)
    with zipfile.ZipFile(symlink_archive) as archive:
        with pytest.raises(RepositoryImportError, match="symbolic link"):
            _extract_python_files(archive, output)

    monkeypatch.setattr(importer, "MAX_PYTHON_FILE_BYTES", 4)
    large_archive = BytesIO()
    with zipfile.ZipFile(large_archive, "w") as archive:
        archive.writestr("project/large.py", "12345")
    large_archive.seek(0)
    with zipfile.ZipFile(large_archive) as archive:
        with pytest.raises(RepositoryImportError, match="exceeds"):
            _extract_python_files(archive, output)


def test_import_uses_default_branch_and_records_commit(tmp_path: Path, monkeypatch):
    archive_bytes = BytesIO()
    with zipfile.ZipFile(archive_bytes, "w") as archive:
        archive.writestr("project-main/app.py", "def app(): pass\n")
    responses = iter(
        [
            {"name": "project", "private": False, "default_branch": "main"},
            {"sha": "abc123"},
        ]
    )
    monkeypatch.setattr(importer, "_http_json", lambda _: next(responses))
    monkeypatch.setattr(
        importer,
        "_open_url",
        lambda *_: BytesIO(archive_bytes.getvalue()),
    )

    metadata = importer.import_repository(
        "https://github.com/example/project", tmp_path
    )

    assert metadata["default_branch"] == "main"
    assert metadata["commit_hash"] == "abc123"
    assert (Path(metadata["local_path"]) / "app.py").read_text() == "def app(): pass\n"


def test_redirect_handler_rejects_non_github_host():
    handler = importer._AllowedHostRedirectHandler(importer.ALLOWED_ARCHIVE_HOSTS)
    request = Request("https://codeload.github.com/example/project")

    with pytest.raises(RepositoryImportError, match="outside the allowed"):
        handler.redirect_request(
            request,
            None,
            302,
            "Found",
            {},
            "https://attacker.example/archive.zip",
        )


@pytest.mark.parametrize(
    "url",
    [
        "https://codeload.github.com:8443/example/project",
        "https://user@codeload.github.com/example/project",
    ],
)
def test_redirect_handler_rejects_nonstandard_ports_and_userinfo(url: str):
    handler = importer._AllowedHostRedirectHandler(importer.ALLOWED_ARCHIVE_HOSTS)

    with pytest.raises(RepositoryImportError, match="outside the allowed"):
        handler.redirect_request(
            Request("https://codeload.github.com/example/project"),
            None,
            302,
            "Found",
            {},
            url,
        )
