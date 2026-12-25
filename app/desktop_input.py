"""Physical input inside a verified Windows target."""
import ctypes
from ctypes.wintypes import POINT, HWND, DWORD
import time


class Mouse(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("data", DWORD),
                ("flags", DWORD), ("time", DWORD), ("extra", ctypes.c_size_t)]


class Input(ctypes.Structure):
    _fields_ = [("kind", DWORD), ("mouse", Mouse)]


class WindowsMouse:
    def __init__(self, handle):
        self.handle = handle
        self.api = ctypes.windll.user32
        self.api.WindowFromPoint.restype = HWND
        self.api.GetAncestor.restype = HWND
        self.api.GetForegroundWindow.restype = HWND

    def at(self):
        point = POINT()
        if not self.api.GetCursorPos(ctypes.byref(point)):
            raise InterruptedError()
        return point.x, point.y

    def valid(self, pos):
        child = self.api.WindowFromPoint(POINT(*pos))
        return (self.api.GetForegroundWindow() == self.handle and child
                and self.api.GetAncestor(HWND(child), 2) == self.handle
                and not any(self.api.GetAsyncKeyState(k) & 0x8000 for k in (16,17,18,27,91,92)))

    def pressed(self):
        return any(self.api.GetAsyncKeyState(k) & 0x8000 for k in (1,2,4,5,6))

    def move(self, pos):
        if not self.api.SetCursorPos(*pos):
            raise InterruptedError()

    def send(self, flag, data=0):
        event = Input(0, Mouse(0, 0, data, flag, 0, 0))
        if self.api.SendInput(1, ctypes.byref(event), ctypes.sizeof(event)) != 1:
            raise OSError("Windows rejected input")


def gesture(mouse, stop, start, point, operation, end=None):
    if operation not in ("move", "click", "right", "double", "up", "down", "drag"):
        raise ValueError("Unsupported gesture")
    previous = start

    def guard(pos):
        if stop.is_set() or mouse.at() != previous or not mouse.valid(pos) or (not held and mouse.pressed()):
            raise InterruptedError("Pointer takeover or target change")

    def travel(dest):
        nonlocal previous
        origin = previous
        for i in range(1, 17):
            pos = tuple(round(a + (b-a)*i/16) for a,b in zip(origin, dest))
            guard(pos if held else dest)
            mouse.move(pos)
            previous = pos
            time.sleep(.009)
        guard(dest)

    held = False
    if operation == "drag" and (end is None or not mouse.valid(end)):
        raise InterruptedError()
    travel(point)
    if operation == "move":
        return
    if operation in ("up", "down"):
        mouse.send(0x800, 120 if operation == "up" else -120)
        return
    down, up = (8,16) if operation == "right" else (2,4)
    for _ in range(2 if operation == "double" else 1):
        guard(point)
        mouse.send(down)
        held = True
        try:
            if operation == "drag":
                travel(end)
        finally:
            mouse.send(up)
            held = False
        if operation == "double":
            time.sleep(.06)
