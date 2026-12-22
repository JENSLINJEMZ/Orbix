"""Discover and load customizable pet artwork."""
import json
import os
from pathlib import Path
import sys

from PIL import Image, ImageTk

STATE_ART = {
    "idle": "main", "speaking": "main", "listening": "main",
    "research": "brows", "looking": "confise", "jump": "jump",
    "happy": "happy", "sleep": "sleep", "love": "love",
}


def data_directory():
    return Path(os.environ.get("LOCALAPPDATA", Path.home() / ".config")) / "ORBits"


def pet_roots():
    roots = [data_directory() / "pets"]
    if getattr(sys, "frozen", False):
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


def select_pet(name):
    if name not in available_pets():
        raise ValueError("Unknown pet")
    directory = data_directory()
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "pet.json").write_text(json.dumps({"name": name}), encoding="utf-8")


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
        from .pet_appearance import read_aura, read_background
        self.master = master
        self.folder = available_pets().get(selected_pet())
        self.cache = {}
        self.sources = {}
        self.state = None
        self.started = 0
        self.aura = read_aura()
        self.background = read_background()
        self.next_aura_check = 0

    def refresh_appearance(self, elapsed_ms):
        from .pet_appearance import read_aura, read_background
        if elapsed_ms >= self.next_aura_check:
            color = read_aura()
            if color != self.aura:
                self.aura = color
                self.cache.clear()
            self.background = read_background()
            self.next_aura_check = elapsed_ms + 1000

    def frame(self, state, elapsed_ms):
        from .pet_appearance import quiet_frames, with_aura
        self.refresh_appearance(elapsed_ms)
        if not self.folder:
            return None
        if state != self.state:
            self.state, self.started = state, elapsed_ms
        path = artwork(self.folder, STATE_ART.get(state, "main")) or artwork(self.folder, "main")
        if not path:
            return None
        quiet = state in ("idle", "listening")
        key = (path, quiet, self.aura)
        if key not in self.cache:
            try:
                if path not in self.sources:
                    self.sources[path] = load_frames(path)
                frames, durations = self.sources[path]
                if quiet:
                    frames, durations = quiet_frames(frames, self.folder.name.casefold() == "shiro")
                self.cache[key] = ([ImageTk.PhotoImage(with_aura(f, self.aura), master=self.master)
                                    for f in frames], durations)
            except (OSError, ValueError):
                self.cache[key] = None
        entry = self.cache[key]
        if not entry:
            return None
        frames, durations = entry
        position = (elapsed_ms - self.started) % sum(durations)
        for frame, duration in zip(frames, durations):
            if position < duration:
                return frame
            position -= duration
        return frames[0]
