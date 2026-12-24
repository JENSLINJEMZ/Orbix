# Freefall execution flow

## Task-to-action path

1. **Start and select mode** — CLI or native app builds session configuration. `server/session.py` validates mode, available providers, target/capture configuration and Drive consent. `dry-run` is always available; Drive cannot start without explicit app consent.
2. **Observe** — platform capture produces timestamped frames and client state. Python capture can change-gate, downscale, JPEG encode and retain a bounded frame ring. Client messages include screen/frame state and, where enabled, audio/transcripts/accessibility/focus reports.
3. **Interpret and plan** — session routes text or voice to the Brain. The planner selects recent frame/context, sends it to a provider, and streams its constrained command grammar. Voice components can produce partial/final transcripts and an intent decision before the utterance fully ends.
4. **Parse incrementally** — `commands.LineParser` emits complete command lines as the provider streams. The protocol has explicit verbs and bounded arguments; model output is not passed as an arbitrary shell command.
5. **Gate each action** — `server/dispatch.py` assigns action IDs/targets. `safety/gate.py` applies hard denials, unconditional confirmations, risk decisions and target-name floors. `brain/loop.py` manages focus freshness, stale frames, app target, held keys, mode restrictions and stop conditions.
6. **Execute and acknowledge** — `act/executor.py` maps command objects to planned OS events. `WireSink` sends only permitted commands to the native client; the client performs platform input and returns result/state/held-input status.
7. **Verify and continue** — the brain waits for app response/fresh frames, determines whether the objective is complete, then replans or reports. Refusals, cancellations, stale frames and repeated no-progress turns terminate or recover instead of blindly continuing.

## Modes

- **Dry-run:** generate and gate plans but inject no real input.
- **Background:** target app is interacted with while normal user focus/pointer remain undisturbed where the OS supports it; specific actions can be refused if the client cannot guarantee target isolation.
- **Drive:** real system input; explicit app consent; user input can interrupt, and cancellation releases held inputs.
- **Guide:** explain/point/draw, and refuse action verbs.

All modes flow through shared parsing and safety rules. The exact background/guide affordances are platform-dependent.

## Voice path

Audio sources and VAD segment utterances; STT backends yield partial/final text. A bounded decider asks whether speech addresses the agent and whether the request is complete. The task callback starts the planner on an accepted intent. Speech output can be local or provider-backed; talk/escape and user input interrupt according to the active client/mode.

## MCP path

MCP tool calls in `mcp/__init__.py` use a local bridge to the app’s session. Observe returns state/image; run returns a task ID; status/list provide task outcomes; act/point/decide/set-mode/stop call session methods. Tool docs require polling opaque task IDs and Drive consent. MCP does not get a separate unrestricted executor.

## ORBits comparison

ORBits currently uses a simpler live WebSocket: browser/pet client sends `text`, `audio`, `video`, and end messages; `app/main.py` relays to Gemini Live and streams audio/transcript/tool events back. A Gemini Live tool call can dispatch image generation, web research, or site/document reading. `screen_context.py` resolves ambiguous user requests from a recent shared frame. There is no command parser, multi-step desktop action loop, task-state API, or generalized native input executor in the inspected ORBits source.
