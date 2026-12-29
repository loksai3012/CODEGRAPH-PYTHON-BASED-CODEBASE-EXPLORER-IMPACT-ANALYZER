# CodeGraph

**Understand your code before changing it.**

CodeGraph is a local Python codebase explorer and change-impact analyzer. Give it
a public GitHub repository (or load the bundled demo), and it statically parses
Python source, builds an interactive graph of modules and symbols, and traces
which functions may be affected when a function changes.

## Why CodeGraph?

When a developer joins an unfamiliar project or prepares a change, finding all
the callers of a function and following those relationships through several
files is tedious. CodeGraph gathers those relationships in one place. It is
intended as a practical aid for understanding code, not as a guarantee about
runtime behavior.

Typical uses:

- Explore the functions and classes in an unfamiliar Python project.
- Inspect supported cross-file imports and function calls.
- Find direct and transitive callers before editing a function.
- Review source locations and the evidence path behind a potential impact.

## Version 1 features

- Import and index public GitHub repositories from their default branch, or
  load the five-file demo project.
- Extract modules, top-level normal and async functions, classes, and
  class-level methods with line locations.
- Resolve a limited set of same-module calls, imported functions and aliases,
  module-qualified calls, relative imports, and `self.method()` calls.
- Browse, search, select, and inspect symbols in a focused Plotly dependency
  graph and source preview.
- Traverse callers upstream with breadth-first search (BFS), at a maximum
  depth of one to three.
- Persist repository metadata, graph records, and warnings in SQLite.
- Delete an imported repository and its managed local source directory from
  the sidebar.

### Screenshots

No screenshots are included yet. The browser verification checklist in
[`docs/EVALUATION.md`](docs/EVALUATION.md) describes how to capture and review
the interactive workflow without presenting mockups as working screenshots.

## Architecture

```mermaid
flowchart LR
    User[User] --> UI[Streamlit UI]
    UI --> Import[GitHub importer]
    Import -->|bounded Python files| Scanner[Repository scanner]
    Scanner --> Parser[Python AST parser]
    Parser --> Resolver[Import and call resolvers]
    Resolver --> Builder[Graph builder]
    Builder --> Models[Node and Edge dataclasses]
    Models --> SQLite[(SQLite graph store)]
    UI --> Plotly[Focused Plotly graph]
    UI --> BFS[Impact analyzer]
    SQLite --> BFS
    BFS --> UI
```

The root `app.py` is the supported Streamlit launcher. Analysis modules are
under `codegraph/analyzer/`, graph algorithms and persistence adapters are
under `codegraph/graph/`, SQL schema and connections are under
`codegraph/database/`, and Streamlit widgets are under `codegraph/components/`.
More detail is in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Technology choices

| Technology | Use |
| --- | --- |
| Python 3.12 | Application and analyzer; the parser accepts the grammar of the interpreter running it. |
| `ast` | Built-in syntax tree parser; no repository code is imported or executed. |
| Streamlit | Small Python-only user interface and native chart-selection events. |
| Plotly graph objects | Zoomable, pannable directed dependency visualization. |
| `sqlite3` | Persistent local graph and repository records without a server. |
| `urllib`, `zipfile`, `pathlib`, `tempfile` | Standard-library network import and safe archive handling. |
| `collections.deque` | BFS queue for upstream impact traversal. |
| pytest, Streamlit `AppTest`, Ruff | Unit/integration/UI tests, lint, and formatting checks. |

Runtime dependencies are pinned in `requirements.txt`. Development dependencies
are pinned in `requirements-dev.txt`; the tested interpreter is Python 3.12.3.

## How analysis works

### Parse and extract symbols

`ast.parse()` turns source text into Python's abstract syntax tree. The analyzer
uses AST node types rather than regular expressions: `FunctionDef` and
`AsyncFunctionDef` represent functions, `ClassDef` represents classes,
`Import`/`ImportFrom` represent imports, and `Call` represents call sites.
`codegraph/analyzer/ast_parser.py` turns syntax and decoding failures into
warnings, so one malformed file does not stop the repository analysis.

`codegraph/analyzer/symbol_extractor.py` creates stable IDs that include module,
symbol name, and source line, for example:

```text
module:auth_service
function:auth_service:login_user:4
method:auth_service:AuthManager.validate:20
```

Function and method nodes also retain parameter names, including
positional-only and variadic markers, for symbol inspection.

