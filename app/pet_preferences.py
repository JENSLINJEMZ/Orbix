"""Shared companion preferences for the desktop and dashboard."""
import json

from .pet_assets import available_pets, data_directory, pet_manifest, selected_pet, write_setting_file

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
    branded = {"claude", "cursor", "gemini", "opencode"}
    order = sorted(pets, key=lambda name: (
        0 if name == "codex" else 1 if name == "shiro" else 2 if name in branded else 3,
        name,
    ))
    result = []
    for name in order:
        manifest = pet_manifest(pets[name])
        result.append({
            "id": name,
            "label": manifest.get("label") or pets[name].name.replace("-", " ").title(),
            "agent": manifest.get("agent", ""),
            "logo": str(pets[name] / "processed" / "agent-logo.png")
                    if (pets[name] / "processed" / "agent-logo.png").is_file() else None,
        })
    return result


def settings_state():
    return {"selected": selected_pet(), "pages": pages(), **preferences()}
