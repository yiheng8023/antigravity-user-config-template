<!-- If a host or installed plugin (such as YIYUAN Accord) provides shared meta-guidance, do not duplicate it here. This template does not depend on any specific plugin. -->

<!-- CODEGRAPH_START -->
## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), reach for it BEFORE grep/find or reading files when you need to understand or locate code:

- **MCP tools** (when available): `codegraph_explore` answers most code questions in one call. `codegraph_node` returns one symbol's source + callers.
- **Shell** (when `codegraph` is installed and available on `PATH`): `codegraph explore "<symbol names or question>"` and `codegraph node <symbol-or-file>`.

If there is no `.codegraph/` directory, skip CodeGraph entirely — indexing is the user's decision.
<!-- CODEGRAPH_END -->