The supported symbol set is deliberately small: modules, top-level functions,
classes, and methods defined directly in classes. Nested functions are not
extracted, and lambda-based call relationships are not resolved.

### Resolve imports and calls

`codegraph/analyzer/import_resolver.py` converts repository paths to module
names and resolves only module-level imports against the analyzed repository's
own module and function indexes. It supports named imports and aliases, simple
module imports, package `__init__.py` modules, and relative imports. Standard-library and
third-party modules are not resolved as internal dependencies.

`codegraph/analyzer/call_resolver.py` conservatively resolves calls to a
same-module function, an imported function (including an alias), a
module-qualified function, or a method reached through `self` in the same
class. An ambiguous or unsupported call is recorded as an analysis warning;
CodeGraph does not invent a call edge.

### Graph direction and impact analysis

The graph uses `Node` and `Edge` dataclasses in
`codegraph/graph/graph_models.py`.

| Relationship | Direction |
| --- | --- |
| `CONTAINS` | Module → function/class; class → method |
| `IMPORTS` | Importing module → imported internal module |
| `CALLS` | Caller → callee |

`GraphStore` persists the graph in SQLite; `codegraph/graph/graph_visualizer.py`
renders a bounded neighborhood with a deterministic circular layout. The
visualizer uses node IDs as Plotly point custom data and highlights the
selected node and its immediate neighbors.

For impact analysis, the target is the potentially changed callee. Since
`CALLS` points caller-to-callee, `codegraph/graph/impact_analyzer.py` builds
reverse adjacency and runs BFS from the target to its callers. A visited set
prevents loops; BFS records the shortest discovery depth and a reconstructable
path. Its traversal is **O(V + E)** in the visited nodes and examined
relationships (building reverse adjacency scans the call edges once).

The report describes **potential impact based on statically resolved
dependencies**, not guaranteed runtime impact.

## Demo walkthrough

The included files in `codegraph/examples/demo_repository/` are real Python
source parsed by the normal pipeline:

```text
auth_controller.handle_login → auth_service.login_user
auth_service.login_user → auth_tokens.verify_token
session_service.refresh_session → auth_tokens.verify_token
```

`auth_service.py` imports `verify_token` as `check_token`, demonstrating alias
resolution. `unrelated.generate_report` is intentionally disconnected.

To inspect the expected impact:

1. Start CodeGraph and click **Load Demo Project**.
2. Search for `verify_token` in Code Explorer and select it.
3. Open **Impact Analysis**, choose depth **2**, and click **Analyze Impact**.

Expected results:

```text
Depth 1: login_user(), refresh_session()
Depth 2: handle_login()
Excluded: generate_report()
```

The integration and `AppTest` tests verify those exact relationships and the
unrelated-function exclusion using the actual analyzer.

## Data and persistence

SQLite creates the following tables automatically on application startup:

- `repositories`: repository URL, name, default branch, commit, source path,
  index timestamp, and analysis status.
- `nodes`: modules, functions, classes, and methods with qualified names and
  source locations and JSON-encoded parameter names.
- `edges`: `CONTAINS`, `IMPORTS`, and `CALLS` relationships with source-file
  and line evidence.
- `analysis_warnings`: syntax, import, and unresolved-call warnings.

The default local data directory is `data/` at the repository root. It holds
`codegraph.db` and downloaded source under `data/repositories/`; this data is
ignored by Git. Set `CODEGRAPH_DATA_DIR` to choose another directory. Deleting
a repository in the sidebar removes its database rows (cascading to graph
records) and only removes source paths contained in the managed repository
directory.

## Install and run locally

Python 3.12 is required. Linux/macOS:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
streamlit run app.py
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
streamlit run app.py
```

In the browser, use **Load Demo Project**, or paste a canonical public
repository URL such as `https://github.com/owner/repository` and choose
**Analyze Repository**. GitHub API requests are unauthenticated and subject to
rate limits; a rate limit, missing repository, or unavailable network is
reported in the UI.

Search by a function, method, or class name and select it from the results.
Review its source preview and direct callers/callees. Graph selection is an
additional option; the search selector remains available if chart selection
is inconvenient.

For step-by-step Visual Studio Code setup and a walkthrough of the expected
demo impact report, see the [`process`](process) guide.

## Test and quality commands

```bash
python -m pytest
ruff check .
ruff format --check .
```

Or run the checks in sequence:

```bash
./scripts/verify.sh
```

