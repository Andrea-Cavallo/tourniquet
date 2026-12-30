![tourniquet — Stop the token bleed.](assets/tourniquet-banner.png)

# tourniquet

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![CI](https://github.com/Andrea-Cavallo/tourniquet/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Andrea-Cavallo/tourniquet/actions/workflows/ci.yml) [![Language: Blood](https://img.shields.io/badge/language-Blood-red.svg)](https://github.com/anomalyco/blood) [![MCP compatible](https://img.shields.io/badge/MCP-compatible-purple.svg)](#connect-an-ai-agent-mcp)

**A local code index that helps AI coding agents find definitions, callers and the impact of a change.**

Text search only finds matching lines, so agents often chain searches and read whole files to see what a change affects. **tourniquet** indexes JavaScript and TypeScript into `.tourniquet/index.db` and answers structural questions through a CLI or an MCP server. Everything runs locally, without telemetry.

## Build

Requires [Blood](https://github.com/anomalyco/blood) `0.0.28`; on Windows, also Clang 16+, `lld-link`, MSVC C++ Build Tools and the Windows SDK.

```sh
blood build
```

Add the resulting `tourniquet` executable to your `PATH`.

## Quick start

From your repository root (replace the example symbol with your own):

```sh
tourniquet index
tourniquet map --max-symbols 0
tourniquet symbol src/auth.js#verifyToken --body --max-lines 40
tourniquet callers src/auth.js#verifyToken
tourniquet impact src/auth.js#verifyToken --depth 3
tourniquet impact --diff
```

## Connect an AI agent (MCP)

From your repository root, register tourniquet as a stdio MCP server in your agent, using this command:

```sh
tourniquet mcp
```

Exposed tools: `index`, `map`, `symbol`, `search`, `callers`, `callees`, `impact`.

Use an absolute executable path and start the server in the repository to index. Run
`index` once for a new repository. Use `map` to pick a file and definition, then pass
the same identifier (for example `lib/math.js#area`) to `symbol` as `name` and to
`impact` as `target`. Close stdin to save pending edits.

Codex CLI 0.180.0 (`config.toml`, all seven tools checked via app-server):

```toml
[mcp_servers.tourniquet]
command = "/absolute/path/to/tourniquet"
args = ["mcp"]
cwd = "/absolute/path/to/repository"
```

Claude Code 2.1.356 (project MCP configuration, launch from the repository root):

```json
{"mcpServers":{"tourniquet":{"command":"/absolute/path/to/tourniquet","args":["mcp"]}}}
```

OpenCode 2.1.3 (`opencode.json`, connection verified):

```json
{"mcp":{"tourniquet":{"type":"local","command":["/absolute/path/to/tourniquet","mcp"],"enabled":true}}}
```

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

## Commands

| `tourniquet` command | What it does | Key flags |
| --- | --- | --- |
| `index` | Create or update the index | `--json` |
| `map` | List files, imports and definitions (10 per file) | `--max-symbols <0..200>` (`0`: no symbols) |
| `symbol <name>` | Show where a symbol is defined | `--body`, `--max-lines <N>` (default 200) |
| `search <query>` | Fuzzy-search symbol names | — |
| `callers <target>` | Show what calls or uses a symbol, or imports a file | `--possible` |
| `callees <target>` | Show what a symbol calls and uses | — |
| `impact [target]` | Show affected code and tests to run | `--depth <1..20>` (default 3), `--diff` |
| `watch` | Keep the index updated until Ctrl+C | — |
| `mcp` | Start the MCP server on stdio | — |

Targets accept a name, `Class.method` or `path#name`. All queries support `--json`, `--limit <1..200>` and `--offset <N>`; all but `callees` support repeatable `--glob <GLOB>` (`!` excludes). `impact --diff` covers all changes since `HEAD`, including untracked files. Exit codes: `0` found/done, `1` nothing found, `2` error.

## Current limits

- JavaScript (`.js`, `.jsx`, `.mjs`, `.cjs`) and TypeScript (`.ts`, `.tsx`, `.mts`, `.cts`) only. Respects `.gitignore`; skips hidden files and files over 4 MiB.
- TypeScript types are indexed, but not used to find out what a variable holds: `x.go()` stays unresolved when only the type of `x` says what `go` is. Members of interfaces aren't listed, and calls into a namespace (`N.go()`) stay unresolved. A decorator on a class is assumed not to replace it. Some recent syntax, such as `export type * from`, marks a file as partially indexed.
- Dynamic calls and methods on unknown types may remain unresolved. Results distinguish resolved, ambiguous and unresolved relationships, and show the code around those that aren't proven.
- Packages ignored by Git, as `node_modules` usually is, are external: calls into them stay unresolved. So do calls between workspaces of the same repository by package name.
- Syntax errors can leave files partially indexed. MCP queries follow edits on their own; for the CLI, refresh with `index` or `watch`.
- A function put in place of another at run time is followed through variables, parameters, function results and instances of a class. It isn't when a test tool replaces a whole module (`jest.mock`, `require.cache`), when a callback does it, or when the object is reached through a property (`x.y.go = ...`): such calls can still be reported as resolved to the original.
- Developed on Windows. On Linux and macOS the tests and the MCP check run in CI, and MCP queries read every file again instead of following events.

| | JavaScript | TypeScript |
| --- | --- | --- |
| Definitions | functions, classes, methods, top-level variables | the same, plus interfaces, types, enums and namespaces |
| Imports | ES modules, CommonJS, `package.json` aliases, packages whose `node_modules` folder is in the repository | the same, plus `import x = require()` and `.js` paths that mean `.ts` files |
| Calls | by scope, import, `this`, `super`, known objects and classes | the same; not through declared types |
| Uses | names and members | the same, plus uses in types |

## TODO: benchmarks & validation

Use fixed commits of JavaScript repositories with ~20, ~400 and 2,000+ files (small, medium, large). Record hardware, OS and tool versions.

- [ ] **Accuracy:** on a medium repository with ES modules and CommonJS, collect `tourniquet callees <symbol> --json` for every symbol. Compare with an independent type-checker baseline; report precision and recall separately for calls and references.
- [ ] **Indexing:** on each repository, stop tourniquet processes, remove `.tourniquet/` and time `tourniquet index`; then time updates after one edit and with no changes. Report medians over 5 runs.
- [ ] **Query latency:** on each repository, run `tourniquet callers <symbol>` and `tourniquet impact <symbol> --depth 3`, both as CLI and over MCP for 20 symbols, 5 times each. Report cold and warm p50/p95.
- [ ] **Agent tokens:** run the same three code-navigation tasks in fresh sessions on a medium repository: with tourniquet MCP, without it, and with plain text search plus file reads. Report total tokens, tool calls and answer correctness.
- [ ] **Resources:** on each repository, sample peak memory during `tourniquet index`, `watch` and MCP queries. Record `.tourniquet/index.db` size relative to source size.
- [ ] **Watch:** with `tourniquet watch` on Windows, Linux and macOS, add, edit, rename and delete files in a medium repository. Time each update and compare CLI JSON output with a full rebuild, including after a restart.
- [ ] **MCP:** in three different MCP-compatible agent hosts, list and run all seven tools, starting with `index`. Check results against the CLI, error handling for invalid arguments, and clean shutdown.

| Test | Small | Medium | Large |
| --- | --- | --- | --- |
| Accuracy: calls / references | _TBD_ | _TBD_ | _TBD_ |
| Full index / update time | _TBD_ | _TBD_ | _TBD_ |
| `callers` and `impact` p50/p95 | _TBD_ | _TBD_ | _TBD_ |
| Agent tokens: with / without / text search | _TBD_ | _TBD_ | _TBD_ |
| Peak memory / index size | _TBD_ | _TBD_ | _TBD_ |
| Watch and MCP validation | _TBD_ | _TBD_ | _TBD_ |

## Roadmap

- Add TypeScript, Go, Python, Rust and Blood support.
- Publish binaries for Windows, macOS and Linux, and a public benchmark harness.

## License

[MIT](LICENSE). Third-party grammar licenses: [`licenses/`](licenses/), including [`tree-sitter-javascript`](licenses/tree-sitter-javascript.txt) and [`tree-sitter-typescript`](licenses/tree-sitter-typescript.txt).

[Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)
