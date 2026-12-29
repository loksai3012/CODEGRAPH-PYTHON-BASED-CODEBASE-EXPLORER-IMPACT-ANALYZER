from pathlib import Path

from codegraph.analyzer.graph_builder import build_graph
from codegraph.database.db import Database
from codegraph.graph.graph_store import GraphStore


def test_analysis_persists_across_store_instances_and_delete_cascades(
    demo_repository: Path, tmp_path: Path
):
    source_root = tmp_path / "sources"
    source_root.mkdir()
    source = source_root / "demo"
    source.mkdir()
    for path in demo_repository.iterdir():
        if path.is_file():
            (source / path.name).write_bytes(path.read_bytes())
    nodes, edges, warnings, _ = build_graph(source)
    database = Database(tmp_path / "codegraph.sqlite")
    store = GraphStore(database, source_root)
    metadata = {
        "name": "demo",
        "url": "demo://demo",
        "default_branch": "main",
        "commit_hash": "demo",
        "local_path": str(source),
    }

    repository_id = store.save_analysis(metadata, nodes, edges, warnings)
    reloaded = GraphStore(Database(database.path), source_root)

    assert len(reloaded.get_nodes(repository_id)) == len(nodes)
    assert len(reloaded.get_edges(repository_id)) == len(edges)
    persisted_parameters = {
        node.id: node.parameters for node in reloaded.get_nodes(repository_id)
    }
    assert persisted_parameters == {node.id: node.parameters for node in nodes}
    with database.connect() as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1

    reloaded.delete_repository(repository_id)

    assert reloaded.get_repository(repository_id) is None
    assert not source.exists()
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM edges").fetchone()[0] == 0


def test_deletion_does_not_remove_paths_outside_managed_source_root(tmp_path: Path):
    outside = tmp_path / "keep"
    outside.mkdir()
    (outside / "keep.py").write_text("")
    store = GraphStore(Database(tmp_path / "db.sqlite"), tmp_path / "managed")
    repository_id = store.save_analysis(
        {
            "name": "external",
            "url": "demo://external",
            "default_branch": "main",
            "local_path": str(outside),
        },
        [],
        [],
        [],
    )

    store.delete_repository(repository_id)

    assert (outside / "keep.py").exists()


def test_initialization_adds_parameter_column_to_existing_node_table(
    tmp_path: Path,
):
    database = Database(tmp_path / "legacy.sqlite")
    with database.connect() as connection:
        connection.execute(
            """
            CREATE TABLE repositories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                default_branch TEXT NOT NULL,
                commit_hash TEXT,
                local_path TEXT NOT NULL,
                indexed_at TEXT NOT NULL,
                analysis_status TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE nodes (
                id TEXT NOT NULL,
                repository_id INTEGER NOT NULL,
                type TEXT NOT NULL,
                name TEXT NOT NULL,
                qualified_name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                start_line INTEGER NOT NULL,
                end_line INTEGER NOT NULL,
                PRIMARY KEY (repository_id, id)
            )
            """
        )

    database.initialize()

    with database.connect() as connection:
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(nodes)").fetchall()
        }
    assert "parameters" in columns
