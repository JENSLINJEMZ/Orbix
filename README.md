# ORBits

A local screen-sharing and voice assistant powered by Gemini Live. Includes a floating desktop companion, a browser dashboard, text chat, screen capture, and assistant tools.

## Windows quick start

1. Download **ORBits.exe** from the repository's Releases page or the `releases` folder.
2. Double-click it. The server starts in the background with a notification-area icon.
3. ORBits opens with the Shiro desktop pet visible. Open Windows **Show hidden icons** if needed. Right-click the ORBits icon and choose **Settings → General → Gemini API** to add or update your key.
4. Choose **Show desktop pet** or **Open dashboard** from the tray menu. Screen sharing starts only when you choose a monitor.
5. Choose **Quit** from the tray menu to exit.

The executable runs without a separate Python installation. The first launch uses demo mode until Gemini settings are configured. Your key stays in the local configuration file under `%LOCALAPPDATA%\ORBits\.env`, or in an existing `.env` beside the executable. Existing ScreenAssistant configuration is also recognized. Keep this file private. Screen frames and microphone audio are sent to Google while enabled. API usage may incur charges.

## Source and development

Use Python 3.11 or newer on Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe launcher.py
```

Edit `.env` locally or choose **Settings → General → Gemini API** from the desktop pet or dashboard. Enter or update the key there. The key is saved locally and used by new Gemini connections. Set `DEMO_MODE=false` and provide `GEMINI_MODEL` for live use.

## Build the executable

```powershell
.\build.ps1
```

The output is `dist\ORBits.exe`. The build uses PyInstaller and bundles the Python runtime and dashboard files. Build on Windows to produce a Windows executable. The GitHub Actions **Build Windows** workflow also produces a downloadable artifact.

Release builds can be signed through Microsoft Artifact Signing once the signing account and GitHub Actions environment are configured. See [SIGNING.md](SIGNING.md). Local builds remain unsigned unless signed separately.

## Custom pets

ORBits loads pets from folders under `pets/`. Shiro is the default. Open
**Settings → Pages** from the desktop pet's right-click menu or dropdown,
or from the dashboard. Codex and Shiro are included. The selection is saved
locally and changes the artwork in the running desktop pet process.
**General** controls live captions, headphone mode, and the Gemini API key.

For a new pet, create `pets/your-pet/main.gif` or `main.png` with a
transparent background. Optional artwork can be named `jump`, `brows`,
`confise`, `surprise`, `happy`, `love`, or `sleep` using GIF, PNG,
or WebP. Missing poses use the main artwork. Reopen Settings to see new folders.
Packaged users can put `pets/` beside the executable or under
`%LOCALAPPDATA%\ORBits\pets`.

For artwork with a uniform dark background, the optional preparation tool
removes the background and aligns the frames. Review the generated
`processed/` artwork before distributing it.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-assets.txt
.\.venv\Scripts\python.exe tools\prepare_pets.py your-pet
```

Shiro stands quietly with a subtle tail movement when idle or listening.
Hovering plays the jump artwork once when available. The talking animation runs while
voice playback is active. The brows pose is used for research.
Changes apply to the running pet and are saved locally.
Original artwork stays in the pet folder.

## Project structure

```text
launcher.py              Background launcher and settings
ORBits.spec              PyInstaller configuration
build.ps1                Windows build script
app/                     FastAPI relay, pet, audio, and tools
assets/                  Windows application icon
web/                     Browser dashboard
tests/                   Automated tests
.env.example             Configuration template
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
# After building, test the packaged server and pet
.\dist\ORBits.exe --smoke-test
```

The smoke test writes its result to `%LOCALAPPDATA%\ORBits\assistant.log`.

## Privacy and tools

The local server binds to the loopback address. Sharing and microphone input are opt-in. Research and website requests can send queries or URLs to external providers. Image generation and live responses depend on your Gemini account's model access and quota.
