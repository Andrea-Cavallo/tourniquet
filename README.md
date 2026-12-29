![tourniquet — Stop the token bleed.](assets/tourniquet-banner.png)

# tourniquet

**Local AST and call-graph indexing for AI coding agents.**  
Built in [**Blood**](https://github.com/anomalyco/blood) (`0.0.25`), shipping as a single native executable with both a **CLI** and an **MCP server over `stdio`**.

> **Status: In active development (`v0.1.0`).**  
> JavaScript indexing, cross-file call-graph resolution, incremental updates with `watch`, CLI, and MCP are working today. Additional languages are planned.

---

## Why tourniquet?

Text search (`rg`, `grep`) finds matching lines. To change a function safely, an AI coding agent needs its **definition**, its **callers**, its **callees**, and the **downstream impact** (including which tests to run).

Getting there with text search takes a chain of tool calls and floods the context window with unrelated code. **tourniquet** indexes your repository locally into `.tourniquet/index.db` (SQLite) using Tree-sitter and answers structural questions directly — with file paths, line ranges, and only the relevant source.

### Design principles

- **One engine, two interfaces:** CLI and MCP expose the exact same 7 query operations and return equivalent results.
- **Honest over optimistic:** A name match is not a proven call. Every reference distinguishes `resolved`, `possible`/ambiguous, and `unresolved` (plus why), and every response reports stale, incomplete, or unsupported files instead of returning a silent empty result.
- **Zero-config file discovery:** Respects `.gitignore` and skips `.git` out of the box, following `ripgrep`'s conventions (exit codes: `0` found/done, `1` nothing found, `2` error).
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
# Overview of files, imports, and definitions
tourniquet map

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
```

Every query supports `--json` for structured output, `--limit <1..200>` / `--offset <N>` for pagination, and, except for `callees`, `--glob <GLOB>` to filter files as in `rg -g` (`!` excludes, repeatable). Source bodies stop at 200 lines unless `--max-lines` says otherwise, and the answer says how many lines were left out.

---

## MCP server

Start the MCP server over `stdio` from your repository root (`stdout` carries protocol messages only; logs go to `stderr`):

```sh
tourniquet mcp
```

Example MCP client configuration (Claude Code, Cursor, or any `stdio` MCP host):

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

### Exposed MCP tools

| Tool | Purpose |
| --- | --- |
| `index` | Create or update `.tourniquet/index.db` for the current repository. |
| `map` | List repository files with their imports and definitions. |
| `symbol` | Locate a symbol by exact name, `Class.method`, or `path#name` (optional `body: true`). |
| `search` | Fuzzy-search symbols by approximate name. |
| `callers` | List what calls/uses a symbol or imports a file, with evidence (optional `possible: true`). |
| `callees` | List what a symbol calls and uses, including unresolved calls and why. |
| `impact` | Compute transitive downstream impact (default `depth: 3`, up to `20`), call paths, and tests to run. |

---

## Accuracy & performance (current JavaScript engine)

Validated on a 381-file JavaScript corpus against TypeScript's type checker:

- **Zero false positives on resolved edges:** TypeScript's checker contradicts **0 of 12,278 resolved calls** and **0 of 4,019 resolved references** (calls that require full type/inheritance info intentionally stay unresolved rather than guessing).
- **Fast local rebuilds & queries:** Full rebuild of the 381-file corpus in **1.7 s**; heaviest transitive `impact` query measured in **0.25 s**.
- **Incremental updates:** On the same corpus, with `watch` a new definition can be queried **0.27 s** after saving (median); a separate `tourniquet index` takes **1.1 s** after one edit and **0.55 s** with nothing new.
- **Resilient parsing:** Files with syntax errors still yield recovered symbols marked as `recovered`.

---

## Current scope & roadmap

- **Supported today:**
  - JavaScript (embedded Tree-sitter `.bstb` grammar table and external scanner)
  - Full repository indexing into SQLite (`.tourniquet/index.db`)
  - `index`, `map`, `symbol`, `search`, `callers`, `callees`, `impact` via CLI and MCP `stdio`
  - Incremental re-indexing and `tourniquet watch` filesystem monitoring
- **Planned:**
  - `impact --diff`: what the current Git changes could affect
  - Additional languages (Go, TypeScript, Python, Rust, Blood)
  - End-to-end token and tool-call benchmarks against `ripgrep`

---

## Architecture

- **Indexing pipeline:** `discover` (`walk` + `.gitignore`) → `extract` (Tree-sitter symbols, imports, calls, scopes) → `link` & `resolve` (cross-file reference resolution) → `store` (`bsqlite`)
- **Query engine:** `query` (`map`, `symbol`, `search`) and `relations` (`callers`, `callees`, `impact`), shared by `main` (CLI + `render`) and `server` (MCP `stdio`)

---

## Third-party notices

Grammar licenses are tracked in [`licenses/`](licenses/) (including [`tree-sitter-javascript`](licenses/tree-sitter-javascript.txt)).
