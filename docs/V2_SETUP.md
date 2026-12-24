# V2 development setup

V2 development uses the existing Windows Python setup. The current app remains
launchable through the documented V1 launcher while the V2 foundation is not
connected to the product runtime.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe launcher.py
```

Run the V2 contract tests with:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_agent_contracts.py
```

The Freefall source checkout and generated source index live under ignored
`work/research/`; they are research artifacts, not application dependencies.
Use `pytest tests` to avoid collecting the separate Freefall test suite.
