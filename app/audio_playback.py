"""Thread-safe PCM playback buffering for the desktop pet."""
import threading
import time
from array import array
from math import sqrt


class PlaybackBuffer:
    def __init__(self, prebuffer=7680):
        self.lock = threading.Lock()
        self.data = bytearray()
        self.prebuffer = prebuffer
        self.started = False
        self.finished = False
        self.last_played = 0.0
        self.level = 0.0

    def push(self, pcm):
        with self.lock:
            self.data.extend(pcm)
            self.finished = False

    def finish(self):
        with self.lock:
            self.finished = True

    def clear(self):
        with self.lock:
            self.data.clear()
            self.started = self.finished = False
            self.last_played = 0
            self.level = 0.0

    def read(self, size):
        with self.lock:
            if not self.started and (len(self.data) >= self.prebuffer or self.finished):
                self.started = bool(self.data)
            block = bytes(self.data[:size]) if self.started else b""
            if block:
                del self.data[:size]
                self.last_played = time.monotonic()
            samples = array("h")
            samples.frombytes(block[:len(block) - len(block) % 2])
            rms = sqrt(sum(s*s for s in samples) / len(samples)) if samples else 0
            target = min(1.0, rms / 4500)
            self.level += (target - self.level) * (.55 if target > self.level else .22)
            if not self.data:
                self.started = False
            return block + bytes(size-len(block))

    @property
    def mouth_phase(self):
        with self.lock:
            return min(3, int(self.level * 4))

    @property
    def active(self):
        with self.lock:
            return bool(self.started and self.data) or time.monotonic() - self.last_played < .3
