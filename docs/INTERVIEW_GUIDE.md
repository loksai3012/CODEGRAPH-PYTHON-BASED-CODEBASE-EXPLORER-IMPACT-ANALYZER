# CodeGraph Interview Guide

This guide describes the implementation in this repository. Use it to explain
the design decisions and trade-offs in your own words rather than memorizing
the wording.

## Product understanding

CodeGraph helps a developer understand an unfamiliar Python repository before
changing it. It identifies some statically knowable calls between functions,
shows their source locations, and traces upstream callers of a selected
function. Its output is a potential impact estimate, not proof of runtime
behavior.

The workflow is: validate a public GitHub URL, fetch the default-branch source
archive, safely extract Python files, scan and parse the files, extract
symbols, resolve supported imports and calls, build/persist the graph, and
display symbol details and BFS impact results.

## Technical concepts

### AST parsing and visitors

An abstract syntax tree (AST) is a structured representation of source code.
`ast.parse()` in `codegraph/analyzer/ast_parser.py` turns Python text into
AST nodes. It parses syntax; it does not import or execute the source.

`ast.NodeVisitor` is a standard-library helper whose `visit_<NodeType>`
methods dispatch as it walks a tree. CodeGraph's `_CallCollector` in
`codegraph/analyzer/call_resolver.py` uses it to gather calls while stopping at
nested definitions and lambdas. Symbol extraction in
`codegraph/analyzer/symbol_extractor.py` uses explicit top-level/class-body
loops because those scopes are the exact MVP structures.

`FunctionDef` and `AsyncFunctionDef` identify function definitions;
`ClassDef` identifies classes; `Import` and `ImportFrom` describe import
statements; and `Call` represents call expressions. AST nodes carry source
line numbers, which the analyzer preserves for symbols and call evidence.

### Extraction and IDs

`extract_symbols()` in `codegraph/analyzer/symbol_extractor.py` creates module
nodes, top-level function nodes, class nodes, and direct methods. A symbol ID
includes the module path, name, and definition line, so `run()` in `one.py`
does not collide with `run()` in `two.py`. A method ID also includes the class
name. `python_module_name()` converts paths into importable-looking dotted
module names; it does not import them.

### Import and call resolution

`resolve_imports()` in `codegraph/analyzer/import_resolver.py` receives sets of
modules and functions discovered in the repository. It examines module-level
imports, computes relative import bases from the current package path, and
records aliases. If a module or function is not in those repository-owned
indexes, it emits a warning. This avoids accidentally resolving an external
import to an installed local package.

`resolve_calls()` in `codegraph/analyzer/call_resolver.py` supports:

- A same-module `validate()` call.
- `from auth_tokens import verify_token as check_token` followed by
  `check_token()`.
- `import auth_tokens as tokens` followed by `tokens.verify_token()`.
- `self.validate()` when both methods are defined in the same class.

The call resolver intentionally does not infer the type of arbitrary objects.
An unresolved callback or dynamic lookup is a warning, not a fabricated edge.

### Graph model and direction

`Node` and `Edge` are immutable dataclasses in
`codegraph/graph/graph_models.py`. The builder in
`codegraph/analyzer/graph_builder.py` creates:

- `CONTAINS`: module → top-level function/class; class → method.
- `IMPORTS`: importing module → internal imported module.
- `CALLS`: caller → callee.

The caller-to-callee direction is natural for representing a call statement.
Impact traversal needs the inverse question—"who calls this callee?"—so
`analyze_impact()` builds reverse adjacency for the `CALLS` edges.

### BFS walkthrough

`analyze_impact()` in `codegraph/graph/impact_analyzer.py` starts from the
selected function, uses a `collections.deque` as a FIFO queue, and marks each
node visited when it is enqueued. It follows reverse call edges only. A
depth map enforces the selected maximum (1–3); a parent map remembers the
next node toward the target.

For the demo target `verify_token`, the queue evolves as follows:

