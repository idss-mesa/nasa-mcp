# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""MCP 2026-07-28 conformance through the MCP SDK client (in-process server).

Every tool is listed and called through ``mcp.Client``; schemas, annotations, ``_meta``,
cache hints, structured/text equality, resources and prompts are checked.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from mcp import Client
from mcp.shared.exceptions import MCPError
from mcp.types import LATEST_PROTOCOL_VERSION

from nasa_mcp.server import JSON_SCHEMA_DIALECT, META_UPSTREAM, NasaServer
from tests.fixture_router import FixtureRouter
from tests.helpers import EVERY_TOOL_CALL

ANNOTATION_KEYS = ("read_only_hint", "destructive_hint", "idempotent_hint", "open_world_hint")
#: Measured compact size of tools/list when written; the bound allows 25 % growth.
TOOLS_LIST_MEASURED_BYTES = 128_000


def test_protocol_version_and_sdk() -> None:
    from importlib.metadata import version

    assert LATEST_PROTOCOL_VERSION == "2026-07-28"
    assert int(version("mcp").split(".")[0]) == 2


def test_no_unused_mcp_features_in_source() -> None:
    """Elicitation, sampling, roots, progress, logging/setLevel, SSE, sessions, tasks: unused."""
    src = Path(__file__).resolve().parent.parent / "src" / "nasa_mcp"
    text = "\n".join(p.read_text(encoding="utf-8") for p in src.rglob("*.py"))
    for word in ("ElicitRequest", "elicit(", "create_message(", "list_roots(",
                 "send_progress_notification", "SetLevelRequest", "on_set_logging_level",
                 "EventSourceResponse", "sse_starlette", "mcp-session-id", "TaskRequest"):  # fmt: skip
        assert word not in text, word


async def test_tools_list(server: NasaServer) -> None:
    async with Client(server.build_mcp_server()) as client:
        result = await client.list_tools()
        names = [t.name for t in result.tools]
        assert names == sorted(names) == sorted(EVERY_TOOL_CALL)
        size = len(json.dumps(result.model_dump(by_alias=True, mode="json", exclude_none=True)))
        assert size <= TOOLS_LIST_MEASURED_BYTES * 1.25, size
        for tool in result.tools:
            assert tool.name.startswith("nasa_")
            assert tool.title and tool.description and len(tool.description) <= 600
            assert "Next:" in tool.description
            assert tool.input_schema["$schema"] == JSON_SCHEMA_DIALECT
            assert tool.output_schema is not None
            assert tool.output_schema["$schema"] == JSON_SCHEMA_DIALECT
            jsonschema.Draft202012Validator.check_schema(tool.input_schema)
            jsonschema.Draft202012Validator.check_schema(tool.output_schema)
            assert tool.input_schema.get("additionalProperties") is False
            ann = tool.annotations
            assert ann is not None and ann.title
            for key in ANNOTATION_KEYS:
                assert isinstance(getattr(ann, key), bool), (tool.name, key)
            assert ann.read_only_hint is True and ann.destructive_hint is False
            meta = tool.meta or {}
            for key in ("surface", "endpoints", "providers", "usesApiKey"):
                assert f"io.nasa-mcp/{key}" in meta, (tool.name, key)
        keyed = {t.name for t in result.tools if (t.meta or {})["io.nasa-mcp/usesApiKey"]}
        assert keyed == {"nasa_neo_feed", "nasa_neo_lookup", "nasa_neo_browse",
                         "nasa_insight_weather"}  # fmt: skip


async def test_every_tool_through_the_sdk(server: NasaServer, router: FixtureRouter) -> None:
    async with Client(server.build_mcp_server()) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
        for name, args in EVERY_TOOL_CALL.items():
            result = await client.call_tool(name, args)
            assert not result.is_error, (name, result.structured_content)
            structured = result.structured_content
            assert isinstance(structured, dict)
            text = result.content[0].text  # type: ignore[union-attr]
            assert json.loads(text) == structured
            schema = tools[name].output_schema
            assert schema is not None
            jsonschema.Draft202012Validator(schema).validate(structured)
            meta = result.meta or {}
            assert META_UPSTREAM in meta and "io.modelcontextprotocol/serverInfo" in meta
            assert set(meta[META_UPSTREAM]) >= {"requests", "cacheHits", "byProvider"}
            assert structured["nextSteps"]
            if name not in ("nasa_ping", "nasa_list_services"):
                assert structured["source"]["citation"], name
    assert not router.unexpected


