"""SQLite persistence using the standard library."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS repositories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    default_branch TEXT NOT NULL,
    commit_hash TEXT,
    local_path TEXT NOT NULL,
    indexed_at TEXT NOT NULL,
    analysis_status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS nodes (
    id TEXT NOT NULL,
    repository_id INTEGER NOT NULL,
    type TEXT NOT NULL,
    name TEXT NOT NULL,
    qualified_name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    parameters TEXT NOT NULL DEFAULT '[]',
    PRIMARY KEY (repository_id, id),
    FOREIGN KEY (repository_id) REFERENCES repositories(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repository_id INTEGER NOT NULL,
    source_node_id TEXT NOT NULL,
    target_node_id TEXT NOT NULL,
    relationship_type TEXT NOT NULL,
    source_file TEXT NOT NULL,
    source_line INTEGER,
    resolution_status TEXT NOT NULL DEFAULT 'resolved',
    FOREIGN KEY (repository_id) REFERENCES repositories(id) ON DELETE CASCADE,
    UNIQUE (
        repository_id, source_node_id, target_node_id, relationship_type,
        source_file, source_line
    )
);
CREATE TABLE IF NOT EXISTS analysis_warnings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repository_id INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    line_number INTEGER,
    warning_type TEXT NOT NULL,
    message TEXT NOT NULL,
    FOREIGN KEY (repository_id) REFERENCES repositories(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_nodes_repo ON nodes(repository_id);
CREATE INDEX IF NOT EXISTS idx_edges_repo ON edges(repository_id);
CREATE INDEX IF NOT EXISTS idx_edges_source ON edges(repository_id, source_node_id);
CREATE INDEX IF NOT EXISTS idx_edges_target ON edges(repository_id, target_node_id);
CREATE INDEX IF NOT EXISTS idx_warnings_repo ON analysis_warnings(repository_id);
"""


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(nodes)").fetchall()
            }
            if "parameters" not in columns:
                connection.execute(
                    "ALTER TABLE nodes ADD COLUMN parameters TEXT NOT NULL DEFAULT '[]'"
                )
