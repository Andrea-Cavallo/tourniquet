# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.1] - 2027-01-02

### Changed

- The README is shorter and lists what is supported for Go. Details moved to `docs/details.md`, full measurements to `bench/README.md`.
- CI tests each commit once instead of twice when a pull request is open.

## [0.3.0] - 2027-01-01

### Added

- Go (`.go`): definitions, imports through `go.mod`, `go.work`, `replace` and `vendor`, calls found through declared types, embedding and generics, and implementations behind an interface as candidates.
- `bench/accuracy_go.py` compares every call in a Go repository with `go/types`.
- Over MCP, the first question in a Git repository makes the index if there is none, and remakes one from another version.
- `.tourniquet/` has its own `.gitignore`, so the index doesn't show up in Git.

### Changed

- In a subfolder, commands work on the repository it is in: the nearest folder above with an index or a `.git`. `index` used to make a separate index there.
- Requires Blood 0.0.30. Existing indexes are rebuilt by `index`.

## [0.2.0] - 2026-12-30

### Added

- TypeScript (`.ts`, `.tsx`, `.mts`, `.cts`): definitions, imports, calls and uses in types.
- Imports of packages kept in the repository's own `node_modules` lead to their files, as Node resolves them.
- `path#name` also finds a method or an inner function by its plain name; if several match, they are listed.
- Methods are found on objects whose class the code shows: `new A().go()`, variables and fields that only hold such objects, functions that return them, chains of methods that return `this`, and `const self = this`. A declared TypeScript type gives a possible target, reported as ambiguous.
- `a["go"]()` is read as `a.go()`.
- Archives with an executable for Windows, Linux and macOS, built and tested by CI.
- `bench/`: scripts that measure accuracy against TypeScript, speed and memory on any repository, and the tokens an agent spends with and without tourniquet.

### Changed

- On Windows, MCP answers follow file events instead of reading every file.
- A member that something may have overwritten is reported as ambiguous in more cases, also when the write goes through another variable, a parameter, a function's result, an instance or `eval`.
- Constructors are no longer ambiguous because of what is written to instances.
- What a `require` made for another folder loads is reported as a possible import.
- Requires Blood 0.0.28. Existing indexes are rebuilt by `index`.

### Fixed

- `export type * from` no longer hides the exports after it.
- What a function does to an object made in the call, as in `patch(new A())`, counts as a write.

## [0.1.0]

### Added

- Local JavaScript indexing (`.js`, `.jsx`, `.mjs`, `.cjs`) into `.tourniquet/index.db`, with cross-file resolution and incremental updates.
- CLI commands `index`, `watch`, `map`, `symbol`, `search`, `callers`, `callees` and `impact`.
- `impact --diff` to show the impact of uncommitted Git changes.
- MCP server over stdio (`tourniquet mcp`) exposing indexing and query tools.
- JSON output, pagination and file filtering for CLI queries.