The tests cover safe archive handling, scanner exclusions, malformed files,
symbol extraction, relative and aliased imports, call resolution, circular and
recursive calls, graph construction, BFS, persistence/deletion, graph layout,
and the Streamlit demo workflow.

## Docker

Docker and the Compose plugin are required:

```bash
docker compose up --build -d
```

Open <http://localhost:8501>. Compose mounts a named `codegraph-data` volume at
`/app/data`, preserving the SQLite database and imported source across
container restarts. Stop the container without deleting that volume with:

```bash
docker compose down
```

Remove the persisted data only when it is no longer needed:

```bash
docker compose down --volumes
```

The Docker image runs Python 3.12 as a non-root user and includes a Streamlit
health check. The image build and container workflow are part of project
verification; see the pull request validation results for the exact outcome.

## Deployment and security

CodeGraph Version 1 is a **local, single-user application**, not a
multi-tenant service. Do not publish it publicly without authentication, and
do not use it for private-repository data. Private repositories, GitHub
OAuth, and user accounts are out of scope.

Repository import accepts only canonical GitHub repository URLs, builds API
and archive URLs from validated owner/repository names, and checks HTTPS
redirect destinations against GitHub-host allowlists. The importer limits
downloaded bytes, archive entries, extracted Python-file count, total extracted
source size, and each Python file size. It rejects unsafe ZIP paths and
symlinks, extracts only `.py` files, ignores generated/virtual-environment
directories, and never runs imported code or installs its dependencies.

Use the `docker compose` configuration for a local/private network. Before any
public deployment, add authentication and an explicit data-isolation design;
those features are not implemented here.

## Supported functionality and limitations

- Python `.py` files only; notebooks and other languages are excluded.
- Parsing uses the grammar of the Python interpreter running CodeGraph.
  Source using syntax newer than that interpreter supports may produce a
  per-file syntax warning.
- Top-level functions, async functions, classes, and direct class methods are
  extracted. Nested functions and lambdas are not modeled.
- Resolution does not cover arbitrary dynamic dispatch, reflection, runtime
  monkey-patching, complex decorators, arbitrary object methods, runtime
  generated functions, dependency injection, callbacks, or dynamic imports.
- Wildcard imports and unresolved imports/calls produce warnings rather than
  speculative edges.
- Plotly shows a focused neighborhood, capped for readability; the searchable
  symbol selector is the alternative.
- The graph is a static approximation. Call paths can be missing or
  over-approximate actual runtime use.

## Future roadmap (not implemented)

1. Git diff-based impact analysis.
2. More sophisticated Python import resolution.
3. Cross-class method resolution.
4. Circular dependency analysis.
5. Test-file recommendations.
6. Incremental repository indexing.
7. Explanations of confirmed dependency paths.
8. JavaScript/TypeScript, Java, and C++ analysis.

## Project layout

```text
app.py                         Streamlit launcher
codegraph/
  analyzer/                    Import, scan, AST, resolver, graph pipeline
  components/                  Repository, dashboard, explorer, impact UI
  config/                      Storage and import limits
  database/                    SQLite schema and connections
  examples/demo_repository/    Five actual Python demo files
  graph/                       Models, storage, visualization, BFS
tests/                         Unit, integration, and Streamlit tests
docs/                          Architecture, interview, evaluation guides
.github/workflows/ci.yml       Python 3.12 CI checks
Dockerfile                     Non-root Streamlit image
docker-compose.yml             Local app and persistent data volume
```

## References

- [Python `ast` documentation](https://docs.python.org/3.12/library/ast.html)
- [Python `urllib.request` documentation](https://docs.python.org/3.12/library/urllib.request.html)
- [Python `zipfile` documentation](https://docs.python.org/3.12/library/zipfile.html)
- [Python `sqlite3` documentation](https://docs.python.org/3.12/library/sqlite3.html)
- [Streamlit `st.plotly_chart` documentation](https://docs.streamlit.io/develop/api-reference/charts/st.plotly_chart)
- [Streamlit AppTest documentation](https://docs.streamlit.io/develop/api-reference/app-testing)
- [Plotly Python documentation](https://plotly.com/python/)
- [GitHub REST API: repositories](https://docs.github.com/en/rest/repos/repos)
- [GitHub REST API: repository contents and archives](https://docs.github.com/en/rest/repos/contents)

For an interview-oriented explanation of the implementation, see
[`docs/INTERVIEW_GUIDE.md`](docs/INTERVIEW_GUIDE.md).
