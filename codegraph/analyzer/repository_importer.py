"""Safe GitHub public repository archive importer."""

import io
import json
import re
import shutil
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse

from codegraph.config.settings import (
    CODEGRAPH_CACHE_DIR,
    MAX_ARCHIVE_BYTES,
    MAX_EXTRACTED_BYTES,
    MAX_FILE_COUNT,
    MAX_PYTHON_FILE_BYTES,
    NETWORK_TIMEOUT_SECONDS,
)

GITHUB_URL_RE = re.compile(
    r"^https://github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}[A-Za-z0-9])?)"
    r"/([A-Za-z0-9._-]{1,100}?)/?$"
)


class RepositoryImportError(Exception):
    """A user-facing repository import error."""


def parse_github_url(url: str) -> tuple[str, str]:
    url = url.strip()
    match = GITHUB_URL_RE.fullmatch(url)
    if not match:
        raise RepositoryImportError(
            "Enter a canonical public GitHub URL, for example "
            "https://github.com/owner/repository"
        )
    return match.group(1), match.group(2)


def _http_json(url: str) -> dict:
    request = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github+json", "User-Agent": "CodeGraph"}
    )
    try:
        with urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT_SECONDS) as response:
            if response.status != 200:
                raise RepositoryImportError("GitHub returned an unsuccessful response.")
            data = response.read(MAX_ARCHIVE_BYTES + 1)
            if len(data) > MAX_ARCHIVE_BYTES:
                raise RepositoryImportError("GitHub metadata response is unexpectedly large.")
            return json.loads(data)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RepositoryImportError("Repository not found or not public.") from exc
        if exc.code == 403:
            raise RepositoryImportError(
                "GitHub API rate limit or access restriction. Try again later."
            ) from exc
        raise RepositoryImportError(f"GitHub API request failed (HTTP {exc.code}).") from exc
    except (urllib.error.URLError, TimeoutError):
        raise RepositoryImportError(
            "Network access or GitHub is unavailable. Check your connection."
        )


def _validate_redirect(final_url: str, expected_repo_owner: str, expected_repo: str) -> None:
    parsed = urlparse(final_url)
    if parsed.scheme != "https" or parsed.hostname not in {
        "codeload.github.com", "github.com",
    }:
        raise RepositoryImportError("Download redirect was outside an allowed GitHub host.")


def import_repository(url: str, destination_root: Path | None = None) -> dict:
    owner, repo = parse_github_url(url)
    metadata = _http_json(f"https://api.github.com/repos/{owner}/{repo}")
    if metadata.get("private") or metadata.get("archived") is None:
        # archived is not a private indicator; private is the important check.
        pass
    if metadata.get("private"):
        raise RepositoryImportError("Private repositories are not supported.")
    default_branch = metadata.get("default_branch")
    commit_hash = metadata.get("pushed_at") or ""
    if not isinstance(default_branch, str) or not default_branch:
        raise RepositoryImportError("Repository has no usable default branch.")

    base = destination_root or CODEGRAPH_CACHE_DIR
    base.mkdir(parents=True, exist_ok=True)
    local_path = base / f"{owner}-{repo}"
    if local_path.exists():
        shutil.rmtree(local_path)
    local_path.mkdir(parents=True)

    archive_url = f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/{default_branch}"
    request = urllib.request.Request(
        archive_url, headers={"User-Agent": "CodeGraph"}
    )
    try:
        with urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT_SECONDS) as response:
            _validate_redirect(response.geturl(), owner, repo)
            archive = response.read(MAX_ARCHIVE_BYTES + 1)
    except (urllib.error.URLError, TimeoutError):
        shutil.rmtree(local_path, ignore_errors=True)
        raise RepositoryImportError("Unable to download repository archive.")
    if len(archive) > MAX_ARCHIVE_BYTES:
        shutil.rmtree(local_path, ignore_errors=True)
        raise RepositoryImportError("Repository archive exceeds the download size limit.")

    try:
        zf = zipfile.ZipFile(io.BytesIO(archive))
    except zipfile.BadZipFile as exc:
        shutil.rmtree(local_path, ignore_errors=True)
        raise RepositoryImportError("GitHub returned an invalid source archive.") from exc

    extracted_size = 0
    file_count = 0
    root_prefix: str | None = None
    for info in zf.infolist():
        if len(zf.infolist()) > MAX_FILE_COUNT:
            raise RepositoryImportError("Repository contains too many archive entries.")
        name = info.filename
        if name.endswith("/") or info.is_dir():
            continue
        if info.external_attr and (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise RepositoryImportError("Archive contains a symbolic link.")
        if "\x00" in name:
            raise RepositoryImportError("Archive contains an invalid file name.")
        normalized = name.replace("\\", "/")
        if normalized.startswith("/") or ".." in normalized.split("/"):
            raise RepositoryImportError("Archive contains a path traversal entry.")

        parts = normalized.split("/", 1)
        if len(parts) != 2:
            continue
        if root_prefix is None:
            root_prefix = parts[0]
        elif root_prefix != parts[0]:
            continue
        relative = Path(parts[1])
        if relative.suffix.lower() != ".py":
            continue
        if relative.stat if False else False:
            pass
        if info.file_size > MAX_PYTHON_FILE_BYTES:
            raise RepositoryImportError(
                f"Python file exceeds the {MAX_PYTHON_FILE_BYTES // 1024 // 1024} MB limit."
            )
        extracted_size += info.file_size
        file_count += 1
        if file_count > MAX_FILE_COUNT or extracted_size > MAX_EXTRACTED_BYTES:
            raise RepositoryImportError("Repository extracted size or file count exceeds limits.")

        output = local_path / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as source, output.open("wb") as target:
            shutil.copyfileobj(source, target)

    zf.close()
    commit_hash = str(metadata.get("commit", {}).get("sha") or metadata.get("sha") or "")
    if not commit_hash:
        # GitHub's repo endpoint has no commit SHA. Resolve it from the archive's default branch.
        branch_data = _http_json(
            f"https://api.github.com/repos/{owner}/{repo}/commits/{default_branch}"
        )
        commit_hash = str(branch_data.get("sha") or "")

    return {
        "name": metadata.get("name") or repo,
        "url": f"https://github.com/{owner}/{repo}",
        "default_branch": default_branch,
        "commit_hash": commit_hash,
        "local_path": str(local_path),
    }
