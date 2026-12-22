import os
from io import BytesIO
import subprocess
import sys
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from PIL import Image
from pydantic import BaseModel

from .pet_assets import artwork, available_pets, select_pet
from .pet_preferences import save_preferences, settings_state

router = APIRouter(prefix="/api/pet")
_pet = None
_activity = "idle"
_activity_at = 0.0
PROJECT = Path(__file__).resolve().parent.parent


class PetSettingsUpdate(BaseModel):
    selected: str | None = None
    captions: bool | None = None
    headphones: bool | None = None


@router.get("/settings")
def get_pet_settings():
    return settings_state()


@router.get("/preview/{name}")
def pet_preview(name: str):
    folder = available_pets().get(name)
    path = artwork(folder, "main") if folder else None
    if not path:
        raise HTTPException(404, "Pet not found.")
    try:
        with Image.open(path) as source:
            image = source.convert("RGBA")
        box = image.getchannel("A").getbbox()
        if box:
            image = image.crop(box)
        image.thumbnail((96, 96), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="PNG")
        return Response(output.getvalue(), media_type="image/png")
    except (OSError, ValueError) as exc:
        raise HTTPException(404, "Pet preview unavailable.") from exc


@router.post("/settings")
def update_pet_settings(update: PetSettingsUpdate):
    values = update.model_dump(exclude_none=True)
    try:
        if "selected" in values:
            select_pet(values.pop("selected"))
        if values:
            save_preferences(**values)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return settings_state()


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
        if os.name == "nt":
            # The venv and one-file executable launchers can have a child process.
            taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
            try:
                result = subprocess.run([str(taskkill), "/PID", str(_pet.pid), "/T", "/F"],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        creationflags=subprocess.CREATE_NO_WINDOW, check=False)
                failed = result.returncode != 0
            except OSError:
                failed = True
            if failed and _pet.poll() is None:
                _pet.terminate()
        else:
            _pet.terminate()
        try:
            _pet.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass
    _pet = None
    return pet_status()
