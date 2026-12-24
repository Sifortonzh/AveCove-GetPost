"""Run with integrations/requirements.txt installed and GOPOST_TOKEN_FILE set."""
import asyncio
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters


async def probe():
    command = StdioServerParameters(command=sys.executable,
                                    args=[str(Path(__file__).resolve().parents[1]/"integrations/server.py")],
                                    env={k:v for k,v in os.environ.items() if k.startswith("GOPOST_")})
    async with Client(command) as client:
        tools = await client.list_tools()
        print("MCP tools:", len(tools.tools))
        result = await client.call_tool("today", {})
        assert not result.is_error
        print("today OK")


if __name__ == "__main__":
    asyncio.run(probe())
