# Evaluation and Verification

This document records reproducible checks for the CodeGraph Version 1 scope.
Run the commands from the repository root with the documented Python 3.12
environment.

## Automated checks

```bash
python -m pytest
ruff check .
ruff format --check .
```

`./scripts/verify.sh` runs the same checks in that order.

The tests analyze the actual `codegraph/examples/demo_repository/` files and
assert that the graph has five Python files, three internal import edges, and
three call edges:

```text
auth_service.login_user → auth_tokens.verify_token
auth_controller.handle_login → auth_service.login_user
session_service.refresh_session → auth_tokens.verify_token
```

Impact analysis for `verify_token` at depth 2 must return `login_user` and
`refresh_session` at depth 1, `handle_login` at depth 2, and no
`generate_report`. Additional temporary repositories exercise duplicate
names, relative imports, aliases, methods, circular imports, recursion,
malformed syntax, and unresolved calls.

`tests/test_app.py` uses Streamlit's `AppTest` to load the demo, verify computed
statistics, search for a symbol, and run impact analysis. It does not claim to
replace real browser interaction testing.

## Manual browser checklist

1. Run `streamlit run app.py` and open <http://localhost:8501>.
2. Load the demo and confirm the dashboard shows 5 Python files, 5 functions,
   0 classes, 0 methods, 3 resolved imports, 3 resolved calls, 0 unresolved
   calls, and 0 warnings.
3. Open Code Explorer; search `verify_token` and select its symbol.
4. Confirm the source preview, selected-node highlight, direct callers, and
   direct callees are readable.
5. Select the graph node with a click, then try pan/zoom and selection box or
   lasso. Confirm the symbol selector remains a usable alternative.
6. Open Impact Analysis, set depth 2, and analyze. Confirm the exact three
   expected results, paths, files, and exclusion of `generate_report`.
7. Delete the selected demo record and confirm its stored graph and managed
   source directory disappear.
8. If importing a public repository, use a small public repository and verify
   the displayed name/default branch, indexing status, and useful rate-limit
   or inaccessible-repository errors where applicable.

## Docker checklist

```bash
docker compose up --build -d
docker compose ps
curl --fail http://localhost:8501/_stcore/health
docker compose down
docker compose up -d
curl --fail http://localhost:8501/_stcore/health
```

After creating a demo analysis in the container, restart it and confirm the
repository remains in the app. The named volume persists `/app/data`.
`docker compose down --volumes` intentionally removes that persistent data.

## Security review checklist

- Confirm URL validation rejects non-canonical hosts, paths, and schemes.
- Confirm every HTTP redirect is limited to the relevant GitHub host allowlist.
- Confirm archive entry traversal, absolute paths, and symbolic links are
  rejected before extraction.
- Confirm source-size, archive-size, extracted-size, and entry limits are
  enforced.
- Confirm tests and code do not import or execute downloaded repository
  modules, install repository dependencies, or invoke shell commands.
- Confirm repository deletion only removes managed source paths.
- Confirm database queries use bound parameters and foreign keys are enabled.

## Scope caveats

Automated tests do not prove browser-specific Plotly interaction across all
browsers, nor do they establish suitability for public multi-user hosting.
The project is a local single-user tool. Record the exact command results in
the pull request/CI rather than treating this checklist as evidence that a
check was run.
