![tourniquet — Stop the token bleed.](assets/tourniquet-banner.png)

# tourniquet

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![CI](https://github.com/Andrea-Cavallo/tourniquet/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Andrea-Cavallo/tourniquet/actions/workflows/ci.yml) [![Language: Blood](https://img.shields.io/badge/language-Blood-red.svg)](https://github.com/anomalyco/blood) [![MCP compatible](https://img.shields.io/badge/MCP-compatible-purple.svg)](#connect-an-ai-agent-mcp) [![HOL Blood scan](https://img.shields.io/endpoint?url=https%3A%2F%2Fhol.org%2Fapi%2Fregistry%2Fbadges%2Fblood%2Fawesome-tourniquet)](https://hol.org/registry/blood-lang/awesome-tourniquet/trust)

**A local code index that tells AI coding agents where a symbol is defined, who calls it and what a change affects.**

Text search returns matching lines, so an agent has to run several searches and read whole files to work out the structure. tourniquet indexes JavaScript, TypeScript and Go and gives the answer directly, from the command line or over MCP. When a call can't be proven, it says so. Everything runs locally, without telemetry.

## Results

**Tokens.** The same agent answered 20 "which functions call X?" questions on five public repositories, with and without tourniquet:

| Mean per question | Text search | With tourniquet | Difference |
| --- | --- | --- | --- |
| Tokens read while exploring | 5,078 | 2,621 | **-48%** |
| Cost, warm cache | $0.042 | $0.033 | **-21%** |
| Cost, cold cache | $0.059 | $0.053 | -9% (not proven) |
| Total input tokens, cache included | 28,251 | 29,095 | +3% (no real difference) |
| Correct answers | 20 of 20 | 20 of 20 | |

**Accuracy and speed.** Six public repositories per column, compared with TypeScript's type checker and Go's `go/types`:

| | JavaScript and TypeScript | Go |
| --- | --- | --- |
| Calls reported as `resolved` that match | 55,057 of 55,064 | 92,285 of 92,285 |
| Known calls resolved, by repository | 58% to 92% | 87% to 100% |
| Full index | 0.12 to 2.7 s | 0.07 to 4.1 s |
| `callers` over MCP, median | 1.1 to 4.3 ms | 1.1 to 2.2 ms |

The Go figures are from after fixing 14 wrong calls that the first run found. Speed was measured on Windows. On Linux and macOS every question reads all files, so answers take longer; not measured yet. Full tables, method and scripts: [`bench/`](bench/README.md).

## Install

Download the archive for your system from [Releases](https://github.com/Andrea-Cavallo/tourniquet/releases), unpack it and put `tourniquet` in a folder on your `PATH`. `tourniquet --version` tells you it works. It's one file; on Windows it needs the [Visual C++ runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe), which most systems already have.

| System | Archive |
| --- | --- |
| Windows, x86-64 | `tourniquet-<version>-windows-x86_64.zip` |
| Linux, x86-64, any distribution | `tourniquet-<version>-linux-x86_64.tar.gz` |
| macOS 15 or newer, Apple silicon | `tourniquet-<version>-macos-arm64.tar.gz` |

`SHA256SUMS.txt` lists the checksums. The executables aren't signed: on macOS run `xattr -d com.apple.quarantine tourniquet` if it won't open; on Windows SmartScreen may ask you to confirm.

To build it yourself, install [Blood](https://github.com/anomalyco/blood) `0.0.30` and run `blood build`. On Windows you also need Clang 16+, `lld-link`, MSVC C++ Build Tools and the Windows SDK.

## Quick start

From your repository root:

```sh
tourniquet index
tourniquet map --max-symbols 0
tourniquet symbol src/auth.js#verifyToken --body
tourniquet callers src/auth.js#verifyToken
tourniquet impact --diff
```

## Connect an AI agent (MCP)

Register `tourniquet mcp` as a stdio server, with an absolute path to the executable, started in the repository. In a Git repository the first question makes the index, and answers follow your edits.

Claude Code:

```json
{"mcpServers":{"tourniquet":{"command":"/absolute/path/to/tourniquet","args":["mcp"]}}}
```

Codex CLI (`config.toml`):

```toml
[mcp_servers.tourniquet]
command = "/absolute/path/to/tourniquet"
args = ["mcp"]
cwd = "/absolute/path/to/repository"
```

OpenCode (`opencode.json`):

```json
{"mcp":{"tourniquet":{"type":"local","command":["/absolute/path/to/tourniquet","mcp"],"enabled":true}}}
```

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

## Go compatibility

No Go toolchain is needed: tourniquet reads the source files itself, on Windows, Linux and macOS.

| | Support |
| --- | --- |
| Syntax | Go 1.26 and earlier, generics included, apart from the two cases below |
| Modules | `go.mod`, `go.work`, `replace` with a local folder, `vendor` |
| Calls | Resolved by scope, package and declared type, with embedding and generics |
| Calls through an interface | Ambiguous, with the implementations in the repository as candidates |
| Build tags | All variants are indexed; a call to something defined once per variant is ambiguous |
| Standard library and downloaded modules | External: calls into them stay unresolved |
| cgo and `reflect` | Not followed |

`new([]T{...})` and type parameters on methods are syntax errors for the grammar: the file is marked as partly indexed and the rest of it still works. Checked against `go/types` of Go 1.27.5 on cobra, gin, fzf, caddy, grpc-go and prometheus.

## Limits

- Only JavaScript, TypeScript and Go. Files ignored by Git, hidden files and files over 4 MiB are skipped.
- Dynamic calls, and methods on objects whose class the code doesn't show, can stay ambiguous or unresolved.
- A function replaced at run time by a test tool such as `jest.mock` can still be reported as resolved to the original.
- Calls into `node_modules`, when Git ignores it, and between workspaces by package name stay unresolved.

[All the limits, what is indexed for each language, and how MCP answers stay fresh](docs/details.md).

## Troubleshooting

| What you see | What to do |
| --- | --- |
| `no index here` | Run `tourniquet index` in the repository. |
| `this index comes from another version` | Run `tourniquet index`: it builds a new one (over MCP this happens by itself). An index only works with the version that made it, and nothing in `.tourniquet/` needs to be kept. |
| 0 files indexed | Only JavaScript, TypeScript and Go are read, and files ignored by Git are skipped. |
| A caller is missing | Look at `--possible`, then at [the limits](docs/details.md#limits). |
| The agent doesn't see the tools | Use an absolute path to the executable and start the agent in the repository root. |

To uninstall, delete the executable and the `.tourniquet/` folders.

## Roadmap

- Add Python, Rust and Blood support.
- Resolve packages of the same repository imported by name (workspaces).

## License

[MIT](LICENSE). Third-party grammar licenses: [`licenses/`](licenses/), including [`tree-sitter-javascript`](licenses/tree-sitter-javascript.txt), [`tree-sitter-typescript`](licenses/tree-sitter-typescript.txt) and [`tree-sitter-go`](licenses/tree-sitter-go.txt). The executable also contains parts of Blood and of the works it lists: [`blood.txt`](licenses/blood.txt), [`blood-third-party.md`](licenses/blood-third-party.md), [`unicode.txt`](licenses/unicode.txt).

[Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)
