"""Windows notification-area integration."""
import ctypes
import os

from PIL import Image
from .pet_art import pet_frame
from .pet_assets import artwork, available_pets, selected_pet


def tray_image():
    image = Image.new("RGBA", (64, 64))
    folder = available_pets().get(selected_pet())
    path = artwork(folder, "main") if folder else None
    if path:
        try:
            with Image.open(path) as source:
                pet = source.convert("RGBA")
            box = pet.getchannel("A").getbbox()
            if box:
                pet = pet.crop(box)
                pet.thumbnail((58, 58), Image.Resampling.LANCZOS)
                image.alpha_composite(pet, ((64-pet.width)//2, (64-pet.height)//2))
                return image
        except (OSError, ValueError):
            pass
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
    handle = kernel.CreateMutexW(None, False, "Local\\ORBits.Tray")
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
    from .pet_appearance import PRESETS, read_aura

    def action(name):
        return lambda icon, item: actions.put(name)

    def choose(name):
        return lambda icon, item: actions.put(("select_pet", name))

    def is_selected(name):
        return lambda item: selected_pet() == name

    def aura_action(color):
        return lambda icon, item: actions.put(("aura", color))

    def aura_selected(color):
        return lambda item: read_aura() == color

    aura_items = [pystray.MenuItem(name, aura_action(color), checked=aura_selected(color), radio=True)
                  for name, color in PRESETS.items()]
    aura_items.append(pystray.MenuItem("Custom color…", action("custom_aura")))
    pets = available_pets()
    pet_items = [
        pystray.MenuItem(folder.name, choose(name), checked=is_selected(name), radio=True)
        for name, folder in pets.items()
    ]
    menu = pystray.Menu(
        pystray.MenuItem("Show desktop pet", action("show_pet"), default=True),
        pystray.MenuItem("Hide desktop pet", action("hide_pet")),
        *([pystray.MenuItem("Pets", pystray.Menu(*pet_items))] if pet_items else []),
        pystray.MenuItem("Aura color", pystray.Menu(*aura_items)),
        pystray.MenuItem("Open dashboard", action("dashboard")),
        pystray.MenuItem("Gemini settings", action("settings")),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", action("quit")),
    )
    return pystray.Icon("ORBits", tray_image(), "ORBits", menu)
