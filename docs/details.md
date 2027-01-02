# Details

## Folders and paths

In a subfolder, commands work on the whole repository: the nearest folder above with an index or a `.git`. Paths always start from there, and a line on stderr says so. A repository in your home folder itself counts only when you are in that folder. The index is `.tourniquet/index.db` and keeps itself out of Git.

## MCP

Exposed tools: `index`, `map`, `symbol`, `search`, `callers`, `callees`, `impact`. Use `map` to pick a file and definition, then pass the same identifier (for example `lib/math.js#area`) to `symbol` as `name` and to `impact` as `target`. Outside a Git repository, run `index` once. Close stdin to save pending edits.

Checked with Codex CLI 0.180.0 (all seven tools, via app-server) and OpenCode 2.1.3 (connection). The configuration for Claude Code is for 2.1.356.

On Windows use a path such as `C:/tools/tourniquet.exe`. The pinned MCP packages
support initialization with `2025-06-18` or `2025-11-25` and per-request metadata
with `2026-07-28`. Run `python3 tools/mcp_check.py` after building to exercise all
three versions in temporary Git repositories.

Answers follow your edits without running `index` again. On Windows the server relies on file
events and reads everything again every 5 minutes, so these can go unnoticed until then: a
write by a program that keeps the file open or maps it into memory, a write through a hard
link outside the repository, a change of the hidden attribute, and a change to an ignore file
outside the repository. On Linux and macOS every query reads all files.

For timing diagnostics set `TOURNIQUET_PROFILE=1`. Each successful MCP query emits
`tourniquet profile <refresh_ns> <query_ns>` on stderr. Run
`python3 -B tools/mcp_profile.py` for a 400-file fixture or append a source directory
to benchmark a disposable copy. The script compares the final map with a clean build.

## Limits

- JavaScript (`.js`, `.jsx`, `.mjs`, `.cjs`), TypeScript (`.ts`, `.tsx`, `.mts`, `.cts`) and Go (`.go`) only. Respects `.gitignore`; skips hidden files and files over 4 MiB.
- `x.go()` is resolved when the code shows which class `x` was made from: `new A()`, a field or variable that only ever holds such objects, or a function that returns them. A declared TypeScript type (`x: A`) only makes `A.go` a possible target, reported as ambiguous, and an interface says nothing. Members of interfaces aren't listed, and calls into a namespace (`N.go()`) stay unresolved. A decorator on a class is assumed not to replace it. Syntax that the grammar doesn't know marks a file as partially indexed.
- Dynamic calls and methods on unknown types may remain unresolved. Results distinguish resolved, ambiguous and unresolved relationships, and show the code around those that aren't proven.
- Packages ignored by Git, as `node_modules` usually is, are external: calls into them stay unresolved. So do calls between workspaces of the same repository by package name.
- Syntax errors can leave files partially indexed. MCP queries follow edits on their own; for the CLI, refresh with `index` or `watch`.
- A function put in place of another at run time is followed through variables, parameters, function results and instances of a class. It isn't when a test tool replaces a whole module (`jest.mock`, `require.cache`), when a callback does it, or when the object is reached through a property (`x.y.go = ...`): such calls can still be reported as resolved to the original.
- Developed on Windows. On Linux and macOS the tests and the MCP check run in CI, and MCP queries read every file again instead of following events.

- **Go:** a call through an interface is ambiguous, with the implementations in the repository as candidates; with over 20 of them, such calls only show with `callers --possible`. So is a call to something defined once per build tag or system: tourniquet doesn't choose a build. Values that come out of generic functions of other modules, `reflect` and cgo aren't followed. `new([]T{...})`, new in Go 1.26, and type parameters on methods are syntax errors for the grammar.

| | JavaScript | TypeScript | Go |
| --- | --- | --- | --- |
| Definitions | functions, classes, methods, top-level variables | the same, plus interfaces, types, enums and namespaces | functions, methods, structs, interfaces and their methods, types, package variables and constants |
| Imports | ES modules, CommonJS, `package.json` aliases, packages whose `node_modules` folder is in the repository | the same, plus `import x = require()` and `.js` paths that mean `.ts` files | packages, through `go.mod`, `go.work`, `replace` and `vendor` |
| Calls | by scope, import, `this`, `super`, known objects and classes | the same; not through declared types | by scope, package and declared type, with embedding and generics |
| Uses | names and members | the same, plus uses in types | the same as TypeScript |
