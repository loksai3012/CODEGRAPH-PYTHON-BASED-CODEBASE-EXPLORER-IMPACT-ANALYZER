# CodeGraph

**Understand your code before changing it.**

CodeGraph is a local Python codebase explorer that analyzes public GitHub repositories with the built-in `ast` module, persists a directed dependency graph in SQLite, and calculates potential change impact with breadth-first search.

## Features

- Canonical public GitHub repository import
- Safe ZIP archive extraction with size and path limits
- Python module, function, class and method extraction
- Repository-local import and call resolution
- Module, containment and call graph relationships
- Plotly graph visualization
- Symbol search and source preview
- BFS impact analysis from depth 1 to 3
- Persistent SQLite records and repository deletion

## Architecture

```mermaid
flowchart LR
    URL[GitHub URL] --> Import[Safe importer]
    Import --> Files[Python scanner]
    Files --> AST[AST parser]
    AST --> Symbols[Symbol extractor]
    AST --> Imports[Import resolver]
    AST --> Calls[Call resolver]
    Symbols --> Graph[Graph builder]
    Imports --> Graph
    Calls --> Graph
    Graph --> SQLite[(SQLite)]
    SQLite --> UI[Streamlit + Plotly]
    Graph --> BFS[BFS impact analyzer]
```

## Run locally

Requires Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
streamlit run app.py
```

Windows:

```powershell
.venv\Scripts\activate
pip install -r requirements-dev.txt
streamlit run app.py
```

Open `http://localhost:8501`, enter a public repository URL, or click **Load Demo Project**.

## Demo

The demo is five real Python files under `codegraph/examples/demo_repository/`. Analysis produces:

- `login_user` -> `verify_token`
- `handle_login` -> `login_user`
- `refresh_session` -> `verify_token`

Selecting `verify_token` at depth 2 reports `login_user` and `refresh_session` at depth 1 and `handle_login` at depth 2. `generate_report` is excluded.

## Verification

```bash
python -m pytest
ruff check .
ruff format --check .
```

One convenience command is:

```bash
python -m pytest && ruff check . && ruff format --check .
```

## Docker

```bash
docker compose up --build
```

Open `http://localhost:8501`. The `codegraph-data` volume persists the SQLite database.

## Database

SQLite tables are `repositories`, `nodes`, `edges`, and `analysis_warnings`. Foreign keys and indexes are enabled automatically. Repository deletion removes database records and the associated source directory.

## Security and limitations

Only canonical `https://github.com/owner/repository` URLs are accepted. Requests use fixed GitHub hosts, network timeouts, ZIP limits, path traversal checks, and symlink rejection. Imported code is never executed and dependencies are never installed.

Unauthenticated GitHub API requests may be rate limited. Static analysis does not guarantee runtime impact. Nested functions, dynamic dispatch, reflection, arbitrary object calls, wildcard imports and dynamic imports are not resolved.

CodeGraph is a local, single-user tool. Publishing it publicly without authentication is not appropriate for private repository data.

## Future roadmap

Git diff impact, richer import resolution, cross-class methods, test recommendations, incremental indexing, and optional JavaScript/TypeScript support.
