# Screen Assistant · Phase 1

A browser-based monitor sharing prototype with a Python relay and Gemini Live. Works on Windows, macOS and Linux with a desktop browser that supports screen capture and AudioWorklet. Browser permission prompts require user interaction.

## Architecture

```text
Browser monitor picker → canvas JPEG (up to 1 fps) ─┐
Microphone → AudioWorklet → 16 kHz mono PCM ──────┼→ WebSocket → FastAPI → Gemini Live
Text question → JSON ────────────────────────────┘                 │
Browser transcript + 24 kHz audio playback ← WebSocket ←──────────┘
```

The browser owns capture and displays a preview. The browser source picker determines which displays are available. If the browser reports a non-monitor surface, the app asks the user to select a monitor. The relay forwards frames and audio to one Gemini session per browser connection. The API key stays in the Python process. Text questions and microphone input share the same Live session. Replies use native audio with output transcription enabled.

## Project structure

```text
screen-assistant/
  app/
    __init__.py
    main.py             FastAPI routes and Gemini relay
    protocol.py         Browser message parsing
  web/
    index.html          Controls and preview
    client.js           Capture, transport and playback
    pcm-worklet.js      Microphone conversion
    style.css           Styling
  tests/
    test_app.py         Demo WebSocket and HTTP tests
    test_protocol.py    Message parsing tests
  .env.example          Local configuration template
  requirements.txt      Python dependencies
```

## Install and run

Use Python 3.11 or newer. Open a terminal in this directory. On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

On macOS or Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open http://localhost:8000 in a desktop browser. Click **Share monitor** and select an entire screen. Demo mode is enabled by default. It acknowledges frames and questions without sending them to Gemini. Enable the microphone separately if desired. Stop sharing to end the connection.

## Connect Gemini

Create an API key in Google AI Studio. Edit `.env` and set `GEMINI_API_KEY` to the key, `DEMO_MODE=false`, and `GEMINI_MODEL` to a Live model available to your account. The example uses `gemini-live-1`. Restart the server after editing `.env`.

Share a monitor, wait for the connected status, then ask a question in the text box or enable the microphone and speak. Voice replies and their transcriptions appear when the model responds. Screen frames and microphone audio are sent to Google while enabled. Avoid sharing sensitive content. API usage may incur charges.

## Test

Run from the project directory after installing dependencies.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

On macOS or Linux use `.venv/bin/python -m pytest -q`.

For a manual demo test, verify the preview appears, the status reports demo mode, a typed question receives a demo acknowledgement, and stopping sharing closes the preview. For a live test, configure the key and model, share a screen with readable text, and ask the assistant to describe it. Test a second question and microphone input, then stop sharing.

## Transport

Browser-to-server binary messages begin with one byte. Type `1` is JPEG data and type `2` is little-endian signed 16-bit mono PCM at 16 kHz. Text messages are JSON with `type: "text"` and a `text` string. Server messages are JSON events including `ready`, `transcript`, `user_transcript`, `audio`, `interrupted`, `turn_complete`, `status` and `error`. Audio events contain base64 PCM at 24 kHz. The client skips frames when its socket buffer is busy.

## Phase 1 boundaries

This is a local prototype. It does not include multi-user accounts, deployment infrastructure, persistent conversation history or automatic reconnection. A dropped connection requires sharing again. Screen resolution is reduced to at most 1280 pixels on the longest edge. Gemini session duration and model availability depend on the service. Browser and OS capture permissions may vary.

## References

- [Gemini Live SDK guide](https://ai.google.dev/gemini-api/docs/live-api/get-started-sdk)
- [Gemini Live capabilities](https://ai.google.dev/gemini-api/docs/live-api/capabilities)