```text
Start: [(verify_token, 0)]
Visit verify_token: enqueue login_user(1), refresh_session(1)
Visit login_user: enqueue handle_login(2)
Visit refresh_session: no callers
Visit handle_login: stop at depth 2
Result: login_user(1), refresh_session(1), handle_login(2)
```

The visited set prevents infinite traversal on cycles or recursion. BFS
discovers nodes in shortest-path order. Traversal is O(V + E), with V the
visited nodes and E the call edges examined; constructing the reverse
adjacency also scans the call-edge list once. Parent links reconstruct a path
from the target to each affected caller.

### Persistence, UI, and visualization

`Database` in `codegraph/database/db.py` initializes SQLite tables and indexes,
enables foreign keys for each connection, and commits or rolls back each
transaction. `GraphStore` in `codegraph/graph/graph_store.py` stores
repositories, nodes, edges, and warnings. Deleting a repository cascades to
graph rows and removes only source directories inside the managed source root.

Streamlit reruns Python when a widget changes. `codegraph/app.py` stores the
selected repository, symbol, and impact result in `st.session_state`; graph
analysis results are loaded from SQLite rather than reparsed on each rerun.

`codegraph/graph/graph_visualizer.py` creates a deterministic circular layout
using Plotly graph objects. Scatter traces show typed symbols, edge
annotations show direction, and custom data carries stable node IDs for
selection. Code Explorer's text search and selector remain a fallback when
point selection is unavailable or inconvenient.

## Trade-offs and limitations

- Static analysis cannot know all runtime behavior. Reflection, arbitrary
  dynamic dispatch, monkey-patching, and dependency injection can hide calls.
- Only selected call forms and same-class `self` method calls are resolved.
- Nested functions, closure relationships, lambda calls, dynamic imports,
  wildcards, callbacks, and complex decorators are not analyzed.
- The built-in AST is sufficient for this Python-only first version, avoids a
  parser dependency, and provides source line numbers. Its grammar matches the
  interpreter; syntax newer than Python 3.12 will not parse in the documented
  baseline.
- A Python adjacency-list graph and SQLite are enough for this local MVP.
  NetworkX or a graph database would add dependencies and operational
  complexity without improving the required BFS.

## Interview questions and answers

1. **What problem does CodeGraph solve?**\
   It helps developers inspect Python symbols and statically resolved callers
   before changing code. It summarizes potential impact and evidence paths.

2. **Why use an AST instead of regular expressions?**\
   Python syntax is nested and context-sensitive; AST nodes distinguish a
   function definition from a call and preserve source locations. See
   `parse_python_file()` in `codegraph/analyzer/ast_parser.py`.

3. **Does `ast.parse()` execute the repository?**\
   No. It parses source into syntax nodes. The importer never imports or runs
   downloaded files.

4. **What does `ast.NodeVisitor` do?**\
   It dispatches visits by AST node type and provides a reusable recursive
   traversal. `_CallCollector` in `codegraph/analyzer/call_resolver.py`
   overrides function/lambda visits so nested scopes are not misattributed.

5. **How are symbols extracted?**\
   `extract_symbols()` in `codegraph/analyzer/symbol_extractor.py` walks module
   body statements and direct class bodies, recording type, name, qualified
   name, relative path, and line range.

6. **How are duplicate function names distinguished?**\
   IDs include a module name and definition line. Therefore `one.run` and
   `two.run` have different IDs even when their short names match.

7. **How does a relative import resolve?**\
   `resolve_imports()` computes the current package from the relative file
   path, removes parent components according to the import level, appends the
   target, and checks that result against modules in the analyzed repository.

8. **How are imports kept from resolving to host packages?**\
   The resolver uses only the module/function indexes created from scanned
   repository files. It does not query `sys.path` or import candidate modules.

