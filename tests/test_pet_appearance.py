from PIL import Image, ImageChops
import pytest

from app import pet_appearance as appearance
from app.pet_assets import load_frames


def test_aura_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(appearance, "data_directory", lambda: tmp_path)
    assert appearance.read_aura() == appearance.DEFAULT
    for color in ("#123abc", "#000000", None):
        appearance.save_aura(color)
        assert appearance.read_aura() == color
    with pytest.raises(ValueError):
        appearance.save_aura("blue")


def test_aura_preserves_sprite_and_transparency():
    sprite = Image.new("RGBA", (40, 40))
    sprite.paste((255, 255, 255, 255), (10, 10, 30, 30))
    result = appearance.with_aura(sprite, "#539cff")
    assert result.size == (58, 58)
    assert result.getpixel((29, 29)) == (255, 255, 255, 255)
    assert result.getpixel((0, 0))[3] == 0
    assert appearance.with_aura(sprite, None) is sprite


def test_background_and_aura_are_independent(tmp_path, monkeypatch):
    monkeypatch.setattr(appearance, "data_directory", lambda: tmp_path)
    assert appearance.read_background() is None
    appearance.save_aura("#539cff")
    appearance.save_background("#252529")
    assert appearance.read_aura() == "#539cff"
    assert appearance.read_background() == "#252529"
    appearance.save_aura(None)
    assert appearance.read_background() == "#252529"
    appearance.save_background(None)
    assert appearance.read_aura() is None
    assert appearance.read_background() is None
    with pytest.raises(ValueError):
        appearance.save_background("transparent")


def test_shiro_idle_keeps_face_still():
    frames, _ = load_frames("pets/shiro/processed/main.webp")
    quiet, _ = appearance.quiet_frames(frames, True)
    for frame in quiet:
        difference = ImageChops.difference(quiet[0], frame).getbbox(alpha_only=False)
        assert difference is None or difference[0] >= 74
