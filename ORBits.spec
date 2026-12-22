from PyInstaller.utils.hooks import collect_submodules, collect_data_files
from pathlib import Path

hidden = collect_submodules(
    "google.genai",
    filter=lambda name: "local_tokenizer" not in name and "_test" not in name and ".tests" not in name,
) + collect_submodules("uvicorn")
hidden += ["app.desktop_pet", "sounddevice", "_sounddevice_data", "pystray._win32"]
data = [("web", "web")] + collect_data_files("_sounddevice_data")
root = Path(SPECPATH)
data += [(str(path), str(path.parent.relative_to(root)))
         for path in (root / "pets").glob("*/processed/*.webp")]
data += [(str(path), str(path.parent.relative_to(root)))
         for path in (root / "pets").glob("*/processed/agent-logo.png")]
data += [(str(path), str(path.parent.relative_to(root)))
         for path in (root / "pets").glob("*/manifest.json")]

a = Analysis(["launcher.py"], pathex=["."], binaries=[], datas=data,
             hiddenimports=hidden, hookspath=[], runtime_hooks=[], excludes=["cv2", "numpy"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="ORBits",
          debug=False, bootloader_ignore_signals=False, strip=False,
          upx=False, console=False, icon="assets/assistant.ico")
