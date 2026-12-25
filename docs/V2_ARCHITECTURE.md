# ORBits V2 architecture

## Direction

Keep the existing Gemini Live relay, desktop pet, tray, dashboard, and tool
routes as the V1-compatible shell. Add agent behavior behind internal service
boundaries instead of replacing those paths.

```text
Chat / voice / MCP
        |
     Task API ---- Task store / redacted event log
        |
 Planner -> typed plan -> authorization policy -> platform adapter
        ^                                      |
        +--- Observation (screen / window / OCR / accessibility) <--- OS
```

Provider adapters should be separate from planning, decisions, vision, and
speech roles. UI, voice, and MCP must call the same task and authorization
services. Desktop adapters must not be reachable directly from model output.

## Current V2 foundation

- `app/agent_contracts.py` defines execution modes, task states, typed action
  requests, plan steps, and plan bounds.
- `app/safety_policy.py` provides a pure authorization decision function. It
  gates the pet task panel and Windows bridge. V1 routes remain separate.
- Freefall findings and evidence scope are documented under `docs/research/`.

## Current ORBits boundary

`launcher.py` owns local settings/tray startup; `app/main.py` relays Gemini Live
and tool calls; `app/assistant_tools.py` and `app/web_research.py` implement
tools; `app/screen_context.py` provides shared screen context; and
`app/desktop_pet.py` / `app/pet_client.py` implement the pet interaction.
V2 must preserve these APIs while the task, provider, observation, and control
services are introduced incrementally.

## Not implemented

The pet opens `task_window.py`. Local steps or Gemini proposals in
`window_agent.py` bind to one UI Automation snapshot. A Windows PowerShell
helper receives data over stdin and waits for a final go-ahead before invoking
a pattern. No model text is evaluated as code. Drive rechecks UI Automation
targets before moving the Windows pointer. Local OCR uses Windows Runtime.
The separate MCP process exchanges requests with the pet through SQLite.
The desktop adapters are Windows-specific.

See [the Freefall analysis](research/FREEFALL_ARCHITECTURE.md) and
[the implementation plan](research/V2_IMPLEMENTATION_PLAN.md).
