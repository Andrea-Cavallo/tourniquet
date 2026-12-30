# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- TypeScript (`.ts`, `.tsx`, `.mts`, `.cts`): definitions, imports, calls and uses in types.
- Imports of packages kept in the repository's own `node_modules` lead to their files, as Node resolves them.
- `path#name` also finds a method or an inner function by its plain name; if several match, they are listed.

### Changed

- On Windows, MCP answers follow file events instead of reading every file.
- A member that something may have overwritten is reported as ambiguous in more cases, also when the write goes through another variable, a parameter, a function's result, an instance or `eval`.
- Constructors are no longer ambiguous because of what is written to instances.
- What a `require` made for another folder loads is reported as a possible import.
- Requires Blood 0.0.28. Existing indexes are rebuilt by `index`.

## [0.1.0]

### Added

- Local JavaScript indexing (`.js`, `.jsx`, `.mjs`, `.cjs`) into `.tourniquet/index.db`, with cross-file resolution and incremental updates.
- CLI commands `index`, `watch`, `map`, `symbol`, `search`, `callers`, `callees` and `impact`.
- `impact --diff` to show the impact of uncommitted Git changes.
- MCP server over stdio (`tourniquet mcp`) exposing indexing and query tools.
- JSON output, pagination and file filtering for CLI queries.
