![tourniquet — Stop the token bleed.](assets/tourniquet-banner.png)

# tourniquet

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![GitHub stars](https://img.shields.io/github/stars/Andrea-Cavallo/tourniquet)](https://github.com/Andrea-Cavallo/tourniquet/stargazers) [![GitHub release](https://img.shields.io/github/v/release/Andrea-Cavallo/tourniquet)](https://github.com/Andrea-Cavallo/tourniquet/releases) [![CI](https://img.shields.io/github/actions/workflow/status/Andrea-Cavallo/tourniquet/ci.yml?branch=main&label=CI)](https://github.com/Andrea-Cavallo/tourniquet/actions/workflows/ci.yml) [![Language: Blood](https://img.shields.io/badge/language-Blood-red.svg)](https://github.com/anomalyco/blood) [![MCP compatible](https://img.shields.io/badge/MCP-compatible-purple.svg)](#connect-an-ai-agent-mcp)

**A local code index that helps AI coding agents find definitions, callers and the impact of a change.**

Text search only finds matching lines, so agents often chain searches and read whole files to see what a change affects. **tourniquet** indexes JavaScript into `.tourniquet/index.db` and answers structural questions through a CLI or an MCP server. Everything runs locally, without telemetry.

## Build

Requires [Blood](https://github.com/anomalyco/blood) `0.0.25`; on Windows, also Clang 16+, `lld-link`, MSVC C++ Build Tools and the Windows SDK.

```sh
blood build
```

Add the resulting `tourniquet` executable to your `PATH`.

## Quick start

From your JavaScript repository root (replace the example symbol with your own):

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

- JavaScript only (`.js`, `.jsx`, `.mjs`, `.cjs`). Respects `.gitignore`; skips hidden files and files over 4 MiB.
- Dynamic calls, inherited methods and methods on unknown types may remain unresolved. Results distinguish resolved, possible and unresolved relationships.
- Syntax errors can leave files partially indexed. After edits, refresh with `index` or `watch`; MCP queries don't refresh automatically.
- Tested mainly on Windows; Linux and macOS are not yet verified.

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

- Improve resolution of destructuring and local aliases.
- Refresh automatically on MCP queries and improve concurrent reads.
- Add TypeScript, Go, Python, Rust and Blood support.
- Publish binaries for Windows, macOS and Linux, and a public benchmark harness.

## License

[MIT](LICENSE). Third-party grammar licenses: [`licenses/`](licenses/), including [`tree-sitter-javascript`](licenses/tree-sitter-javascript.txt).

[Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)
