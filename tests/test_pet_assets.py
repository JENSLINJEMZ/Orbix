from PIL import Image

from app import pet_assets


def test_pet_selection_and_main_fallback(tmp_path, monkeypatch):
    pets = tmp_path / "pets"
    folder = pets / "shiro" / "processed"
    folder.mkdir(parents=True)
    Image.new("RGBA", (20, 30), (100, 120, 140, 255)).save(folder / "main.webp", lossless=True)
    monkeypatch.setattr(pet_assets, "pet_roots", lambda: [pets])
    monkeypatch.setattr(pet_assets, "data_directory", lambda: tmp_path / "settings")
    assert pet_assets.selected_pet() == "shiro"
    assert pet_assets.artwork(pets / "shiro", "main") == folder / "main.webp"
    pet_assets.select_pet("shiro")
    assert pet_assets.selected_pet() == "shiro"


def test_frames_keep_shared_size_and_timing(tmp_path):
    path = tmp_path / "main.gif"
    frames = [Image.new("RGBA", (40, 40)) for _ in range(2)]
    frames[0].putpixel((10, 10), (255, 0, 0, 255))
    frames[1].putpixel((20, 20), (0, 255, 0, 255))
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=[100, 200], disposal=2)
    loaded, durations = pet_assets.load_frames(path)
    assert len(loaded) == 2
    assert all(frame.size == (102, 102) for frame in loaded)
    assert durations == [100, 200]


def test_shiro_bundled_art():
    folder = pet_assets.available_pets().get("shiro")
    assert folder is not None
    frames, durations = pet_assets.load_frames(pet_assets.artwork(folder, "main"))
    assert len(frames) > 1 and all(duration >= 40 for duration in durations)
    assert frames[0].getchannel("A").getextrema()[0] == 0
