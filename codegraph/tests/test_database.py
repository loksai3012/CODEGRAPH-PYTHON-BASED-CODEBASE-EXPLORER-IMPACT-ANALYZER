from codegraph.database.db import Database
from codegraph.graph.graph_models import Node
from codegraph.graph.graph_store import GraphStore


def test_database_persists_repository(tmp_path):
    store = GraphStore(Database(tmp_path / "test.db"))
    node = Node("function:test:demo:1", "FUNCTION", "demo", "test:demo", "test.py", 1, 2)
    repository_id = store.save_analysis(
        {
            "name": "test",
            "url": "demo://test",
            "default_branch": "main",
            "commit_hash": "abc",
            "local_path": str(tmp_path),
        },
        [node],
        [],
        [],
    )
    assert store.get_repository(repository_id)["name"] == "test"
    assert store.get_nodes(repository_id)[0].name == "demo"
