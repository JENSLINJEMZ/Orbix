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

**Dictate** uses Gemini Live to append speech to your instruction. End
dictation and edit the transcript before choosing **Plan**. Enable Gemini
planning before the scan to plan from natural language. **Revise** discards
prior approvals, refreshes selected windows and keeps the natural-language
goal. Local numeric commands are cleared because indices may have changed.

## Memory and MCP

In **Desktop tasks → Memory**, save or edit notes and use **Insert into instruction**
to reuse them. Inserted text goes to Gemini when cloud planning is selected.
Use **Delete saved memory** to remove the local note. Already inserted copies
remain in the editor until cleared.

Install the companion server from the source checkout with
`.\.venv\Scripts\python.exe -m pip install -r requirements-mcp.txt`.
For a stdio MCP client, replace the example paths with your project directory.

```json
{
  "mcpServers": {
    "orbits": {
      "command": "C:/projects/Orbix/.venv/Scripts/python.exe",
      "args": ["-m", "app.mcp_server"],
      "cwd": "C:/projects/Orbix"
    }
  }
}
```

Run the pet under the same Windows account. Choose the desired mode and
scan the intended window. For OCR, read it locally first. Open **MCP inbox**
to review the oldest request. Approving an instruction loads it into the
editor. Choose **Plan** and review each operation. A request ID lets the
same MCP session poll for results. Pause withdraws the request and resume
queues it for fresh review. Observation tools return reviewed OCR text,
selected app name or a flat list of controls. No screenshots are returned.

Run the V2 contract tests with:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_agent_contracts.py
```

The Freefall source checkout and generated source index live under ignored
`work/research/`; they are research artifacts, not application dependencies.
Use `pytest tests` to avoid collecting the separate Freefall test suite.
