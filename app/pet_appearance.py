"""Persistent pet aura settings and transparent sprite effects."""
import json
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .pet_assets import data_directory

PRESETS = {"Pink": "#f368c8", "Blue": "#539cff", "Black": "#000000", "Off": None}
DEFAULT = PRESETS["Pink"]
BACKGROUND_PRESETS = {"Charcoal": "#252529", "Blue": "#244d78", "Pink": "#6e355b", "Black": "#000000", "Off": None}


def valid_color(color):
    return color is None or isinstance(color, str) and bool(re.fullmatch(r"#[0-9a-fA-F]{6}", color))


def appearance_path():
    return data_directory() / "appearance.json"


def read_settings():
    try:
        settings = json.loads(appearance_path().read_text(encoding="utf-8"))
        return settings if isinstance(settings, dict) else {}
    except (OSError, ValueError):
        return {}


def read_color(name, default):
    color = read_settings().get(name, default)
    return color if valid_color(color) else default


def read_aura():
    return read_color("aura", DEFAULT)


def read_background():
    return read_color("background", None)


def save_color(name, color):
    if not valid_color(color):
        raise ValueError("Invalid color")
    path = appearance_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    settings = read_settings()
    settings[name] = color
    temporary.write_text(json.dumps(settings), encoding="utf-8")
    temporary.replace(path)


def save_aura(color):
    save_color("aura", color)


def save_background(color):
    save_color("background", color)


def with_aura(sprite, color):
    if not color:
        return sprite
    pad = 9
    canvas = Image.new("RGBA", (sprite.width + 2*pad, sprite.height + 2*pad))
    canvas.alpha_composite(sprite, (pad, pad))
    alpha = canvas.getchannel("A")
    glow = alpha.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(4))
    glow = ImageChops.subtract(glow, alpha)
    # Binary transparency keeps the Windows color-key window free of colored fringes.
    pixels = glow.load()
    bayer = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
    for y in range(glow.height):
        for x in range(glow.width):
            pixels[x, y] = 255 if pixels[x, y] * .85 > (bayer[y % 4][x % 4] + .5) * 12 else 0
    layer = Image.new("RGBA", canvas.size, color)
    layer.putalpha(glow)
    layer.alpha_composite(canvas)
    return layer


def quiet_frames(frames, is_shiro=False):
    """Keep the face still. Shiro's tail can use a few source frames."""
    if not is_shiro or len(frames) < 2:
        return [frames[0]], [1000]
    mask = Image.new("L", frames[0].size)
    ImageDraw.Draw(mask).polygon([(76, 34), (99, 34), (99, 67), (78, 67), (74, 59)], fill=255)
    indices = [0, len(frames)//4, len(frames)//2, 3*len(frames)//4, len(frames)//2, len(frames)//4]
    return [Image.composite(frames[i], frames[0], mask) for i in indices], [300] * len(indices)
