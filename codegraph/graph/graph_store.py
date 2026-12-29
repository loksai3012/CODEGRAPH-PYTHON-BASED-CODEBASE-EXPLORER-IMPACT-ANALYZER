"""Graph persistence and retrieval from SQLite."""

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from codegraph.database.db import Database
from codegraph.graph.graph_models import Edge, Node


class GraphStore:
    def __init__(self, database: Database, source_root: Path | None = None):
        self.database = database
        self.source_root = Path(
            source_root or database.path.parent / "repositories"
        ).resolve()
        self.database.initialize()

    def save_analysis(
        self, metadata: dict, nodes: list[Node], edges: list[Edge], warnings: list
    ) -> int:
        with self.database.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO repositories
                (name, url, default_branch, commit_hash, local_path, indexed_at,
                 analysis_status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    metadata["name"],
                    metadata["url"],
                    metadata["default_branch"],
                    metadata.get("commit_hash", ""),
                    metadata["local_path"],
                    datetime.now(UTC).isoformat(),
                    "completed",
                ),
            )
            repository_id = int(cursor.lastrowid)
            connection.executemany(
                """
                INSERT OR IGNORE INTO nodes
                (id, repository_id, type, name, qualified_name, file_path,
                 start_line, end_line, parameters)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        n.id,
                        repository_id,
                        n.type,
                        n.name,
                        n.qualified_name,
                        n.file_path,
                        n.start_line,
                        n.end_line,
                        json.dumps(n.parameters),
                    )
                    for n in nodes
                ],
            )
            for edge in edges:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO edges
                    (repository_id, source_node_id, target_node_id, relationship_type,
                     source_file, source_line, resolution_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        repository_id,
                        edge.source,
                        edge.target,
                        edge.relationship_type,
                        edge.source_file,
                        edge.source_line,
                        edge.resolution_status,
                    ),
                )
            connection.executemany(
                """
                INSERT INTO analysis_warnings
                (repository_id, file_path, line_number, warning_type, message)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        repository_id,
                        w.file_path,
                        w.line_number,
                        w.warning_type,
                        w.message,
                    )
                    for w in warnings
                ],
            )
        return repository_id

    def list_repositories(self) -> list[dict]:
        with self.database.connect() as connection:
            return [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM repositories ORDER BY id DESC"
                ).fetchall()
            ]

    def get_repository(self, repository_id: int) -> dict | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM repositories WHERE id = ?", (repository_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_nodes(self, repository_id: int) -> list[Node]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM nodes
                WHERE repository_id = ?
                ORDER BY file_path, start_line, id
                """,
                (repository_id,),
            ).fetchall()
        return [
            Node(
                row["id"],
                row["type"],
                row["name"],
                row["qualified_name"],
                row["file_path"],
                row["start_line"],
                row["end_line"],
                tuple(json.loads(row["parameters"] or "[]")),
            )
            for row in rows
        ]

    def get_edges(self, repository_id: int) -> list[Edge]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM edges
                WHERE repository_id = ?
                ORDER BY relationship_type, source_file, source_line, source_node_id
                """,
                (repository_id,),
            ).fetchall()
        return [
            Edge(
                row["source_node_id"],
                row["target_node_id"],
                row["relationship_type"],
                row["source_file"],
                row["source_line"],
                row["resolution_status"],
            )
            for row in rows
        ]

    def get_warnings(self, repository_id: int) -> list[dict]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM analysis_warnings WHERE repository_id = ?",
                (repository_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_repository(self, repository_id: int) -> None:
        repository = self.get_repository(repository_id)
        if not repository:
            return
        with self.database.connect() as connection:
            connection.execute(
                "DELETE FROM repositories WHERE id = ?", (repository_id,)
            )
        local_path = repository["local_path"]
        if local_path:
            path = Path(local_path).resolve()
            if path != self.source_root and path.is_relative_to(self.source_root):
                if path.is_dir():
                    shutil.rmtree(path)
                elif path.exists():
                    path.unlink()
