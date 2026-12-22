"""Local Gemini API key settings."""
import os
import sys
from pathlib import Path

from dotenv import dotenv_values, set_key, unset_key
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/settings")


def config_path():
    if getattr(sys, "frozen", False):
        adjacent = Path(sys.executable).resolve().parent / ".env"
        if adjacent.is_file():
            return adjacent
    else:
        local = Path(__file__).resolve().parent.parent / ".env"
        if local.is_file():
            return local
    data = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".config")) / "ORBits" / ".env"
    legacy = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".config")) / "ScreenAssistant" / ".env"
    return legacy if legacy.is_file() and not data.is_file() else data


def configured_key():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        key = (dotenv_values(config_path()).get("GEMINI_API_KEY") or "").strip()
    return key


def public_status():
    key = configured_key()
    return {"configured": bool(key), "masked": f"••••{key[-4:]}" if key else ""}


class ApiKeyUpdate(BaseModel):
    api_key: str = Field(min_length=1, max_length=512)


@router.get("/gemini")
def get_gemini_settings():
    return public_status()


@router.put("/gemini")
def update_gemini_settings(update: ApiKeyUpdate):
    key = update.api_key.strip()
    if len(key) < 20:
        raise HTTPException(422, "Enter a valid Gemini API key.")
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        set_key(str(path), "GEMINI_API_KEY", key)
    except OSError as exc:
        raise HTTPException(500, "Could not save Gemini API settings.") from exc
    os.environ["GEMINI_API_KEY"] = key
    return public_status()


@router.delete("/gemini")
def remove_gemini_settings():
    path = config_path()
    if path.is_file():
        unset_key(str(path), "GEMINI_API_KEY")
    os.environ.pop("GEMINI_API_KEY", None)
    return public_status()
