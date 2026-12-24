# Chatbot V2 implementation plan

## Starting facts

- V2 branch is local and based on `ba6fb5a`; current worktree also contains unrelated pre-existing untracked `dist-*` build folders, which must remain untouched.
- ORBits already supplies Gemini Live text/voice, opt-in screen sharing, screen-aware research/site/image tools, settings, tray and pet UI.
- Freefall’s strongest adaptable patterns are a typed streaming action grammar, separation of planner and bounded decisions, session/task lifecycle, shared per-action safety gate, client acknowledgment/fresh-frame replanning, provider registry, and measured timing.
- RAG Anything is not installed. A stdlib indexing fallback was built at `work/research/index_repos.py`; it indexes Python AST imports/symbols, Rust/Swift declarations, config files, and Markdown headings. Searchable output is `work/research/source-index.jsonl`. The external repository remains separate under `work/research/freefall`.

## Dependency-aware phases

### P0 — research and baseline (completed as a source review)
- Preserved baseline commit and local `v2` branch; checked the configured `origin`.
- Indexed source and documentation for ORBits and Freefall, then focused source review on core planning, safety, session, provider, capture, task, MCP, and platform paths.
- Published the six requested research documents in `docs/research/`.
- Evidence limit: this was not a line-by-line audit of every file or a runtime/platform test. Native API behavior, benchmark claims, provider edge cases, and platform-specific permission behavior still require focused review and tests before implementation.

### P1 — stable service boundaries and schema
- Introduce V2 modules for typed task/action/mode/settings interfaces without changing V1 routes.
- Add fake implementations and contract tests; route existing Gemini chat through the same task event model only where compatible.
- Keep no system input execution at this phase.

### P2 — task lifecycle and deterministic decision layer
- Add persistent task state and cancellation/resume/status APIs with migration-safe storage.
- Start with local deterministic intent/mode/risk decisions. Model-selected plans are validated structured records, never shell strings.
- Add tests for state transitions, cancellation races, restart recovery and data deletion.

### P3 — provider abstraction
- Define planner, decision, vision, STT and TTS provider protocols; implement Gemini adapters first and preserve existing Gemini Live path.
- Add provider health/timeouts/streaming/fallback and Windows credential-store support before other vendors.
- Add Anthropic, DeepSeek, NVIDIA and Ollama adapters only as separate, tested units; do not promise API feature parity.

### P4 — observation and privacy
- Build monitor/window capture adapters, changed-frame detection, bounded timestamps/ring, accessibility read-only interface and OCR fallback.
- Implement private/excluded windows and conservative secure-field handling; require explicit sharing/consent and visible status.
- Test with fake frames and simulated multi-monitor geometry.

### P5 — modes and safety gate
- Implement dry-run and guide using typed actions. Verify plans and targets without injecting input.
- Design one gate covering policy, permissions, app identity, target freshness, confirmations and cancellation for UI/voice/MCP.
- Add emergency stop, input release guarantees and audit events. Drive remains disabled unless app consent is valid.

### P6 — Windows control adapter
- Implement only after P4/P5: mouse, keyboard and window control via native adapter, initially in a simulated desktop suite.
- Support explicit target selection, user takeover, stale-state refusal and operation-specific confirmation. Never expose unrestricted command execution.
- Add background mode only for API calls where target isolation can be proven; otherwise refuse.

### P7 — MCP and task UI
- Add loopback/authenticated MCP over the stable task API. Expose observe/status/stop/run/decide and only gated actions.
- UI shows active mode, consent, what is observed, planned/current/completed steps, approvals, errors and emergency stop.

### P8 — performance, release and platform expansion
- Instrument six timing stages and measure baseline before optimizations. Add CI fakes, security checks and packaged smoke tests.
- Keep macOS/Linux as separate future adapters with OS-specific consent/capture/input/security suites; do not claim platform support based solely on shared Python code.

## Proposed architecture

`UI / voice / MCP -> Task API -> Planner -> typed Plan -> Policy + Safety Gate -> Platform Adapter -> OS` with read-only `Observation Service -> frame/accessibility/OCR context -> Planner/Verifier`. Provider registry is separate for planning, decisions, vision and speech. Task persistence records state and redacted events; user preferences/memory stay separate. Every action returns an acknowledgment or explicit refusal that is fed back before replanning.

## Commit and push gate

One logical feature per change. Before each commit: inspect diff, run relevant tests, scan for secrets, run build/smoke where applicable, then commit a descriptive message and push to `origin/v2`; never push untested or force-push. The V1 baseline remains untouched. A release is deferred until the V2 PR is reviewed and accepted by the user.

## First implementation unit

- Added `app/agent_contracts.py` and `app/safety_policy.py` without wiring them
  into V1 routes. This makes plan requests typed and gives future adapters one
  conservative policy boundary.
- Added `tests/test_agent_contracts.py`; the focused suite passes. The existing
  ORBits suite still has two unrelated failures documented in `docs/V2_TESTING.md`.
