from types import SimpleNamespace

from PIL import Image

from app.desktop_pet import DesktopPet, PAD
from app.pet_assets import PetArtwork


def test_jump_uses_elapsed_time_and_stops_at_last_frame(tmp_path, monkeypatch):
    frames = [Image.new("RGBA", (12, 12), color) for color in ("red", "green", "blue")]
    frames[0].save(tmp_path / "jump.gif", save_all=True, append_images=frames[1:], duration=[100, 200, 100])
    monkeypatch.setattr("app.pet_assets.ImageTk.PhotoImage", lambda image, master: image)
    artwork = PetArtwork.__new__(PetArtwork)
    artwork.master = None
    artwork.folder = tmp_path
    artwork.cache = {}
    artwork.sources = {}
    artwork.state = None
    artwork.started = 0
    assert artwork.duration("jump") == 400
    first = artwork.frame("jump", 1000, started_ms=1000, loop=False)
    middle = artwork.frame("jump", 1150, started_ms=1000, loop=False)
    last = artwork.frame("jump", 1500, started_ms=1000, loop=False)
    assert first.getpixel((51, 92)) != middle.getpixel((51, 92))
    assert last.getpixel((51, 92)) != middle.getpixel((51, 92))


def test_hover_plays_once_without_cancelling_on_exit():
    pet = DesktopPet.__new__(DesktopPet)
    pet.artwork = SimpleNamespace(duration=lambda state: 3000)
    pet.jump_started = None
    pet.jump_duration = .5
    pet.jump_has_art = False
    pet.last_root = (0, 0)
    pet.last_pointer = (0, 0)
    pet.pointer_inside = False
    pet.hover_ready = pet.hover_armed = True
    pet.outside_since = None
    pet.voice = pet.working = pet.menu = pet.compose = pet.popup = pet.drag_start = False
    pet.track_pointer((50, PAD + 10), (0, 0), now=10)
    assert pet.jump_started == 10 and pet.jump_has_art and pet.jump_duration == 3
    pet.track_pointer((0, 0), (0, 0), now=10.2)
    assert pet.jump_active(12)
    pet.track_pointer((50, PAD + 10), (0, 0), now=10.5)
    assert pet.jump_started == 10
    assert not pet.jump_active(13)
