import os
import subprocess
import sys
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/pet")
_pet = None
_activity = "idle"
_activity_at = 0.0
PROJECT = Path(__file__).resolve().parent.parent


@router.get("/activity")
def pet_activity():
    return {"state": _activity if time.monotonic() - _activity_at < 5 else "idle"}


@router.post("/activity")
def update_activity(state: str):
    global _activity, _activity_at
    if state not in ("idle", "listening", "speaking"):
        raise HTTPException(422, "Invalid pet state.")
    _activity, _activity_at = state, time.monotonic()
    return {"state": state}


@router.get("/status")
def pet_status():
    return {"running": _pet is not None and _pet.poll() is None}


@router.post("/start")
def start_pet():
    global _pet
    if _pet is None or _pet.poll() is not None:
        executable = Path(sys.executable)
        if not getattr(sys, "frozen", False) and os.name == "nt" and executable.with_name("pythonw.exe").is_file():
            executable = executable.with_name("pythonw.exe")
        arguments = ["--pet"] if getattr(sys, "frozen", False) else ["-m", "app.desktop_pet"]
        try:
            _pet = subprocess.Popen(
                [str(executable), *arguments], cwd=PROJECT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except OSError as exc:
            raise HTTPException(500, "Could not launch the desktop pet.") from exc
    return pet_status()


@router.post("/stop")
def stop_pet():
    global _pet
    if _pet is not None and _pet.poll() is None:
        _pet.terminate()
    _pet = None
    return pet_status()
