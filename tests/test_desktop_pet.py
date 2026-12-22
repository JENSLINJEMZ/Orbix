import asyncio
import webbrowser
import time
from types import SimpleNamespace

from app.pet_art import pet_frame
from app.pet_client import encode_screen
from app import main
from app import pet_control
from app.desktop_pet import DesktopPet


def test_sprite_frames():
    frame = pet_frame()
    assert frame.size == (104, 112)
    assert frame.mode == "RGBA"
    assert frame.getpixel((0, 0))[3] == 0
    assert frame.tobytes() != pet_frame(3).tobytes()
    assert pet_frame(0, "research").tobytes() != pet_frame(1, "research").tobytes()
    assert pet_frame(1, "speaking").tobytes() != frame.tobytes()


def test_screen_frame_matches_live_protocol():
    shot = SimpleNamespace(size=(2, 2), rgb=bytes([80, 120, 240] * 4))
    packet = encode_screen(shot)
    assert packet[:3] == bytes([1, 255, 216])


def test_activity_expires(monkeypatch):
    pet_control.update_activity("listening")
    assert pet_control.pet_activity()["state"] == "listening"
    monkeypatch.setattr(pet_control, "_activity_at", time.monotonic() - 10)
    assert pet_control.pet_activity()["state"] == "idle"


def test_pet_receives_active_shared_frame():
    async def scenario():
        sent = []
        async def send_realtime_input(**kwargs):
            sent.append(kwargs)
        state = {}
        main.shared_screen.update(frame=b"jpeg", at=time.monotonic(), owner={})
        task = asyncio.create_task(main.relay_pet_screen(None, SimpleNamespace(
            send_realtime_input=send_realtime_input), state))
        await asyncio.sleep(0.01)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        main.shared_screen.clear()
        assert state["frame"] == b"jpeg"
        assert sent
    asyncio.run(scenario())


def test_pet_settings_opens_shared_dashboard_ui(monkeypatch):
    monkeypatch.setenv("SCREEN_ASSISTANT_PORT", "8123")
    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    DesktopPet.__new__(DesktopPet).show_settings()
    assert opened == ["http://127.0.0.1:8123/?settings=1"]
