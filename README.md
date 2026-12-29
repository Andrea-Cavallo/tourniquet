![tourniquet — Stop the token bleed.](assets/tourniquet-banner.png)

Local AST and call graph indexing for AI coding agents. Built in **Blood**, with CLI and MCP interfaces.

**In development.**

## Why

Text search finds matching lines. To change a function safely, an agent needs its definition, its callers and the code a change would affect. Getting there with text search takes many calls and fills the context with code that doesn't matter.

tourniquet is being built to answer those questions directly, with file paths, line ranges and only the relevant source.