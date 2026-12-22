from PIL import ImageChops

from app.pet_animation import quiet_frames
from app.pet_assets import load_frames


def test_shiro_idle_keeps_face_still():
    frames, _ = load_frames("pets/shiro/processed/main.webp")
    quiet, _ = quiet_frames(frames, True)
    for frame in quiet:
        difference = ImageChops.difference(quiet[0], frame).getbbox(alpha_only=False)
        assert difference is None or difference[0] >= 74


def test_other_pets_use_first_frame_when_idle():
    frames, durations = load_frames("pets/shiro/processed/main.webp")
    quiet, timing = quiet_frames(frames)
    assert quiet == [frames[0]]
    assert timing == [1000]
