# tourniquet

**Stop the token bleed for AI coding agents.**

tourniquet is a local code index written in [Blood](https://github.com/anomalyco/blood). It gives AI coding agents direct answers about a repository's symbols and call relationships, so they don't have to piece them together from text searches and full-file reads.

> **Status:** early development. There is nothing to install yet.

## Why

Text search finds matching lines. To change a function safely, an agent needs its definition, its callers and the code a change would affect. Getting there with text search takes many calls and fills the context with code that doesn't matter.

tourniquet is being built to answer those questions directly, with file paths, line ranges and only the relevant source.

## Design

- **Local:** the index stays in your repository folder, with no remote service.
- **CLI and MCP:** the same answers from the terminal or from an MCP client.
- **Incremental:** only what changed is indexed again.
- **Honest results:** stale data and unresolved references are reported, not hidden.