#: One error-producing call per tool: an unknown argument (no upstream request is made).
ERROR_CALLS: dict[str, dict[str, Any]] = {name: {"unknown": 1} for name in EVERY_TOOL_CALL}


async def test_tool_errors_are_results(server: NasaServer) -> None:
    async with Client(server.build_mcp_server()) as client:
        bad = await client.call_tool("nasa_neo_lookup", {"asteroid_id": "bogus"})
        assert bad.is_error and bad.structured_content is None
        assert json.loads(bad.content[0].text)["error"]["code"] == "invalid_argument"  # type: ignore[union-attr]
        unknown = await client.call_tool("nasa_nope", {})
        assert unknown.is_error and unknown.structured_content is None
        assert json.loads(unknown.content[0].text)["error"]["code"] == "unknown_tool"  # type: ignore[union-attr]


async def test_error_results_never_violate_the_output_schema(
    server: NasaServer, router: FixtureRouter
) -> None:
    """structuredContent must match outputSchema; error results therefore carry none.

    The TypeScript SDK validates structuredContent even when isError is set and throws -32602
    on a mismatch (review 2026-11-18), so a success-shaped schema plus an error envelope would
    turn every tool error into a protocol fault.
    """
    async with Client(server.build_mcp_server()) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
        assert set(ERROR_CALLS) == set(tools)
        for name, args in ERROR_CALLS.items():
            result = await client.call_tool(name, args)
            assert result.is_error, name
            if result.structured_content is not None:  # pragma: no cover - the regression
                jsonschema.Draft202012Validator(tools[name].output_schema).validate(
                    result.structured_content
                )
            assert result.structured_content is None, name
            error = json.loads(result.content[0].text)["error"]  # type: ignore[union-attr]
            assert error["code"] and error["message"], name
    assert not router.unexpected


async def test_resources_and_prompts(server: NasaServer) -> None:
    async with Client(server.build_mcp_server()) as client:
        listed = await client.list_resources()
        uris = {str(r.uri) for r in listed.resources}
        assert {
            "nasa://guide/overview",
            "nasa://guide/api-key",
            "nasa://reference/services",
        } <= uris
        templates = await client.list_resource_templates()
        assert len(templates.resource_templates) == 2
        read = await client.read_resource("nasa://guide/api-key")
        assert "NASA_MCP_NASA__API_KEY" in read.contents[0].text  # type: ignore[union-attr]
        with pytest.raises(MCPError) as info:
            await client.read_resource("nasa://guide/api-kee")
        assert info.value.code == -32602
        assert info.value.data["code"] == "not_found"
        assert "nasa://guide/api-key" in info.value.data["didYouMean"]
        prompts = await client.list_prompts()
        assert len(prompts.prompts) == 3
        got = await client.get_prompt("nasa_asteroid_watch", {"start_date": "2026-11-27"})
        assert "nasa_neo_feed" in got.messages[0].content.text  # type: ignore[union-attr]
        with pytest.raises(MCPError) as info:
            await client.get_prompt("nasa_asteroid_watch", {"start_date": "x"})
        assert info.value.code == -32602


async def test_cache_hints(server: NasaServer) -> None:
    async with Client(server.build_mcp_server(), cache=None) as client:
        tools: Any = await client.list_tools()
        assert tools.ttl_ms == 300_000 and tools.cache_scope == "public"
        prompts: Any = await client.list_prompts()
        assert prompts.ttl_ms == 86_400_000 and prompts.cache_scope == "public"
        res: Any = await client.list_resources()
        assert res.ttl_ms == 3_600_000 and res.cache_scope == "public"


async def test_http_tool_list_is_the_same(http_server: NasaServer, server: NasaServer) -> None:
    async with Client(http_server.build_mcp_server()) as client:
        http_names = [t.name for t in (await client.list_tools()).tools]
    async with Client(server.build_mcp_server()) as client:
        stdio_names = [t.name for t in (await client.list_tools()).tools]
    assert http_names == stdio_names and len(http_names) == 40
