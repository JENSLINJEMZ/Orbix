# V2 changelog

## Unreleased

- Added task dictation, refresh and revision with consent reset, and refusal
  to start physical input while a mouse button is held.

- Added editable local memory, a separate stdio MCP server with 12 tools,
  a review inbox and a headless packaged agent check.

- Added multi-window planning, physical Drive gestures and local Windows OCR.

- Added immutable typed contracts for execution modes, task status, action
  requests, plan steps, and bounded plans.
- Added a side-effect-free authorization policy for screen observation, guide,
  background, and drive requests. Drive requires explicit consent and a
  desktop-control permission; high-impact actions require confirmation.
- Added unit tests for validation and policy decisions.
- Added Freefall and ORBits architecture, execution-flow, feature-matrix,
  security, and implementation research documents under `docs/research/`.

- Added Desktop tasks to the Windows pet with local and optional Gemini plans,
  per-step approvals, pause, resume, Escape cancellation and stale target checks.
- Background sequences can run automatically after individual review. Pausing
  revokes unused approvals. Failed or uncertain operations stop the sequence.
