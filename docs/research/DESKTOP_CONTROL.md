# Desktop control evidence

The [Skydive announcement](https://community.openai.com/t/meet-skydive-use-your-computer-at-the-speed-of-thought/1431315) describes macOS voice and text steering, visual guidance, mouse takeover and double Escape. This is a behavioral reference only. No packaged macOS target was supplied. Its planner, transport, model, safety logic and latency have not been independently established.

## Freefall source at 75d63e7

| Question | Evidence | ORBits decision |
| --- | --- | --- |
| Who grants Drive? | clients/core/src/runner.rs around lines 72–87 rejects headless Drive and requires a bound app for Background. The test dry_run_is_the_default_and_drive_is_refused records that distinction. | Default to preview. Only a local user can grant control. |
| What happens after a delay? | src/freefall/server/dispatch.py checks stale at dispatch and records refusals separately around lines 557–584. | Re-resolve the named control after approval. Never redirect an old click to a new target. |
| Can a cancelled approval resume? | tests/test_stop_before_send.py covers cancellation during recheck and a late yes. tests/test_secure_field_retry.py covers stale confirmations and fresh command IDs. | Discard pending work on stop. Exclude password fields entirely. |
| How is input scoped? | clients/windows/src/win/input.rs uses WindowFromPoint and foreground checks. keys.rs handles short SendInput writes, held modifiers and Unicode pacing. | Prefer a specific accessibility element and a single pattern invocation. Avoid holding physical keys or typing into the ambient focus. |

These are source observations and test expectations. The reference suite and real Windows input were not exercised. A successful automation call alone cannot prove that an application saved, sent or otherwise completed a task. Never automatically replay an ambiguous result.
