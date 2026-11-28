---
title: "Connect an MCP client"
description: "Register nasa-mcp with Claude Code, Claude Desktop or any MCP client over stdio, or point a client at the HTTP endpoint."
type: Guide
tags:
  - clients
  - claude
  - stdio
  - http
generated:
  by: "claude/opus-5.5"
  at: "2026-11-27T00:00:00Z"
sources:
  - id: design
    resource: "DESIGN.md"
    title: "nasa-mcp design"
    author: "team:nasa-mcp"
status: stable
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# Connect an MCP client

## Claude Code (stdio)

```bash
claude mcp add nasa -- uv run --directory /path/to/nasa-mcp nasa-mcp
```

To pass your api.nasa.gov key, add `-e NASA_MCP_NASA__API_KEY=<your-api-key>` before the `--`,
taking the value from your own secret store; never paste it into a shared or committed file.
Add `-s user` to register the server for every project.

## Claude Desktop and other stdio clients

```json
{
  "mcpServers": {
    "nasa": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/nasa-mcp", "nasa-mcp"],
      "env": {
        "NASA_MCP_NASA__API_KEY": "<your-api-key>"
      }
    }
  }
}
```

The `env` block is optional: without it the server uses DEMO_KEY, which allows only about ten
NeoWs/InSight requests before a long block ([details](api-key.md)). All other tools work without
a key. Keep the config file private: it holds the key in plain text.

## Streamable HTTP

Start the server with `nasa-mcp --transport http` (127.0.0.1:8080 by default) and point the client
at `http://127.0.0.1:8080/mcp`. The endpoint is stateless: no session header, plain JSON
responses, `POST` only. Over HTTP the operator's key is used only when
`NASA_MCP_NASA__ALLOW_KEY_IN_HTTP_MODE=true`. See [Transports](../mcp/transports.md).
