import asyncio
import os
import threading
from unittest.mock import Mock

import pytest
from app import desktop_input as mouse
from app.window_agent import combine, propose, check_target, ExecutionMode


@pytest.mark.skipif(os.name != "nt", reason="Windows OCR")
def test_local_ocr():
    from PIL import Image, ImageDraw, ImageFont
    from app.local_ocr import recognize
    image = Image.new("RGB", (450,120), "white")
    ImageDraw.Draw(image).text((10,10),"ORBIT 123",fill="black",font=ImageFont.truetype("arial.ttf",54))
    assert "123" in asyncio.run(recognize(image))


def test_window_binding():
    control = dict(id="x", kind="click", label="Next", rect=[1,2,3,4])
    one = dict(app="One", identity="a", controls=[control])
    two = dict(app="Two", identity="b", controls=[control])
    snapshot = combine({1:one, 2:two})
    plan = propose("0\nright 1", ExecutionMode.DRIVE, snapshot, False)
    assert check_target(snapshot, plan.steps[1], two)["handle"] == 2
    with pytest.raises(ValueError):
        check_target(snapshot, plan.steps[1], one)
    with pytest.raises(ValueError):
        propose("drag 0 1", ExecutionMode.DRIVE, snapshot, False)


@pytest.mark.parametrize("op,flags", [("move",[]),("click",[2,4]),("double",[2,4,2,4]),
                                       ("right",[8,16]),("up",[2048]),("down",[2048]),("drag",[2,4])])
def test_pointer(monkeypatch, op, flags):
    monkeypatch.setattr(mouse.time, "sleep", lambda n: None)
    driver = Mock()
    driver.pressed.return_value = False
    driver.pos = (0,0)
    driver.at.side_effect = lambda: driver.pos
    driver.move.side_effect = lambda pos: setattr(driver,"pos",pos)
    stop = threading.Event()
    driver.send.side_effect = lambda flag,*args: stop.set() if op=="drag" and flag==2 else None
    if op == "drag":
        with pytest.raises(InterruptedError):
            mouse.gesture(driver, stop, (0,0), (10,10), op, (40,40))
    else:
        mouse.gesture(driver, stop, (0,0), (10,10), op)
    assert [call.args[0] for call in driver.send.call_args_list] == flags
