"""Download public GitHub Python source archives without executing their contents."""

from __future__ import annotations

import io
import json
import re
import tempfile
import urllib.error
import urllib.request
import uuid
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote, urlparse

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
    r"/([A-Za-z0-9](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9])?)/?$"
)
ALLOWED_API_HOSTS = frozenset({"api.github.com"})
ALLOWED_ARCHIVE_HOSTS = frozenset({"github.com", "codeload.github.com"})
IGNORED_ARCHIVE_PARTS = frozenset(
    {".git", ".venv", "venv", "__pycache__", "site-packages", "build", "dist"}
)
CHUNK_SIZE = 64 * 1024
MAX_METADATA_BYTES = 2 * 1024 * 1024


class RepositoryImportError(Exception):
    """A safe, user-facing error while importing a public repository."""


class _AllowedHostRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_hosts: frozenset[str]) -> None:
        super().__init__()
        self.allowed_hosts = allowed_hosts

    def redirect_request(self, request, response, code, message, headers, new_url):
        parsed = urlparse(new_url)
        try:
            port = parsed.port
        except ValueError as exc:
            raise RepositoryImportError(
                "GitHub redirected the request outside the allowed GitHub hosts."
            ) from exc
        if (
            parsed.scheme != "https"
            or parsed.hostname not in self.allowed_hosts
            or port not in {None, 443}
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise RepositoryImportError(
                "GitHub redirected the request outside the allowed GitHub hosts."
            )
        return super().redirect_request(
            request, response, code, message, headers, new_url
        )


def parse_github_url(url: str) -> tuple[str, str]:
    """Accept only a canonical HTTPS URL for a public GitHub repository."""
    if not isinstance(url, str):
        raise RepositoryImportError(
            "Enter a canonical public GitHub URL, for example "
            "https://github.com/owner/repository"
        )
    match = GITHUB_URL_RE.fullmatch(url.strip())
    if not match:
        raise RepositoryImportError(
            "Enter a canonical public GitHub URL, for example "
            "https://github.com/owner/repository"
        )
    owner, repository = match.groups()
    if repository in {".", ".."}:
        raise RepositoryImportError("The repository name is not valid.")
    return owner, repository


def _open_url(url: str, allowed_hosts: frozenset[str]):
    """Open an HTTPS URL while checking every redirect destination."""
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in allowed_hosts
        or parsed.port not in {None, 443}
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise RepositoryImportError("Request URL is outside the allowed GitHub hosts.")
    opener = urllib.request.build_opener(_AllowedHostRedirectHandler(allowed_hosts))
    request = urllib.request.Request(url, headers={"User-Agent": "CodeGraph"})
    return opener.open(request, timeout=NETWORK_TIMEOUT_SECONDS)


def _read_bounded(response, limit: int) -> bytes:
    chunks = []
    total = 0
    while chunk := response.read(min(CHUNK_SIZE, limit - total + 1)):
        total += len(chunk)
        if total > limit:
            raise RepositoryImportError(
                "Downloaded data exceeds the configured size limit."
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _http_json(url: str) -> dict:
    try:
        with _open_url(url, ALLOWED_API_HOSTS) as response:
            data = _read_bounded(response, MAX_METADATA_BYTES)
        if len(data) > MAX_METADATA_BYTES:
            raise RepositoryImportError(
                "GitHub metadata response is unexpectedly large."
            )
        payload = json.loads(data)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RepositoryImportError("Repository not found or not public.") from exc
        if exc.code in {403, 429}:
            raise RepositoryImportError(
                "GitHub API rate limit or access restriction. Try again later."
            ) from exc
        raise RepositoryImportError(
            f"GitHub API request failed (HTTP {exc.code})."
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RepositoryImportError(
            "Network access or GitHub is unavailable. Check your connection."
        ) from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RepositoryImportError(
            "GitHub returned invalid repository metadata."
        ) from exc
    if not isinstance(payload, dict):
        raise RepositoryImportError("GitHub returned invalid repository metadata.")
    return payload


def _safe_relative_path(archive_name: str, is_directory: bool) -> PurePosixPath:
    normalized = archive_name.replace("\\", "/")
    if is_directory:
        normalized = normalized.rstrip("/")
    path = PurePosixPath(normalized)
    if (
        "\x00" in normalized
        or normalized.startswith("/")
        or any(part in {"", ".", ".."} for part in normalized.split("/"))
        or (path.parts and ":" in path.parts[0])
    ):
        raise RepositoryImportError("Archive contains an unsafe file path.")
    return path


def _extract_python_files(archive: zipfile.ZipFile, destination: Path) -> None:
    entries = archive.infolist()
    if len(entries) > MAX_FILE_COUNT:
        raise RepositoryImportError("Repository archive contains too many entries.")

    root_prefix: str | None = None
    total_extracted = 0
    python_files = 0
    for info in entries:
        relative = _safe_relative_path(info.filename, info.is_dir())
        mode = info.external_attr >> 16
        if mode & 0o170000 == 0o120000:
            raise RepositoryImportError("Archive contains a symbolic link.")
        if info.is_dir():
            continue
        if root_prefix is None:
            root_prefix = relative.parts[0]
        if len(relative.parts) < 2 or relative.parts[0] != root_prefix:
            continue

        source_parts = relative.parts[1:]
        if any(part.lower() in IGNORED_ARCHIVE_PARTS for part in source_parts[:-1]):
            continue
        source_name = source_parts[-1].lower()
        if any(
            part.lower() in {"generated", "generated_files"} for part in source_parts
        ) or source_name.startswith(("generated_", "_generated")):
            continue
        if PurePosixPath(*source_parts).suffix.lower() != ".py":
            continue
        if info.file_size > MAX_PYTHON_FILE_BYTES:
            raise RepositoryImportError(
                f"A Python source file exceeds the "
                f"{MAX_PYTHON_FILE_BYTES // 1024 // 1024} MB limit."
            )

        output = destination.joinpath(*source_parts)
        output.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        python_files += 1
        if python_files > MAX_FILE_COUNT:
            raise RepositoryImportError("Repository contains too many Python files.")
        with archive.open(info) as source, output.open("wb") as target:
            while chunk := source.read(CHUNK_SIZE):
                written += len(chunk)
                total_extracted += len(chunk)
                if written > MAX_PYTHON_FILE_BYTES:
                    raise RepositoryImportError(
                        "A Python source file exceeds the configured size limit."
                    )
                if total_extracted > MAX_EXTRACTED_BYTES:
                    raise RepositoryImportError(
                        "Repository extracted source exceeds the size limit."
                    )
                target.write(chunk)


def import_repository(url: str, destination_root: Path | None = None) -> dict:
    """Fetch GitHub metadata and safely store only bounded Python source files."""
    owner, repository = parse_github_url(url)
    quoted_owner = quote(owner, safe="")
    quoted_repository = quote(repository, safe="")
    metadata = _http_json(
        f"https://api.github.com/repos/{quoted_owner}/{quoted_repository}"
    )
    if metadata.get("private") is True:
        raise RepositoryImportError("Private repositories are not supported.")
    if metadata.get("private") is not False:
        raise RepositoryImportError("GitHub returned invalid repository metadata.")

    default_branch = metadata.get("default_branch")
    if not isinstance(default_branch, str) or not default_branch:
        raise RepositoryImportError("Repository has no usable default branch.")
    branch_path = quote(default_branch, safe="")
    commit_metadata = _http_json(
        "https://api.github.com/repos/"
        f"{quoted_owner}/{quoted_repository}/commits/{branch_path}"
    )
    commit_hash = commit_metadata.get("sha")
    if not isinstance(commit_hash, str):
        raise RepositoryImportError("GitHub did not return the branch commit.")

    base = Path(destination_root or CODEGRAPH_CACHE_DIR).resolve()
    base.mkdir(parents=True, exist_ok=True)
    archive_url = (
        f"https://codeload.github.com/{quoted_owner}/{quoted_repository}"
        f"/zip/refs/heads/{branch_path}"
    )
    try:
        with _open_url(archive_url, ALLOWED_ARCHIVE_HOSTS) as response:
            archive_bytes = _read_bounded(response, MAX_ARCHIVE_BYTES)
    except RepositoryImportError:
        raise
    except urllib.error.HTTPError as exc:
        if exc.code in {403, 429}:
            raise RepositoryImportError(
                "GitHub rate-limited the archive download. Try again later."
            ) from exc
        if exc.code == 404:
            raise RepositoryImportError(
                "The default branch archive could not be found."
            ) from exc
        raise RepositoryImportError(
            f"GitHub archive download failed (HTTP {exc.code})."
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RepositoryImportError(
            "Unable to download the GitHub source archive."
        ) from exc
    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise RepositoryImportError(
            "Repository archive exceeds the download size limit."
        )

    try:
        archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except zipfile.BadZipFile as exc:
        raise RepositoryImportError(
            "GitHub returned an invalid source archive."
        ) from exc

    with archive:
        try:
            with tempfile.TemporaryDirectory(
                prefix=".codegraph-import-", dir=base
            ) as temp:
                staging = Path(temp) / "source"
                staging.mkdir()
                _extract_python_files(archive, staging)
                destination = base / f"{owner}-{repository}-{uuid.uuid4().hex[:12]}"
                staging.rename(destination)
        except RepositoryImportError:
            raise
        except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
            raise RepositoryImportError(
                "The repository archive could not be safely extracted."
            ) from exc

    return {
        "name": metadata.get("name") or repository,
        "url": f"https://github.com/{owner}/{repository}",
        "default_branch": default_branch,
        "commit_hash": commit_hash,
        "local_path": str(destination),
    }
