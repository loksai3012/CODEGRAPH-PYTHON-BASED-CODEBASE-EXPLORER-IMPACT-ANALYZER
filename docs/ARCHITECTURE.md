# CodeGraph Architecture

## Overview

CodeGraph is a single-process Streamlit application. It downloads bounded
public GitHub source archives, scans `.py` files, parses each file with the
running Python interpreter's `ast` module, resolves selected repository-local
relationships, persists the resulting graph in SQLite, and displays it in
Streamlit/Plotly.

```mermaid
flowchart TD
    A[Canonical GitHub URL] --> B[GitHub metadata API]
    B --> C[Default branch ZIP]
    C --> D[Validate and extract .py files]
    D --> E[Repository scanner]
    E --> F[ast.parse]
    F --> G[Symbol extractor]
    F --> H[Import resolver]
    G --> I[Call resolver]
    H --> I
    I --> J[Directed graph builder]
    J --> K[(SQLite)]
    K --> L[Dashboard and explorer]
    K --> M[Reverse CALLS adjacency + BFS]
    L --> N[Plotly graph]
    M --> O[Potential impact results]
```

## Modules

| Module | Responsibility |
| --- | --- |
| `codegraph/analyzer/repository_importer.py` | Validate a public GitHub URL; fetch metadata/default-branch SHA and archive; enforce host, byte, path, and ZIP-entry constraints; save only Python files. |
| `codegraph/analyzer/repository_scanner.py` | Find supported `.py` files in deterministic path order and skip virtual environments, build output, generated paths, and symlinks. |
| `codegraph/analyzer/ast_parser.py` | Decode UTF-8 and call `ast.parse`; return file-scoped syntax/encoding warnings. |
| `codegraph/analyzer/symbol_extractor.py` | Create module, top-level function, class, and direct method nodes with source ranges and IDs. |
| `codegraph/analyzer/import_resolver.py` | Resolve internal modules and top-level imported functions, including aliases and relative paths. |
| `codegraph/analyzer/call_resolver.py` | Resolve confident local/imported/module-qualified function calls and same-class `self` calls. |
| `codegraph/analyzer/graph_builder.py` | Coordinate the pipeline, add `CONTAINS`/`IMPORTS`/`CALLS` edges, deduplicate warnings/edges, and compute observed statistics. |
| `codegraph/graph/graph_models.py` | Immutable `Node` and `Edge` dataclasses. |
| `codegraph/graph/impact_analyzer.py` | Build reverse call adjacency and run bounded caller-first BFS with path reconstruction. |
| `codegraph/graph/graph_visualizer.py` | Select a bounded neighborhood and create a stable, circular Plotly graph with directional arrows and selection data. |
| `codegraph/database/db.py` | Initialize SQLite tables/indexes and provide foreign-key-enabled transactional connections. |
| `codegraph/graph/graph_store.py` | Save/load graph records and restrict source deletion to the configured managed source root. |
| `codegraph/components/` | Keep repository controls, statistics, symbol/source explorer, and impact output separate. |
| `codegraph/app.py` | Compose the Streamlit UI and preserve selection/results in session state. |

## Data model

`Node` contains `id`, `type`, `name`, `qualified_name`, `file_path`,
`start_line`, `end_line`, and function/method parameter names. IDs include a
module path, name, and line where applicable, for example
`function:auth_service:login_user:4`.

`Edge` contains `source`, `target`, `relationship_type`, `source_file`,
optional `source_line`, and `resolution_status`. Calls always point from
caller to callee. Duplicate edges are suppressed using their source, target,
relationship, evidence file, and evidence line.

SQLite stores repository records and scopes node/edge IDs to a repository.
The `nodes.parameters` JSON text column preserves function/method parameter
names across application restarts; older databases add it with a default
during initialization.
Foreign keys cascade deletion to graph rows; unique constraints and indexes
protect common lookups. Every connection enables `PRAGMA foreign_keys = ON`;
`Database.connect()` commits on success, rolls back on error, and closes.

## Import and trust boundary

Only a strict `https://github.com/{owner}/{repository}` URL is accepted. API
requests go to `api.github.com`; archive requests go to
`codeload.github.com` and redirects are constrained to GitHub hosts. The
repository default branch and commit SHA are obtained from the GitHub API.

Archive handling validates every entry path before use, rejects absolute,
traversal, and symlink entries, and writes into a temporary directory below
the managed data root. Only Python source is written, with bounded source
file count, total size, and individual file size. The completed extraction is
renamed to a fresh managed directory. No imported code is executed and no
third-party dependency is installed.

## Resolution rules

The import resolver creates module names from repository-relative paths and
resolves only module-level imports against modules/functions gathered from
that repository. It supports `from module import function [as alias]`,
`import module [as alias]`, relative forms, and package initializer modules.
It does not query
`sys.path`, import modules, or inspect installed packages.

The call resolver visits only top-level function and direct class-method
bodies. It supports a same-module function name, an imported function alias,
a module alias followed by a function attribute, and `self.method()` in the
same class. Calls inside nested functions/lambdas are intentionally not
associated with an outer function. Ambiguous and unsupported calls yield
warnings, not edges.

## Impact algorithm

`CALLS` edges point from caller to callee, but impact asks which callers depend
on a selected function. `analyze_impact()` builds a reverse adjacency mapping
from callee IDs to caller IDs. It initializes a `deque` with the target and
depth zero, then explores callers breadth-first. The visited set prevents
cycles and recursion from repeating work. Parent links point from each
discovered caller to the node that discovered it; following those links back
to the target produces an ordered impact path.

The traversal respects a maximum depth from one through three and records the
shortest discovery depth. BFS takes O(V + E) time on the visited part of the
call graph; reverse adjacency construction scans the call-edge list once.

## Streamlit and graph layout

Streamlit reruns the application on widget changes. The application keeps the
active repository, selected symbol, and computed impact result in
`st.session_state`; it loads stored nodes/edges on reruns rather than
reparsing source. Re-analysis occurs only after an import/demo action.

The Plotly graph uses deterministic circular coordinates and arrow annotations
to show directed relationships. Plotly marker `customdata` stores stable node
IDs, and the graph is limited to a selected neighborhood. Its native point
selection is an enhancement; the searchable selector remains the reliable
alternative.

## Limitations

Static analysis cannot infer every runtime relationship. Dynamic dispatch,
reflection, monkey-patching, complex decorators, dependency injection,
callbacks, nested closures, and generated code are not resolved. Parser support
is bounded by the Python interpreter running CodeGraph. Results indicate
potential impact from confirmed static edges, not runtime certainty.

## Validation

Automated tests include focused unit coverage, an end-to-end analysis of the
real five-file demo repository, SQLite persistence and deletion tests, and a
Streamlit `AppTest` for loading/search/impact. `docs/EVALUATION.md` includes
the manual browser checklist. See the README for exact installation and
execution commands.
