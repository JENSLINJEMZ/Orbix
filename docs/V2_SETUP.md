# V2 development setup

V2 uses the existing Windows Python setup and Windows PowerShell with UI Automation.
Keep your existing .env if already configured.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe launcher.py
```

Open the pet menu and choose **Desktop tasks**. Choose a mode and optionally
enable Gemini before selecting **Allow window scan**. Switch to the target
within four seconds. The scan examines up to 600 accessibility nodes.
Use the numbered list to enter one step per line. A number activates a button.
A number followed by a space and text replaces the entire edit field.
With Gemini enabled, enter a goal in your language or reuse the last pet
request. Planning sends the goal and control labels to Gemini.

Choose **Plan**. Dry Run previews all steps. Guide shows a temporary marker.
Background requests an accessibility action without switching focus.
Drive gives you four seconds to return to the target after each approval.
Applications can change focus in response to their own actions. Check each
result before continuing. Escape or **Stop & clear** cancels pending steps.

For a Background plan with multiple steps, choose **Review sequence**.
Check each action and start the run. The assistant validates each target again
and waits for its acknowledgement before continuing. Pause clears unused
approvals. A button may change the app even if its acknowledgement times out.

**Add window** includes another application in the same numbered plan.
Select **Read last window locally** for Windows OCR on that window only.
OCR text appears in the panel. Review any text you paste into a cloud request.
Password nodes, mixed-process trees and truncated scans disable OCR. Custom
controls may omit accessibility information, so avoid private windows.

In Drive, use `move 1`, `click 1`, `right 1`, `double 1`, `up 1`, `down 1`
or `drag 1 2` with numbered buttons. Drag stays within one window. Each
gesture requires approval. Return to the named window and leave the mouse
still during revalidation. Edit fields continue to use accessibility APIs.

Run the V2 contract tests with:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_agent_contracts.py
```

The Freefall source checkout and generated source index live under ignored
`work/research/`; they are research artifacts, not application dependencies.
Use `pytest tests` to avoid collecting the separate Freefall test suite.
