"""Exercise the unpacked distribution using an MCP client and a synthetic project."""

import asyncio
import json
import os
import tempfile
from pathlib import Path
from zipfile import ZipFile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from splicairn.sample import seed


async def check():
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        root = tmp / "Dispatch sample"
        os.environ["SPLICAIRN_HOME"] = str(tmp / "private")
        seed(root)
        install = tmp / "bundle"
        with ZipFile(Path(__file__).resolve().parents[1] / "dist/splicairn.mcpb") as z:
            z.extractall(install)
        config = json.loads((install / "manifest.json").read_text())["server"][
            "mcp_config"
        ]
        args = [
            s.replace("${__dirname}", str(install)).replace(
                "${user_config.workspace}", str(root)
            )
            for s in config["args"]
        ]
        params = StdioServerParameters(
            command=config["command"],
            args=args,
            env={
                k: v
                for k, v in os.environ.items()
                if k
                in {
                    "SPLICAIRN_HOME",
                    "TEMP",
                    "TMP",
                    "UV_CACHE_DIR",
                    "UV_PROJECT_ENVIRONMENT",
                    "UV_NO_SYNC",
                    "UV_OFFLINE",
                    "UV_PYTHON_DOWNLOADS",
                    "PYTHONDONTWRITEBYTECODE",
                }
            },
        )
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()
            assert {t.name for t in (await client.list_tools()).tools} == {
                "ask_memory",
                "memory_search",
                "memory_timeline",
                "project_context",
                "suggest_topics",
                "task_plan",
                "evidence",
                "action_guard",
                "latest_handoff",
            }
            result = await client.call_tool(
                "project_context", {"query": "retry policy"}
            )
            assert not result.isError and "30 second" in str(result.content)
            assert "immediately" not in str(result.content)
            print("Read-only desktop bundle recovered the corrected decision.")


if __name__ == "__main__":
    asyncio.run(check())
