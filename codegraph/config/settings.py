"""Application settings."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DATABASE_PATH = DATA_DIR / "codegraph.db"
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_EXTRACTED_BYTES = 250 * 1024 * 1024
MAX_FILE_COUNT = 20_000
MAX_PYTHON_FILE_BYTES = 2 * 1024 * 1024
NETWORK_TIMEOUT_SECONDS = 20
GITHUB_API_HOST = "api.github.com"
GITHUB_HOST = "github.com"
CODEGRAPH_CACHE_DIR = DATA_DIR / "repositories"
