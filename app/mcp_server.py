"""Run with python -m app.mcp_server. Only the local pet can grant access."""
from uuid import uuid4
from typing import Any

from mcp.server.fastmcp import FastMCP

from . import task_store as store
from .agent_contracts import ExecutionMode

server = FastMCP("ORBits")
owner = uuid4().hex
mode = ExecutionMode.DRY_RUN


@server.tool()
def set_execution_mode(value: ExecutionMode) -> str:
    """Suggest a mode for future requests. The user chooses the actual mode."""
    global mode
    mode = value
    return mode.value


@server.tool()
def run_task(instruction: str) -> str:
    """Queue a task for local review. Poll get_task_status with the returned ID."""
    return store.submit(owner, "task", instruction, mode.value)


@server.tool()
def execute_action(instruction: str) -> str:
    """Request one reviewed step. Local approval is mandatory."""
    return store.submit(owner, "action", instruction, mode.value)


@server.tool()
def get_task_status(task_id: str) -> dict[str, Any]:
    """Return only this session's request state and approved result."""
    rows = store.status(owner, task_id)
    return rows[0] if rows else {"state":"unknown"}


@server.tool()
def list_tasks() -> list[dict]:
    """List this session's requests."""
    return store.status(owner)


@server.tool()
def pause_task(task_id: str) -> bool:
    """Withdraw a pending or reviewed request. Resume requires fresh review."""
    return store.update(task_id, ("pending","review"), "paused", owner=owner)


@server.tool()
def resume_task(task_id: str) -> bool:
    """Return a paused request to the local review queue."""
    return store.update(task_id, ("paused",), "pending", owner=owner)


@server.tool()
def stop_task(task_id: str) -> bool:
    """Cancel remaining work."""
    return store.update(task_id, ("paused","pending","review"), "cancelled", owner=owner)


@server.tool()
def observe_screen() -> str:
    """Request user-reviewed local OCR of the chosen window. Returns a request ID."""
    return store.submit(owner, "ocr", "Share selected window text", "dry_run")


@server.tool()
def get_active_window() -> str:
    """Ask the user to share the name of the app active at selection time."""
    return store.submit(owner, "app", "Share selected app name", "dry_run")


@server.tool()
def get_accessibility_tree() -> str:
    """Request a user-reviewed list of accessible controls in selected windows."""
    return store.submit(owner, "controls", "Share selected controls", "dry_run")


@server.tool()
def ask_decision(question: str) -> str:
    """Ask a yes/no question in the pet. Answers never authorize desktop actions."""
    return store.submit(owner, "decision", question, "dry_run")


if __name__ == "__main__":
    server.run(transport="stdio")
