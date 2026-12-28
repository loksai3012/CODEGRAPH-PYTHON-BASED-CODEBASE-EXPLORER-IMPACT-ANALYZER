# CodeGraph Interview Guide

## Product

CodeGraph helps developers understand relationships in unfamiliar Python repositories. It imports public source archives, extracts symbols with AST, builds a graph, persists it, and reverses CALLS edges for potential impact analysis. It does not execute repository code or use an AI model for graph reasoning.

## AST and traversal

AST means Abstract Syntax Tree. `ast.parse()` converts source text into Python syntax nodes. `ast_parser.py` uses `ast.parse(path.read_text())` and records `SyntaxError` or encoding warnings. `ast.NodeVisitor` is a supported traversal style for the future; the current implementation uses targeted AST walks and top-level node iteration for readability.

`symbol_extractor.py::extract_symbols` creates MODULE nodes, top-level FUNCTION nodes, CLASS nodes and direct METHOD nodes. IDs include module, name and line, keeping duplicate names in separate files distinct.

## Imports and calls

`import_resolver.py::resolve_imports` converts file paths to module names and only creates records when targets exist in the repository module set. `call_resolver.py::resolve_calls` supports same-module names, imported names and aliases, module-qualified calls, and `self.method()` calls. Unsupported calls become warnings instead of inferred edges.

## Graph model

`graph_models.py` defines frozen `Node` and `Edge` dataclasses. CONTAINS edges connect modules to functions/classes and classes to methods. IMPORTS edges connect internal modules. CALLS edges are directed from caller to callee. `graph_builder.py::build_graph` de-duplicates edges and returns actual repository statistics.

The forward adjacency can be viewed as `source -> targets`; BFS in `impact_analyzer.py::analyze_impact` builds reverse adjacency `callee -> callers`.

## BFS

The target starts in a queue with depth zero. Dequeue a callee, examine its reverse callers, mark them visited, assign the shortest discovery depth and parent, and continue to the requested depth. A visited set prevents cycles and duplicate traversal. The relationship path is reconstructed from parent links. Complexity is O(V + E) for visited nodes and examined CALLS edges.

## SQLite and Streamlit

`db.py` initializes the tables and foreign keys. `graph_store.py` runs graph inserts in a transaction and reloads dataclass objects for reruns. Streamlit reruns widget code but is not reparsing; repository imports build and persist only on explicit actions.

`graph_visualizer.py::create_graph_figure` creates a circular Plotly layout. A neighborhood is selected from the target and nearby edges. Streamlit's `on_select="rerun"` and `selection_mode="points"` provide point selection alongside the reliable symbol selector.

## Limitations

Static analysis cannot infer every runtime call. It cannot safely resolve dynamic dispatch, reflection, arbitrary object dependencies, dynamic imports, monkey patching or nested closures. Package syntax is supported only where module names can be derived from repository paths.

## Interview questions

1. **What problem does CodeGraph solve?** It identifies static source relationships and potential upstream impact.
2. **Why AST instead of regex?** AST understands Python syntax and source locations while regex is brittle.
3. **What does `ast.parse()` do?** It parses source text into syntax nodes and raises `SyntaxError` when needed.
4. **Why record malformed files as warnings?** One bad file should not prevent analysis of the rest.
5. **What node types exist?** MODULE, FUNCTION, CLASS and METHOD.
6. **How are IDs unique?** They include type, module, symbol name and source line.
7. **How are top-level functions found?** Direct `ast.FunctionDef` or `ast.AsyncFunctionDef` children of the module are inspected.
8. **How are methods found?** Direct function members of `ast.ClassDef` nodes are extracted.
9. **How are module names derived?** Repository-relative `.py` paths are converted to dotted module names.
10. **What does named import resolution support?** `from module import name` and aliasing.
11. **How do module aliases work?** `import module as alias` is stored and `alias.name()` is matched.
12. **How are relative imports handled?** The importer computes a package-relative base from the file path and import level.
13. **What calls are unsupported?** Dynamic and arbitrary object calls are left unresolved.
14. **Why is CALLS caller-to-callee?** It reflects execution ownership and enables reverse traversal for impact.
15. **What is reverse adjacency?** It maps each callee to the callers that point to it.
16. **Why BFS instead of DFS?** BFS exposes shortest discovery depth and supports direct versus indirect impact.
17. **Why is visited needed?** It prevents revisiting recursive/circular graphs and bounds cycles.
18. **How are dependency paths reconstructed?** Parent links are followed backward and reversed.
19. **Why use SQLite?** It is local, standard-library, transactional and persistent.
20. **How does Streamlit persist selections?** Widget values and graph state are stored in `st.session_state`.
21. **Why is GraphRAG unnecessary?** Graph traversal is deterministic and source-backed in Version 1.
22. **How are duplicate edges prevented?** Graph keys combine source, target, relationship and source line.

## Manual BFS example

For `verify_token -> login_user` etc., reverse adjacency is:

- `verify_token`: `login_user`, `refresh_session`
- `login_user`: `handle_login`

Starting at `verify_token`, BFS visits the direct callers at depth 1, then `handle_login` at depth 2. `generate_report` is never discovered because it has no reverse CALLS path.
