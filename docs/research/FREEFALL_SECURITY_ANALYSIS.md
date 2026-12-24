# Freefall security analysis

## Observed controls in source and project security notes

- **Consent and mode:** session validation in `server/session.py` requires explicit consent for Drive. CLI defaults to dry-run; Guide never emits input. Windows/Linux disclose hosted providers before the first shared frame according to README/SECURITY.md.
- **One gate:** parsed commands pass `SafetyGate` before execution. It combines deny rules, unconditional confirmation categories, risk decisions with a local fallback, and floors for sensitive target labels. A low-risk model score cannot override hard rules.
- **Stop and cleanup:** `safety/killswitch.py`, client input monitors, interruption handling, and `release_all`/held-state synchronization stop actions and release held keys/buttons on interruption or failure. User pointer/keyboard activity can pause takeover-sensitive flows.
- **Credentials and sensitive fields:** `SECURITY.md` says keys are sourced from environment/keychain rather than config values or logs; typed text is scrubbed from task notes/logs. Secure fields fail closed. macOS frame masking is more comprehensive; Windows/Linux hide recognized password-manager windows in supported clients, but browser vaults, unreported custom controls, and Linux Wayland are explicit gaps/best-effort limits.
- **Privacy:** local binding, private target capture, frame holds, app exclusions, provider disclosure and local STT options reduce exposure. Hosted screen/audio still goes to configured providers when enabled.
- **MCP:** local by default, tool scope shares session authorization, and remote HTTP is restricted to loopback in the inspected builder. Drive consent is still required through the app.
- **Input targeting:** stale focus reports are rejected; background pointer/keyboard commands can be refused when target ownership or unobstructedness cannot be established.

## Residual risks and limits

- Automated safety rules and accessibility semantics cannot cover every application/widget, every language or every custom control. Model/decider output remains untrusted and should not be the sole authorization source.
- Privacy masking depends on platform accessibility and OS reporting; source documentation itself identifies unsupported cases. A “password field” check is not a universal DLP boundary.
- Background input and screen-capture permissions differ by OS/window manager. The source tree contains distinct adapters; a cross-platform claim is not equivalent to equivalent guarantees.
- Provider configuration and routing increase egress surface. A local model still needs endpoint validation, redirect/proxy handling and explicit disclosure.
- Public repo source inspection does not prove shipped binaries behave identically, and this review did not execute Freefall.

## V2 requirements derived for ORBits

1. Start with read-only observation/dry-run. Do not introduce input injection in the same change as provider or UI work.
2. One typed action schema and a single authorization path for UI, voice, MCP and model calls.
3. Explicit per-session screen, mic and desktop-control consent, with active status visible and an emergency stop.
4. Fail closed on stale screenshots/focus, unknown targets, permission failures, or uncertain secure fields; never silently switch to a more invasive route.
5. Require user confirmation for sending, deleting, purchases, payments and credential submission; do not read password values.
6. Keep API secrets out of frontend, logs, commits and exported diagnostics; prefer Windows Credential Manager/DPAPI for Windows.
7. Store task history separately from long-term preferences, scrub typed sensitive values, and let users inspect/delete persisted data.
8. Use loopback/authenticated MCP; no public unauthenticated desktop-control endpoint or unrestricted shell tool.
9. Test with fakes/simulated windows, never destructive tests against the user’s actual desktop.
