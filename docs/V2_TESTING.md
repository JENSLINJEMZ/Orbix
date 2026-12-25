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

The window tests use synthetic controls and exercise the Windows helper,
target changes, cancellation, pointer takeover and permission denials.
No real desktop actions or live model calls are required.

Install requirements-mcp.txt to include the stdio round trip. The pointer
suite uses a fake input driver. OCR reads a generated image. Run the packaged
EXE with `--check-agent` to exercise imports, a synthetic plan and OCR without
starting the tray or accessing the desktop. Check the exit code for success.
