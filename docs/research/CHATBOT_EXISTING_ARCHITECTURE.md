# Existing ORBits architecture

## Repository snapshot

The analysis is against the current `v2` branch at starting commit `ba6fb5a` (the latest V1 change before V2 research). ORBits is a Windows-first Python desktop app with a browser dashboard and floating pet. It is not yet a general computer-control agent.

## Components

- **Launcher/tray:** root `launcher.py` loads local settings, claims a single-instance tray, starts a loopback Uvicorn/FastAPI server and manages the pet/settings. `app/pet_control.py` starts/stops the separate pet process.
- **Server and live AI:** `app/main.py` exposes health and `/ws`. It connects to Gemini Live, relays text/audio/screen frames, and dispatches Gemini tool calls. The system instruction directs web/docs/site questions to tools and answers in the user’s language.
- **Browser UI:** `web/index.html`, `web/client.js`, `web/tools.js`, and `web/settings.js` implement chat, microphone, `getDisplayMedia`, tool requests, settings, transcripts, captions, and audio playback.
- **Native companion:** `app/desktop_pet.py` is a Tkinter floating pet/composer/caption UI. `app/pet_client.py` sends text and opt-in mic/screen snapshots via WebSocket. `app/audio_playback.py` buffers Gemini PCM. `app/pet_assets.py`, `pet_art.py`, `pet_animation.py`, and `pet_preferences.py` handle pets and local selection.
- **Assistant tools:** `app/assistant_tools.py` defines/dispatches image, web research and website tools. `app/web_research.py` does web search, page reading, documentation discovery and summaries. `app/screen_context.py` uses a recent shared frame to ground ambiguous requests.
- **Settings and storage:** `app/api_settings.py` and local app data store the Gemini key/settings; pet selection/preferences are local files. No SQLite task manager, persistent conversation memory, MCP server, or general action-history store was found.
- **Tests:** existing `tests/` cover API settings, app/tool flows, protocol, screen context, live errors, audio buffer, pet assets/animation/selection and other V1 features. The inspected project has no desktop input simulation suite because it lacks a general computer-control engine.

## Existing request flow

Browser/native client -> WebSocket `/ws` -> Gemini Live session (`app/main.py`) -> `relay_input` for text/audio/video and `relay_output` for audio/transcription/tool events -> optional tool handling in `assistant_tools.py`/`web_research.py` or `screen_context.py` -> visible transcript/caption/audio playback. The separate HTTP tools API also streams progress/results. This supports conversational multimodal interaction but not a plan of OS actions.

## Dependencies and current limits

`requirements.txt` includes FastAPI/Uvicorn, `google-genai`, HTTPX, websockets, sounddevice, Pillow, MSS, pystray and dotenv. Packaging uses PyInstaller. Provider integrations are directly coupled to Gemini SDK/types; there is no provider protocol/registry. Screen sharing is explicit, but continuous frame timing/monitor selection paths differ between browser sharing and the native pet. Native mouse use only moves/resizes the pet; it does not inject actions into other applications.

## Preservation requirements

Keep the current text/voice/chat UX, image/research/site tools, Shiro defaults, tray/settings, and single-project pet process. Implement agent capabilities behind services/adapters and feature/mode boundaries so V1 behavior remains usable even when desktop control or a non-Gemini provider is unavailable.
