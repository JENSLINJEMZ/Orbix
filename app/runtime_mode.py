"""Resolve live/demo mode from the current process settings."""
import os


def demo_mode():
    if os.getenv("ORBIT_SMOKE_TEST", "").lower() == "true":
        return True
    requested = os.getenv("DEMO_MODE", "true").lower() == "true"
    has_key = bool(os.getenv("GEMINI_API_KEY", "").strip())
    return requested and not has_key
