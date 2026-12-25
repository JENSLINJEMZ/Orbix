# ORBits V2 security baseline

## Current policy foundation

`app/safety_policy.py` is a pure decision function. Screen capture requires a
screen permission; Drive input requires both a desktop-control permission and
explicit session consent; file changes, messages, and purchases require a
separate confirmation; shell commands and credential entry are denied. Dry-run
does not execute input, Guide only permits local highlighting, and Background
requires a bound control and individual approval for input.

The Windows task panel checks the process, start time, handle, control ID,
label, kind and rectangle before each operation. Drive checks foreground
and cursor position at both ends of revalidation. Mouse gestures check
window ownership and cursor position during movement and release on interruption.
The helper skips password nodes and never reads edit values. UI metadata
can still disclose sensitive labels. Stop cannot undo an action already sent.

## Storage and MCP

The stdio server opens no network port. Each process sees its own requests.
The user approves sharing in the pet. A client cannot grant itself Drive
permission. Notes and queued data are local plaintext in
`%LOCALAPPDATA%/ORBits/tasks.sqlite3`. Keep secrets out. Inbox rows expire
after one hour and are purged on the next database operation. Notes remain
until edited or deleted. Other processes running as the user can access
this file. The inbox is not a sandbox against local malware.

## Design requirements

- One policy gate shared by UI, voice, and MCP.
- Separate screen, microphone, and desktop-control permission state with clear
  visible status and revocation.
- No password-field reads, hidden persistence, or unrestricted shell by default.
- Confirmation for sending, deleting/modifying important files, purchases, and
  other high-impact actions.
- Emergency stop, cancellation propagation, and release-all behavior.
- Local-only authenticated MCP by default; never expose unauthenticated control.
- Credentials kept out of frontend, logs, source control, and telemetry.
- Simulated-desktop and permission-denial tests before real OS adapters.

The reference project's residual risks and platform-specific limits are
recorded in [the security analysis](research/FREEFALL_SECURITY_ANALYSIS.md).
