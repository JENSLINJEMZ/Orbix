"""Shared companion preferences for the desktop and dashboard."""
import json

from .pet_assets import available_pets, data_directory, selected_pet, write_setting_file

DEFAULTS = {"captions": True, "headphones": False}


def preferences():
    try:
        stored = json.loads((data_directory() / "pet-preferences.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        stored = {}
    if not isinstance(stored, dict):
        stored = {}
    return {key: stored[key] if isinstance(stored.get(key), bool) else default
            for key, default in DEFAULTS.items()}


def save_preferences(**changes):
    if any(key not in DEFAULTS or not isinstance(value, bool) for key, value in changes.items()):
        raise ValueError("Invalid pet preference")
    values = preferences() | changes
    write_setting_file(data_directory() / "pet-preferences.json", values)
    return values


def pages():
    pets = available_pets()
    order = sorted(pets, key=lambda name: (0 if name == "codex" else 1 if name == "shiro" else 2, name))
    return [{"id": name, "label": pets[name].name.capitalize()} for name in order]


def settings_state():
    return {"selected": selected_pet(), "pages": pages(), **preferences()}
