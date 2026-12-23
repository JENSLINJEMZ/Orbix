"""Discover and load customizable pet artwork."""
import json
import os
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageTk

STATE_ART = {
    "idle": "main", "speaking": "main", "listening": "main",
    "research": "brows", "looking": "confise", "jump": "jump",
    "happy": "happy", "sleep": "sleep", "love": "love",
}


def data_directory():
    return Path(os.environ.get("LOCALAPPDATA", Path.home() / ".config")) / "ORBits"


def write_setting_file(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
        temporary.write(json.dumps(value))
        name = temporary.name
    try:
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def pet_roots():
    roots = [data_directory() / "pets"]
    if getattr(sys, "frozen", False):
        bundle_root = getattr(sys, "_MEIPASS", None)
        if bundle_root:
            roots.append(Path(bundle_root) / "pets")
        roots.append(Path(sys.executable).resolve().parent / "pets")
    roots.append(Path(__file__).resolve().parent.parent / "pets")
    return roots


def artwork(folder, stem):
    candidates = [folder / "processed" / (stem + ".webp")]
    candidates += [folder / (stem + ext) for ext in (".gif", ".png", ".webp")]
    return next((p for p in candidates if p.is_file()), None)


def available_pets():
    pets = {}
    for root in pet_roots():
        if root.is_dir():
            for folder in sorted(root.iterdir()):
                if folder.is_dir() and artwork(folder, "main"):
                    pets.setdefault(folder.name.casefold(), folder)
    return pets


def selected_pet():
    pets = available_pets()
    try:
        selected = json.loads((data_directory() / "pet.json").read_text(encoding="utf-8"))["name"].casefold()
    except (OSError, ValueError, KeyError, AttributeError):
        selected = "shiro"
    return selected if selected in pets else next(iter(pets), None)


def pet_manifest(folder):
    """Read optional labels and motion preferences for an installed pet."""
    try:
        value = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def select_pet(name):
    if name not in available_pets():
        raise ValueError("Unknown pet")
    write_setting_file(data_directory() / "pet.json", {"name": name})


def desktop_sprite(image):
    """Use opaque edge pixels with Windows' color-keyed transparent window.

    Tk blends partially transparent pixels against the window's key color.
    Thresholding alpha keeps that key color out of the visible sprite edges.
    """
    sprite = image.convert("RGBA")
    sprite.putalpha(sprite.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0))
    return sprite


def load_frames(path):
    """Read frames using a shared crop and preserve the source timing."""
    frames, durations = [], []
    with Image.open(path) as source:
        for i in range(getattr(source, "n_frames", 1)):
            source.seek(i)
            frame = source.convert("RGBA")
            frames.append(frame)
            durations.append(max(40, int(source.info.get("duration", 100))))
    boxes = [frame.getchannel("A").getbbox() for frame in frames]
    boxes = [box for box in boxes if box]
    if not boxes:
        raise ValueError("Pet artwork is empty")
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes),
           max(b[2] for b in boxes), max(b[3] for b in boxes))
    result = []
    for frame in frames:
        sprite = frame.crop(box)
        sprite.thumbnail((94, 94), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (102, 102))
        canvas.alpha_composite(sprite, ((102-sprite.width)//2, 98-sprite.height))
        result.append(canvas)
    return result, durations


class PetArtwork:
    def __init__(self, master):
        self.master = master
        self.folder = available_pets().get(selected_pet())
        self.cache = {}
        self.sources = {}
        self.state = None
        self.started = 0
        self.next_selection_check = 0

    def refresh_selection(self, elapsed_ms, force=False):
        """Switch artwork in the existing desktop companion process."""
        if not force and elapsed_ms < self.next_selection_check:
            return False
        self.next_selection_check = elapsed_ms + 1000
        folder = available_pets().get(selected_pet())
        if folder == self.folder:
            return False
        self.folder = folder
        self.cache.clear()
        self.sources.clear()
        self.state = None
        return True

    def state_path(self, state):
        if not self.folder:
            return None
        if state in ("speaking", "listening"):
            specific = artwork(self.folder, state)
            if specific:
                return specific
        return artwork(self.folder, STATE_ART.get(state, "main"))

    def duration(self, state):
        """Return the source animation duration, or zero if unavailable."""
        if not self.folder:
            return 0
        path = self.state_path(state)
        if not path:
            return 0
        try:
            if path not in self.sources:
                self.sources[path] = load_frames(path)
            return sum(self.sources[path][1])
        except (OSError, ValueError):
            return 0

    def frame(self, state, elapsed_ms, started_ms=None, loop=True):
        from .pet_animation import quiet_frames
        if not self.folder:
            return None
        if state != self.state:
            self.state, self.started = state, elapsed_ms
        path = self.state_path(state)
        if not path and state != "jump":
            path = artwork(self.folder, "main")
        if not path:
            return None
        quiet = state in ("idle", "listening")
        key = (path, quiet)
        if key not in self.cache:
            try:
                if path not in self.sources:
                    self.sources[path] = load_frames(path)
                frames, durations = self.sources[path]
                if quiet:
                    manifest = pet_manifest(self.folder)
                    frames, durations = quiet_frames(
                        frames,
                        self.folder.name.casefold() == "shiro",
                        bool(manifest.get("ambient_animation")),
                    )
                self.cache[key] = ([ImageTk.PhotoImage(desktop_sprite(f), master=self.master)
                                    for f in frames], durations)
            except (OSError, ValueError):
                self.cache[key] = None
        entry = self.cache[key]
        if not entry:
            return None
        frames, durations = entry
        position = max(0, elapsed_ms - (self.started if started_ms is None else started_ms))
        position = position % sum(durations) if loop else min(position, sum(durations) - 1)
        for frame, duration in zip(frames, durations):
            if position < duration:
                return frame
            position -= duration
        return frames[0]
