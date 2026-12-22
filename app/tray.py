"""Windows notification-area integration."""
import ctypes
import os

from PIL import Image
from .pet_art import pet_frame


def tray_image():
    image = Image.new("RGBA", (64, 64))
    pet = pet_frame(0, "idle")
    image.alpha_composite(pet, ((64 - pet.width) // 2, (64 - pet.height) // 2))
    return image


def acquire_instance():
    """Return a mutex handle, or None if the launcher is already running."""
    if os.name != "nt":
        return True
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel.CreateMutexW(None, False, "Local\\ScreenAssistant.Tray")
    if not handle:
        raise OSError("Could not create the application mutex.")
    if ctypes.get_last_error() == 183:
        kernel.CloseHandle(handle)
        return None
    return handle


def release_instance(handle):
    if os.name == "nt" and handle:
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel.CloseHandle(handle)


def make_tray(actions):
    import pystray

    def action(name):
        return lambda icon, item: actions.put(name)

    menu = pystray.Menu(
        pystray.MenuItem("Show desktop pet", action("show_pet"), default=True),
        pystray.MenuItem("Hide desktop pet", action("hide_pet")),
        pystray.MenuItem("Open dashboard", action("dashboard")),
        pystray.MenuItem("Gemini settings", action("settings")),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", action("quit")),
    )
    return pystray.Icon("ScreenAssistant", tray_image(), "Screen Assistant", menu)
