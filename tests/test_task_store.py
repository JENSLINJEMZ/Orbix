import asyncio
import sys

import pytest
from app import task_store as store


def test_memory_and_inbox(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "data_directory", lambda: tmp_path)
    store.notes("Prefer தமிழ்")
    assert store.notes() == "Prefer தமிழ்"
    with pytest.raises(ValueError):
        store.notes("x"*3001)
    key = store.submit("A","action","test","drive")
    assert store.pending()["id"] == key
    assert store.status("B", key) == []
    assert not store.update(key, ("pending",),"review",owner="B")
    assert store.update(key, ("pending",),"review")
    assert store.active(key)
    assert store.update(key, ("review",),"cancelled")
    assert not store.update(key, ("review",),"acknowledged")
    assert not store.active(key)
    assert store.notes("") == ""
    assert store.notes() == ""


def test_stdio_roundtrip(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    async def session():
        params = StdioServerParameters(command=sys.executable, args=["-m","app.mcp_server"],
                                       env={"LOCALAPPDATA":str(tmp_path)})
        async with stdio_client(params) as pipes, ClientSession(*pipes) as client:
            await client.initialize()
            assert len((await client.list_tools()).tools) == 12
            for tool in ("observe_screen", "get_active_window", "get_accessibility_tree"):
                requested = await client.call_tool(tool, {})
                request_id = requested.content[0].text
                assert store.pending()["id"] == request_id
                result = await client.call_tool("get_task_status", {"task_id":request_id})
                assert result.structuredContent["result"] is None
                assert store.update(request_id, ("pending",), "shared", "synthetic")
                result = await client.call_tool("get_task_status", {"task_id":request_id})
                assert result.structuredContent["result"] == "synthetic"
            response = await client.call_tool("run_task", {"instruction":"test"})
            key = response.content[0].text
            assert store.pending()["id"] == key
            for tool,state in [("pause_task","paused"),("resume_task","pending"),("stop_task","cancelled")]:
                await client.call_tool(tool, {"task_id":key})
                result = await client.call_tool("get_task_status", {"task_id":key})
                assert result.structuredContent and result.structuredContent["state"] == state, result.content

    asyncio.run(session())
