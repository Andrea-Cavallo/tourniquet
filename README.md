![tourniquet — Stop the token bleed.](assets/tourniquet-banner.png)

# tourniquet

**Stop the token bleed for AI coding agents.**  
Local AST and call-graph indexing written in [**Blood**](https://github.com/anomalyco/blood) (`0.0.25`), shipping as a single native executable with both a **CLI** and an **MCP server over `stdio`**.

> **Status: In active development (`v0.1.0`).**  
> JavaScript indexing, cross-file call-graph resolution, incremental updates with `watch`, CLI, and MCP are working today. Additional languages (TypeScript, Go, Python, Rust, Blood) are planned.

---

## Why tourniquet?

Text search finds matching lines. To change a function safely, an AI coding agent needs its **definition**, its **callers**, its **callees**, and the **downstream impact** (including which tests to run).

Getting there with text search takes a chain of tool calls and floods the context window with unrelated code. **tourniquet** indexes your repository locally into `.tourniquet/index.db` (SQLite) using Tree-sitter and answers structural questions directly — with file paths, line ranges, and only the relevant source.

### Before vs After (measured on live MCP `stdio`, 120-file JS repo)

| Approach | Task (definition + callers + impacted tests) | Calls | Payload | Token delta |
| --- | --- | --- | --- | --- |
| Text search + reading matched files | Multi-step text search + full file reads | Several turns | ~57 KB (~14,248 tok) | baseline |
| **`tourniquet` (MCP)** | `symbol --body` + `impact` | **2 calls** | **~17.6 KB (~4,392 tok)** | **−69.2%** |

### Design principles

- **One engine, two interfaces:** CLI and MCP expose the exact same 7 query operations and return equivalent results.
- **Honest over optimistic:** A name match is not a proven call. Every reference distinguishes `resolved`, `possible`/ambiguous, and `unresolved` (plus why), and every response reports stale, incomplete, or unsupported files instead of returning a silent empty result.
- **Zero-config file discovery:** Respects `.gitignore` and skips `.git` out of the box. Exit codes: `0` found/done, `1` nothing found, `2` error.
- **100% local:** No remote service, no cloud index, no telemetry.

---

## Quick start

### 1. Build from source

Requires the [Blood](https://github.com/anomalyco/blood) toolchain pinned to **`0.0.25`** (see `package.blood`).  
*(On Windows, `blood build` also requires Clang 16+, `lld-link`, MSVC C++ Build Tools, and the Windows SDK.)*

```sh
blood build
```

Run the test suite and checks:

```sh
blood test
blood check && blood lint
```

### 2. Index a repository

Run inside your repository root:

```sh
tourniquet index
```

This creates/updates `.tourniquet/index.db` locally, rewriting only what changed.

To keep the index up to date while you edit, leave this running (`Ctrl+C` stops it):

```sh
tourniquet watch
```

`watch` has only been tested on Windows so far.

### 3. Query from the CLI

```sh
# Compact overview of files, imports, and definitions (10 symbols/file by default)
tourniquet map
tourniquet map --max-symbols 0          # files and imports only

# Find where a symbol is defined (optionally with its source body)
tourniquet symbol UserService.create --body
tourniquet symbol UserService.create --body --max-lines 40

# Fuzzy-search symbols by approximate name
tourniquet search usrsrv

# Find what calls or uses a symbol (or imports a file)
tourniquet callers src/auth.js#verifyToken
tourniquet callers src/auth.js#verifyToken --possible

# Find what a symbol calls and uses (including unresolved calls and reasons)
tourniquet callees src/auth.js#verifyToken

# Check blast radius before editing, with call paths and tests to run
tourniquet impact src/auth.js#verifyToken --depth 3

# The same for everything you changed since the last commit
tourniquet impact --diff
```

`impact --diff` compares `HEAD` with the files on disk: staged, unstaged and untracked changes together. Steps in the past tense (`called`, `used`, `imported`) are uses that worked in `HEAD` and no longer lead to the same place, because their target was removed, moved or is no longer exported. Submodules and files that aren't JavaScript are not compared, and the answer says so.

Every query supports `--json` for structured output, `--limit <1..200>` / `--offset <N>` for pagination, and, except for `callees`, `--glob <GLOB>` to filter files (`!` excludes, repeatable). `map` caps symbols per file at 10 by default (`--max-symbols 0..200`) and reports how many remain; `symbol --body` stops at 200 lines unless `--max-lines` says otherwise, and reports how many lines were left out.

---

## Connect to your AI coding agent (30 seconds)

Start the MCP server over `stdio` from your repository root (`stdout` carries protocol messages only; logs go to `stderr`):

```sh
tourniquet mcp
```

### Claude Code

```sh
claude mcp add tourniquet -- tourniquet mcp
```

### Cursor, OpenCode, or any `stdio` MCP host (`.mcp.json`)

```json
{
  "mcpServers": {
    "tourniquet": {
      "command": "tourniquet",
      "args": ["mcp"]
    }
  }
}
```

### Recommended `CLAUDE.md` / `.cursor/rules` snippet

Agents default to text search + reading whole files out of habit unless told otherwise. Drop this into your project instructions:

```markdown
## Code navigation
Prefer `tourniquet` MCP tools over text search and full-file reads when exploring JS code:
1. Start with `map` (`max_symbols: 0` or default `10`) to orient yourself.
2. Use `symbol` with `body: true` and `max_lines` to read only the definition you need.
3. Before refactoring, run `callers` and `impact` to check blast radius and affected tests.
```

### Exposed MCP tools

| Tool | Purpose |
| --- | --- |
| `index` | Create or update `.tourniquet/index.db` for the current repository. |
| `map` | List repository files with their imports and definitions (`max_symbols`: `0..200`, default `10`). |
| `symbol` | Locate a symbol by exact name, `Class.method`, or `path#name` (optional `body: true`, `max_lines`). |
| `search` | Fuzzy-search symbols by approximate name. |
| `callers` | List what calls/uses a symbol or imports a file, with evidence (optional `possible: true`). |
| `callees` | List what a symbol calls and uses, including unresolved calls and why. |
| `impact` | Compute transitive downstream impact (default `depth: 3`, up to `20`), call paths, and tests to run. With `diff: true` instead of a target, start from the uncommitted changes. |

---

## Accuracy & performance (current JavaScript engine)

Validated on a 381-file JavaScript corpus (Svelte 5 + jQuery) against TypeScript's type checker, plus live MCP `stdio` latency checks on Windows:

- **Zero false positives on resolved edges:** TypeScript's checker contradicts **0 of 12,278 resolved calls** and **0 of 4,019 resolved references** (calls that require full type/inheritance info intentionally stay unresolved rather than guessing).
- **Fast local rebuilds & incremental updates:** Full rebuild of the 381-file corpus in **1.7 s**; with `watch`, a new definition is queryable **0.27 s** after saving (median); a standalone `tourniquet index` takes **1.1 s** after one edit and **0.55 s** with nothing new.
- **Low-latency MCP queries (live `stdio`, 120-file JS repo):** `symbol --body` **1.49 ms** p50, `search` **3.90 ms** p50, `map` **4.00 ms** p50, `callers` **10.36 ms** p50, `impact` **15.49 ms** p50 (heaviest transitive `impact` on the 381-file corpus: **0.25 s**).
- **Compact `map` payloads:** Default `10` symbols/file cuts dense-file `map` size by **~46%** vs 40 symbols/file (and **−82%** with `max_symbols: 0`).
- **Resilient parsing:** Files with syntax errors still yield recovered symbols marked as `recovered`.

---

## Current scope & roadmap

- **Supported today:**
  - JavaScript (embedded Tree-sitter `.bstb` grammar table and external scanner)
  - Full repository indexing into SQLite (`.tourniquet/index.db`)
  - `index`, `map`, `symbol`, `search`, `callers`, `callees`, `impact` via CLI and MCP `stdio`
  - `impact --diff`: what the uncommitted Git changes could affect
  - Incremental re-indexing and `tourniquet watch` filesystem monitoring
- **Next up:**
  - **Hardening:** destructuring and local alias resolution, automatic index refresh on MCP queries, and faster concurrent reads on Windows
  - **Additional languages:** TypeScript, Go, Python, Rust, and Blood
  - **Prebuilt binaries & public benchmark harness** for Windows, macOS, and Linux

---

## Architecture

- **Indexing pipeline:** `discover` (`walk` + `.gitignore`) → `extract` (Tree-sitter symbols, imports, calls, scopes) → `link` & `resolve` (cross-file reference resolution) → `store` (`bsqlite`)
- **Query engine:** `query` (`map`, `symbol`, `search`), `relations` (`callers`, `callees`, `impact`) and `changes` (what differs from `HEAD`), shared by `main` (CLI + `render`) and `server` (MCP `stdio`)

---

## Third-party notices

Grammar licenses are tracked in [`licenses/`](licenses/) (including [`tree-sitter-javascript`](licenses/tree-sitter-javascript.txt)).
