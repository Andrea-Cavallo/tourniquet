![tourniquet — Stop the token bleed.](assets/tourniquet-banner.png)

# tourniquet

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![CI](https://github.com/Andrea-Cavallo/tourniquet/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Andrea-Cavallo/tourniquet/actions/workflows/ci.yml) [![Language: Blood](https://img.shields.io/badge/language-Blood-red.svg)](https://github.com/anomalyco/blood) [![MCP compatible](https://img.shields.io/badge/MCP-compatible-purple.svg)](#connect-an-ai-agent-mcp) [![HOL Blood scan](https://img.shields.io/endpoint?url=https%3A%2F%2Fhol.org%2Fapi%2Fregistry%2Fbadges%2Fblood%2Fawesome-tourniquet)](https://hol.org/registry/blood-lang/awesome-tourniquet/trust)

**A local code index that helps AI coding agents find definitions, callers and the impact of a change.**

Text search only finds matching lines, so agents often chain searches and read whole files to see what a change affects. **tourniquet** indexes JavaScript, TypeScript and Go into `.tourniquet/index.db` and answers structural questions through a CLI or an MCP server. Everything runs locally, without telemetry.

## Install

Download the archive for your system from [Releases](https://github.com/Andrea-Cavallo/tourniquet/releases), unpack it and put `tourniquet` in a folder on your `PATH`. `tourniquet --version` tells you it works. It's one file; on Windows it needs the [Visual C++ runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe), which most systems already have.

| System | Archive |
| --- | --- |
| Windows, x86-64 | `tourniquet-<version>-windows-x86_64.zip` |
| Linux, x86-64, any distribution | `tourniquet-<version>-linux-x86_64.tar.gz` |
| macOS 15 or newer, Apple silicon | `tourniquet-<version>-macos-arm64.tar.gz` |

`SHA256SUMS.txt` lists the checksums. The executables aren't signed: on macOS run `xattr -d com.apple.quarantine tourniquet` if it won't open; on Windows SmartScreen may ask you to confirm.

## Build from source

Requires [Blood](https://github.com/anomalyco/blood) `0.0.30`; on Windows, also Clang 16+, `lld-link`, MSVC C++ Build Tools and the Windows SDK.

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

In a subfolder, commands work on the whole repository: the nearest folder above with an index or a `.git`. Paths always start from there, and a line on stderr says so. A repository in your home folder itself counts only when you are in that folder. The index keeps itself out of Git.

## Connect an AI agent (MCP)

From your repository root, register tourniquet as a stdio MCP server in your agent, using this command:

```sh
tourniquet mcp
```

Exposed tools: `index`, `map`, `symbol`, `search`, `callers`, `callees`, `impact`.

Use an absolute executable path and start the server in the repository to index, or in one
of its folders. In a Git repository the first question makes the index; elsewhere run `index` once. Use `map` to pick a file and definition, then pass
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

- JavaScript (`.js`, `.jsx`, `.mjs`, `.cjs`), TypeScript (`.ts`, `.tsx`, `.mts`, `.cts`) and Go (`.go`) only. Respects `.gitignore`; skips hidden files and files over 4 MiB.
- `x.go()` is resolved when the code shows which class `x` was made from: `new A()`, a field or variable that only ever holds such objects, or a function that returns them. A declared TypeScript type (`x: A`) only makes `A.go` a possible target, reported as ambiguous, and an interface says nothing. Members of interfaces aren't listed, and calls into a namespace (`N.go()`) stay unresolved. A decorator on a class is assumed not to replace it. Syntax that the grammar doesn't know marks a file as partially indexed.
- Dynamic calls and methods on unknown types may remain unresolved. Results distinguish resolved, ambiguous and unresolved relationships, and show the code around those that aren't proven.
- Packages ignored by Git, as `node_modules` usually is, are external: calls into them stay unresolved. So do calls between workspaces of the same repository by package name.
- Syntax errors can leave files partially indexed. MCP queries follow edits on their own; for the CLI, refresh with `index` or `watch`.
- A function put in place of another at run time is followed through variables, parameters, function results and instances of a class. It isn't when a test tool replaces a whole module (`jest.mock`, `require.cache`), when a callback does it, or when the object is reached through a property (`x.y.go = ...`): such calls can still be reported as resolved to the original.
- Developed on Windows. On Linux and macOS the tests and the MCP check run in CI, and MCP queries read every file again instead of following events.

- **Go:** a call through an interface is ambiguous, with the implementations in the repository as candidates; with over 20 of them, such calls only show with `callers --possible`. So is a call to something defined once per build tag or system: tourniquet doesn't choose a build. Values that come out of generic functions of other modules, `reflect` and cgo aren't followed. `new([]T{...})`, new in Go 1.26, is a syntax error for the grammar.

| | JavaScript | TypeScript | Go |
| --- | --- | --- | --- |
| Definitions | functions, classes, methods, top-level variables | the same, plus interfaces, types, enums and namespaces | functions, methods, structs, interfaces and their methods, types, package variables and constants |
| Imports | ES modules, CommonJS, `package.json` aliases, packages whose `node_modules` folder is in the repository | the same, plus `import x = require()` and `.js` paths that mean `.ts` files | packages, through `go.mod`, `go.work`, `replace` and `vendor` |
| Calls | by scope, import, `this`, `super`, known objects and classes | the same; not through declared types | by scope, package and declared type, with embedding and generics |
| Uses | names and members | the same, plus uses in types | the same as TypeScript |

## Benchmarks

### Tokens

The same agent answered "which functions call X?" 20 times with text search only, and 20 times with tourniquet added. The questions were drawn at random from five public repositories.

| Mean per question | Text search | With tourniquet | Difference |
| --- | --- | --- | --- |
| Tokens read while exploring | 5,078 | 2,621 | **-48%** (p = 0.004) |
| Cost at API prices, warm cache | $0.042 | $0.033 | -21% (p < 0.001) |
| Cost if every session starts with a cold cache | $0.059 | $0.053 | -9% (not proven, p = 0.16) |
| Total input tokens, cache included | 28,251 | 29,095 | +3% (no real difference, p = 0.78) |
| Tool calls | 2.8 | 2.6 | -5% (no real difference, p = 0.74) |
| Correct answers | 20 of 20 | 20 of 20 | |

- **Tokens read while exploring** are what the answers of the tools add to the conversation. They leave out tourniquet's own instructions and tool definitions, about 1,300 tokens in every request; the total includes them.
- **The total doesn't fall** because of those, and because in 19 of 20 sessions the agent also ran a text search to confirm the answer.
- **The cost depends on the cache.** The sessions ran back to back, so many found the start of the conversation already cached. The cold figure is recomputed from the same sessions.
- **What it doesn't show:** one kind of question, one model (Claude Sonnet 5.6 in Claude Code 2.1.356) and one session per question. Writing code was not measured.

### Accuracy and speed

Six public repositories, none of them used to develop tourniquet. [`bench/`](bench/) has the scripts, the exact commits and the method, so you can run it yourself. One fix came from these runs: typeorm showed that `export type * from` wasn't read, and went from 47% to 58%.

| | pino | got | fastify | vue | eslint | typeorm |
| --- | --- | --- | --- | --- | --- | --- |
| Files / thousand lines | 176 / 20 | 183 / 83 | 309 / 86 | 534 / 180 | 1,538 / 560 | 3,639 / 308 |
| `resolved` calls that match TypeScript | 373 | 3,351 | 992 | 13,445 | 12,851 | 24,045 |
| `resolved` calls that don't | 0 | 0 | 0 | 7 | 0 | 0 |
| Known calls resolved | 92% | 86% | 80% | 91% | 83% | 58% |
| … or listed as ambiguous | 92% | 92% | 81% | 92% | 87% | 61% |
| Full index | 0.12 s | 0.48 s | 0.44 s | 1.3 s | 1.2 s | 2.7 s |
| Index update, one file edited | 0.13 s | 0.40 s | 0.35 s | 0.90 s | 1.0 s | 1.7 s |
| `callers` over MCP, p50 / p95 | 1.1 / 1.8 ms | 1.3 / 2.5 ms | 1.3 / 1.6 ms | 1.6 / 3.1 ms | 2.2 / 2.7 ms | 4.3 / 10 ms |
| `impact` over MCP, p50 / p95 | 1.2 / 8.3 ms | 1.9 / 5.8 ms | 2.1 / 13 ms | 3.8 / 24 ms | 4.1 / 6.9 ms | 9.4 / 284 ms |
| `callers` right after an edit, p50 / p95 | 22 / 33 ms | 48 / 61 ms | 37 / 41 ms | 168 / 179 ms | 91 / 100 ms | 318 / 341 ms |
| `callers` from the CLI, p50 / p95 | 14 / 19 ms | 14 / 21 ms | 15 / 22 ms | 24 / 30 ms | 49 / 60 ms | 132 / 233 ms |
| Peak memory, index / MCP | 47 / 68 MB | 112 / 155 MB | 124 / 172 MB | 243 / 312 MB | 213 / 275 MB | 416 / 531 MB |
| Index / source size | 2.8 / 0.5 MB | 11 / 2.6 MB | 12 / 2.5 MB | 39 / 5.3 MB | 26 / 14 MB | 79 / 11 MB |

- **Known calls** are those for which TypeScript 5.9.3 finds exactly one function or class in the repository. Without installed dependencies many calls have no known target: 407 in pino, 41,626 in typeorm.
- **The 7 in vue** were read by hand: `computed` is a wrapper declared as `typeof` the function it wraps. TypeScript names the wrapped function, tourniquet the wrapper, which is what runs.
- **What is missed** is mostly methods on parameters and results whose class only a type or an interface tells. They are reported as unresolved or ambiguous, not left out.
- Windows 11, Intel i7-14700KF, 64 GB, SSD, Blood 0.0.28, December 2026. On Linux and macOS every question still checks all files, so answers take longer; not measured yet.

**Go**, against the compiler's own type checker (`go/types`, Go 1.27.5), on six more public repositories. Two fixes came from these runs, after 14 `resolved` calls turned out wrong: 13 in grpc-go, 1 in gin. The table is from after the fixes.

| | cobra | gin | fzf | caddy | grpc-go | prometheus |
| --- | --- | --- | --- | --- | --- | --- |
| Go files / thousand lines | 36 / 17 | 105 / 27 | 94 / 38 | 442 / 145 | 1,105 / 370 | 790 / 437 |
| `resolved` calls that match `go/types` | 2,207 | 3,480 | 3,289 | 10,287 | 34,773 | 38,249 |
| `resolved` calls that don't | 0 | 0 | 0 | 0 | 0 | 0 |
| Known calls resolved | 100% | 97% | 96% | 99.5% | 99.9% | 87% |
| … or listed as ambiguous | 100% | 99% | 99.9% | 99.9% | 100% | 99.9% |
| Full index | 0.07 s | 0.13 s | 0.17 s | 0.52 s | 2.0 s | 4.1 s |
| Index update, one file edited | 0.08 s | 0.11 s | 0.15 s | 0.37 s | 1.1 s | 1.3 s |
| `callers` over MCP, p50 / p95 | 1.1 / 1.4 ms | 2.2 / 3.3 ms | 1.2 / 1.5 ms | 1.3 / 1.8 ms | 1.8 / 3.7 ms | 1.7 / 4.3 ms |
| `callers` right after an edit, p50 / p95 | 22 / 42 ms | 26 / 40 ms | 39 / 49 ms | 37 / 49 ms | 103 / 122 ms | 122 / 144 ms |
| Peak memory, index / MCP | 27 / 52 MB | 43 / 78 MB | 48 / 89 MB | 130 / 186 MB | 322 / 418 MB | 427 / 578 MB |

- **Known calls** run exactly one function or method of the repository. Calls through an interface are counted apart: the interface's method is among the candidates in 13,704 of 14,252.
- **Prometheus** defines its labels three times, one per build tag, so 5,763 calls are ambiguous. Its speed and memory include 272 JavaScript and TypeScript files.

Still to measure:

- [ ] Tokens on other tasks, such as changing code, and with other agents.
- [ ] `watch` on Linux and macOS, and three different MCP hosts.

## Troubleshooting

| What you see | What to do |
| --- | --- |
| `no index here` | Run `tourniquet index` in the repository. |
| `this index comes from another version` | Run `tourniquet index`: it builds a new one (over MCP this happens by itself). An index only works with the version that made it, and nothing in `.tourniquet/` needs to be kept. |
| 0 files indexed | Only JavaScript, TypeScript and Go are read, and files ignored by Git are skipped. |
| A caller is missing | Look at `--possible`, then at [Current limits](#current-limits). |
| The agent doesn't see the tools | Use an absolute path to the executable and start the agent in the repository root. |

To uninstall, delete the executable and the `.tourniquet/` folders.

## Roadmap

- Add Python, Rust and Blood support.
- Resolve packages of the same repository imported by name (workspaces).

## License

[MIT](LICENSE). Third-party grammar licenses: [`licenses/`](licenses/), including [`tree-sitter-javascript`](licenses/tree-sitter-javascript.txt), [`tree-sitter-typescript`](licenses/tree-sitter-typescript.txt) and [`tree-sitter-go`](licenses/tree-sitter-go.txt). The executable also contains parts of Blood and of the works it lists: [`blood.txt`](licenses/blood.txt), [`blood-third-party.md`](licenses/blood-third-party.md), [`unicode.txt`](licenses/unicode.txt).

[Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)
