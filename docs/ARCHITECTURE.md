# CodeGraph Architecture

CodeGraph has a small, linear pipeline:

1. `repository_importer.py` validates a canonical GitHub URL and safely downloads a ZIP archive.
2. `repository_scanner.py` finds supported Python files.
3. `ast_parser.py` parses source with `ast.parse`.
4. `symbol_extractor.py` creates module, function, class and method nodes.
5. `import_resolver.py` and `call_resolver.py` find repository-local relationships.
6. `graph_builder.py` combines containment, import and call edges.
7. `graph_store.py` persists nodes and edges in SQLite.
8. `impact_analyzer.py` uses BFS over reverse CALLS adjacency.

The Streamlit components only present persisted graph data and do not reparse a repository after widget interactions.
