from PyInstaller.utils.hooks import collect_submodules, collect_data_files

hidden = collect_submodules("google.genai") + collect_submodules("uvicorn")
hidden += ["app.desktop_pet", "sounddevice", "_sounddevice_data", "pystray._win32"]
data = [("web", "web")] + collect_data_files("_sounddevice_data")

a = Analysis(["launcher.py"], pathex=["."], binaries=[], datas=data,
             hiddenimports=hidden, hookspath=[], runtime_hooks=[], excludes=[])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="ScreenAssistant",
          debug=False, bootloader_ignore_signals=False, strip=False,
          upx=False, console=False, icon="assets/assistant.ico")