9. **Which function calls are resolved?**\
   Same-module top-level function names, imported function aliases,
   module-qualified function attributes, and `self.method()` within the same
   class. See `resolve_calls()` in `codegraph/analyzer/call_resolver.py`.

10. **Why not resolve every method call?**\
    An arbitrary receiver's type may depend on runtime execution, inheritance,
    or injection. Guessing would create false edges, so unsupported calls are
    warnings instead.

11. **What do the three graph relationships mean?**\
    `CONTAINS` describes lexical ownership, `IMPORTS` describes an internal
    module import, and `CALLS` represents a statically resolved caller-to-callee
    invocation.

12. **Why do `CALLS` edges point from caller to callee?**\
    That matches the direction of the source statement. The impact algorithm
    inverts the adjacency when it needs to find callers of a changed callee.

13. **How does impact analysis work?**\
    `analyze_impact()` in `codegraph/graph/impact_analyzer.py` builds reverse
    adjacency and performs bounded BFS from the selected function.

14. **Why use BFS and a deque?**\
    A deque supports efficient FIFO enqueue/dequeue, and BFS visits upstream
    nodes by increasing edge distance, yielding their shortest discovery
    depth.

15. **Why is a visited set necessary?**\
    Circular calls and recursive functions can revisit nodes. Marking a node
    visited when enqueued ensures termination and prevents duplicate work.

16. **How is the path to an affected function rebuilt?**\
    The BFS parent map records the callee-side node that discovered each
    caller. Following those parent links from the affected caller reaches the
    selected target; the IDs are reversed for display.

17. **What is BFS's complexity here?**\
    O(V + E) for the visited subgraph, where V is visited nodes and E is
    examined call edges. Reverse adjacency construction adds one linear pass
    over all call edges.

18. **What does the depth selector limit?**\
    It limits upstream call distance from the selected target to one, two, or
    three edges. Direct callers are depth one.

19. **What does SQLite store?**\
    `repositories`, `nodes`, `edges`, and `analysis_warnings`, initialized in
    `codegraph/database/db.py` and read/written through `GraphStore`.

20. **How does Streamlit preserve state across reruns?**\
    `codegraph/app.py` and its components keep current repository, selected
    symbol, and impact results in `st.session_state`; indexed graphs remain in
    SQLite.

21. **How does Plotly support selection?**\
    The graph's node scatter traces attach stable symbol IDs as custom data.
    `st.plotly_chart` uses `on_select="rerun"` and point selection; search is a
    separate reliable selector.

22. **How are imported repositories treated as untrusted?**\
    `import_repository()` in `codegraph/analyzer/repository_importer.py`
    validates URLs and redirect hosts, limits downloads and extraction, rejects
    unsafe ZIP paths/symlinks, extracts `.py` files only, and never executes
    or installs the repository.

23. **What happens when one file has invalid Python syntax?**\
    `parse_python_file()` returns an empty parse tree and a warning for that
    file; `build_graph()` continues with the remaining files.

24. **Why not use NetworkX or a graph database?**\
    The MVP only needs adjacency maps and BFS over a local graph. Python
    dictionaries/deques and SQLite are simpler and have no graph-server
    deployment burden.

25. **What is a known risk of the impact report?**\
    Static resolution can miss runtime behavior and it only models supported
    calls. The UI explicitly labels output as potential impact, not a guarantee.

26. **How would you extend the project without changing Version 1 scope?**\
    The roadmap includes more complete Python import/method resolution,
    incremental indexing, diff-based analysis, and additional languages. Each
    would need explicit resolution rules and independent tests before
    producing edges.

## Manual understanding exercise

Without looking at the test, trace `verify_token` by hand. Begin at that node,
reverse the `CALLS` arrows, and list the first-level callers. Add those
callers to the queue; continue until depth two. Explain why the independent
`generate_report` node is absent, then inspect the corresponding code in
`codegraph/graph/impact_analyzer.py` and compare your trace to
`tests/test_impact_analyzer.py`.
