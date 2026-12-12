"""Real subprocess/stdio MCP handshake, tool discovery and calls; no external APIs."""
import asyncio
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from api.services.response_schema import APIResponse

ROOT = Path(__file__).resolve().parents[2]
CALLS = {
    "query_weather": {"county": "新北市", "district": "淡水區"},
    "query_routes": {"origin": "A", "destination": "B"},
    "query_youbike": {"city": "新北市"},
    "query_places": {"address": "淡江", "place_type": "銀行"},
}


async def exercise(script, offline_success):
    parameters = StdioServerParameters(command=sys.executable, args=[str(script)], cwd=str(ROOT))
    async with stdio_client(parameters) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            discovered = await session.list_tools()
            assert {tool.name for tool in discovered.tools} == set(CALLS)
            for name, arguments in CALLS.items():
                if not offline_success:
                    # Validate production wiring without sending paid or live requests.
                    arguments = {**arguments, next(iter(arguments)): ""}
                response = await session.call_tool(name, arguments)
                assert not response.isError
                envelope = response.structuredContent
                APIResponse.model_validate(envelope)
                assert envelope["success"] is offline_success
                if not offline_success:
                    assert envelope["error"]["code"] == "INVALID_ARGUMENT"


def test_stdio_four_successful_calls_offline():
    asyncio.run(asyncio.wait_for(exercise(Path(__file__).with_name("mcp_fixture_server.py"), True), 40))


def test_production_stdio_registration_and_validation():
    asyncio.run(asyncio.wait_for(exercise(ROOT / "api" / "mcp" / "mcp_server.py", False), 40))
