# ORBits V2 roadmap

1. **Contracts and policy (started):** typed plans, mode vocabulary, pure
   authorization decisions, unit tests.
2. **Task lifecycle:** in-memory task manager first; then migration-safe
   persistence, cancellation, progress events, and history controls.
3. **Planner and decisions:** structured plans, bounded local checks, fake
   providers, verification and recovery. No model-generated shell commands.
4. **Observation:** permissioned capture, multi-monitor geometry, change
   detection, window metadata, then OCR/accessibility behind platform APIs.
5. **Safety and modes:** unify authorization for chat, voice, MCP, and UI;
   implement dry-run and guide before any input adapter.
6. **Desktop adapters:** Windows first after simulation and safety coverage;
   then separate macOS/Linux adapters and their OS-specific permission tests.
7. **Providers and speech:** preserve Gemini Live; define role-specific
   interfaces before adding optional provider adapters.
8. **MCP, UI, and measurement:** local authenticated MCP, task timeline and
   stop control, six-stage timing, benchmarks, packaging and release checks.

Each item is a separate tested unit on `v2`. Cross-platform support and
full desktop control are not current features.
