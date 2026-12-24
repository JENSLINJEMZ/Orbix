# Freefall architecture research

## Scope and evidence

- Reference: `https://github.com/walidboulanouar/freefall.git`
- Inspected snapshot: version `0.3.1`, commit `75d63e7e1f99df2296146b94af78bedbc91690fe`, cloned under `work/research/freefall`.
- The project declares the MIT license in `work/research/freefall/LICENSE`.
- The repository index at `work/research/source-index.jsonl` records paths, SHA-256, Python AST symbols/imports, Rust/Swift declarations, and documentation headings for both source trees. It covers 777 relevant source/config/documentation files.
- Findings below come from README, security notes, manifests, and focused source inspection of the planner, session/server, provider registry, capture, safety, task store, MCP, and platform-client paths. This is source evidence, not runtime verification. Not every test or source file was read line by line; OS action semantics and platform support remain subject to the listed platform tests and runtime permissions.

## What Freefall implements

Freefall is a cross-platform, local-first desktop agent. The product is split into a Python “brain” that plans and gates actions and native clients that capture displays, read UI accessibility state, and send input. Its README describes four execution modes: dry-run, background, drive, and guide. The command-line interface defaults to dry-run; drive requires explicit app consent.

### Main layers

1. **Brain and command model (`src/freefall/brain`, `commands.py`)**
   - `brain/loop.py` runs repeated screen-observe, plan, validate, execute, and replan turns.
   - Providers stream a constrained line-oriented command language. `LineParser` accepts complete lines incrementally, so dispatch can begin while the model continues generating.
   - `brain/prompt.py` builds per-turn context and OS-specific instructions. `decide/` provides bounded decisions such as addressed-to-agent, task-complete, risk, and stale-plan checks.
2. **Server and session (`src/freefall/server`)**
   - `server/__init__.py` hosts a local WebSocket hub and session routing.
   - `server/session.py` owns session state, mode/consent, task store, frame/audio input, client state, and the Brain instance.
   - `server/dispatch.py` streams/serializes commands, asks the SafetyGate, and dispatches only authorized commands to the connected client. It tracks command IDs and feedback/refusals.
3. **Native clients (`clients/`)**
   - Shared Rust protocol and runner/core in `clients/protocol` and `clients/core`.
   - Native Windows client in `clients/windows` with monitor capture, UI Automation, input, and background-target handling.
   - Linux client in `clients/linux` with X11/portal/pipewire capture paths, AT-SPI accessibility, and platform input adapters.
   - macOS menu-bar app and client in `app/Sources`, written in Swift, backed by the Python brain. App/core tests live in `app/Tests`.
4. **Provider, speech, and decision adapters**
   - Provider contract and registry: `providers/base.py` and `providers/__init__.py`.
   - Separate adapters include OpenAI Responses/Realtime, Anthropic, Gemini, Gemini Live/computer-use, OpenRouter, DeepSeek, Vercel, OpenAI-compatible servers, Ollama/LM Studio/vLLM aliases, ChatGPT/Codex, and fake providers.
   - `audio/` separates VAD, utterance segmentation, STT, local speech, and voice-intent decisions. `decide/` selects structured remote or local heuristics for small bounded questions.
5. **MCP and task data**
   - `mcp/__init__.py` exposes observe, run/status/list tasks, act, point, decide, stop, and mode selection. These bridge back into the same session and safety layer.
   - `tasks/__init__.py` stores tasks, notes, and history in SQLite; `tasks/routines.py` handles validated reusable routines.

## Important execution path

`clients/*` or the Swift app captures screen/audio and sends protocol messages to the local brain. `server/session.py` accepts session state and frames, creates a `Brain`, and feeds voice or text intent into it. `brain/loop.py` selects a recent frame, builds context, streams the selected provider, and parses command lines. `server/dispatch.py` receives each parsed command, runs focus/target/risk and policy checks through `SafetyGate`, then `act/executor.py` and the client adapter convert permitted commands to OS events. The client returns acknowledgments, current app/focus, held-key state, accessibility tables, and newer frames. The loop uses the fresh result to verify progress or replan. MCP calls use the same session bridge rather than bypassing dispatch.

## Capture, voice, providers, and performance

- Python `capture/capturer.py` captures a selected `DisplayGeometry`, defaults to up to 4 FPS, downsizes to a maximum 1280-pixel edge, JPEG-encodes, and keeps changed frames plus a heartbeat in `capture/ring.py`. `capture/gate.py` provides change detection. Native clients also own capture paths appropriate to each OS.
- README documents changed-frame capture, timestamped frames, screen-hold safeguards, optional speech, local Whisper paths, streaming STT/partial intent, and opt-in full-duplex live voice. Exact behavior varies by platform/mode; the Python and native capture paths are not interchangeable.
- Providers share a streaming contract, with HTTP/SSE and WebSocket implementations where needed. Provider selection is configured as `vendor:model`; decision, vision, speech, and planner roles can use distinct providers in configuration.
- `clock.py`, `telemetry.py`, `bench_speed.py`, `bench_live.py`, and `BENCHMARKS.md` record observation, transport, inference, dispatch, app response, and feedback times. The project reports measured benchmarks; this review did not rerun them.

## Dependencies and platform boundaries

Python dependencies are declared in `pyproject.toml`: HTTPX, Pydantic/settings, WebSockets, MCP SDK, and supporting libraries; optional voice/local-STT extras are separated. macOS uses PyObjC and ScreenCaptureKit/Quartz frameworks. Windows/Linux native clients use a Cargo workspace with a shared core/protocol and platform-specific crates. Swift sources are macOS-specific. This is not a single cross-platform UI or one generic input library.

## Adaptation for ORBits

- Reuse the **architecture ideas**, not the source tree: typed action protocol, streaming command parser, a planner/decision split, task IDs and progress events, per-mode policy, client acknowledgments, and measured latency stages.
- Keep ORBits’ current Gemini Live interaction and pet/web UI as the first client experience. Add an internal service boundary around provider, planner, task, observation, and safety roles before introducing any input-injection adapter.
- Build dry-run and guide first. Add a native Windows adapter behind an opt-in permission and emergency stop only after command semantics, stale-screen handling, release-on-cancel, and tests are in place.
- Do not assume Freefall’s accessibility, background-input, password masking, permissions, or OS-specific behavior transfers to ORBits. Each capability requires its own OS implementation and evidence.
