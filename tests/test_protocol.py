import os
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from splicairn import Engine


@pytest.mark.asyncio
@pytest.mark.parametrize("writable", [False, True])
async def test_protocol(engine, writable):
    engine.remember("instruction", "privacy", "Do not log payloads")
    id = engine.remember("decision", "transport", "Use HTTP retries")["id"]
    env = {
        k: os.environ[k]
        for k in (
            "SPLICAIRN_HOME",
            "PYTHONPATH",
            "TEMP",
            "TMP",
            "PYTHONUTF8",
            "PYTHONDONTWRITEBYTECODE",
        )
        if k in os.environ
    }
    args = ["-m", "splicairn", "--lexical", "--root", str(engine.root), "mcp"] + (
        ["--allow-checkpoint"] if writable else []
    )
    async with (
        stdio_client(
            StdioServerParameters(command=sys.executable, args=args, env=env)
        ) as streams,
        ClientSession(*streams) as client,
    ):
        await client.initialize()
        tools = await client.list_tools()
        assert ("checkpoint" in {t.name for t in tools.tools}) == writable
        assert (await client.list_resources()).resources
        assert (await client.read_resource("splicairn://workspace/status")).contents
        assert not (await client.call_tool("evidence", {"id": id})).isError
        assert (await client.call_tool("evidence", {"id": True})).isError
        assert (await client.call_tool("evidence", {"id": "1"})).isError
        assert (
            await client.read_resource(f"splicairn://workspace/evidence/{id}")
        ).contents
        revisions = await client.call_tool("memory_timeline", {"scope": "transport"})
        assert not revisions.isError and "HTTP retries" in str(revisions.content)
        assert (
            await client.call_tool("memory_search", {"query": "retries", "limit": 999})
        ).isError
        assert (
            await client.call_tool(
                "memory_search", {"query": "retries", "root": "/other"}
            )
        ).isError
        assert all(
            t.inputSchema.get("additionalProperties") is False for t in tools.tools
        )
        result = await client.call_tool("project_context", {"query": "retries"})
        assert "HTTP" in str(result.content) and "payloads" in str(result.content)
        narrowed = await client.call_tool(
            "project_context", {"query": "retries", "scope": "other"}
        )
        assert not narrowed.isError
        assert "HTTP" not in str(narrowed.content) and "payloads" in str(
            narrowed.content
        )
        assert (
            await client.call_tool(
                "project_context", {"query": "retries", "scope": "x" * 161}
            )
        ).isError
        if writable:
            assert not (
                await client.call_tool(
                    "checkpoint",
                    {"completed": "fix timeout", "pending": "audit queue"},
                )
            ).isError
    if writable:
        assert Engine(engine.root, "new", None).search("audit")[0]["source"] == "mcp"
