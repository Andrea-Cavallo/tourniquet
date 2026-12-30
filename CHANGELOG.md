# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0]

### Added

- Local JavaScript indexing (`.js`, `.jsx`, `.mjs`, `.cjs`) into `.tourniquet/index.db`, with cross-file resolution and incremental updates.
- CLI commands `index`, `watch`, `map`, `symbol`, `search`, `callers`, `callees` and `impact`.
- `impact --diff` to show the impact of uncommitted Git changes.
- MCP server over stdio (`tourniquet mcp`) exposing indexing and query tools.
- JSON output, pagination and file filtering for CLI queries.
