# V2 testing

## Current unit

`tests/test_agent_contracts.py` covers plan/action validation, duplicate IDs,
screen permission, Drive consent, desktop-control permission, confirmation for
high-impact actions, hard-denied action types, and read-only Background mode.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_agent_contracts.py
```

## Repository suite

Root pytest discovery targets `tests/` to exclude research checkouts.
Demo tests remove any inherited Gemini key because a configured key selects live mode.

No real desktop actions are tested or invoked. Before adding an OS adapter,
introduce a simulated desktop and test target staleness, stop/cancel races,
permission failures, and release-on-interrupt behavior.
