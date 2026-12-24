# V2 testing

## Current unit

`tests/test_agent_contracts.py` covers plan/action validation, duplicate IDs,
screen permission, Drive consent, desktop-control permission, confirmation for
high-impact actions, hard-denied action types, and read-only Background mode.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_agent_contracts.py
```

## Repository suite

Run `python -m pytest -q tests` for ORBits tests. Do not use an unrestricted
root-level pytest collection: the isolated Freefall research checkout under
`work/research/freefall` has its own dependencies and tests.

The current ORBits suite has two known failures unrelated to the new V2
contracts: `tests/test_app.py::test_demo_flow` expects a removed `main.DEMO`
attribute, and `test_tool_validation_and_demo` expects HTTP 503 but receives 429
from the current demo rate limiter. All other tests in the latest run passed.
These existing failures need a separate baseline repair.

No real desktop actions are tested or invoked. Before adding an OS adapter,
introduce a simulated desktop and test target staleness, stop/cancel races,
permission failures, and release-on-interrupt behavior.
