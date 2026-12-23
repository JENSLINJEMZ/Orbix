"""Native pet connection to the local live assistant."""
import asyncio
import base64
import json
import os
import queue
import threading
import time
from io import BytesIO

from websockets.asyncio.client import connect
from .audio_playback import PlaybackBuffer


def encode_screen(shot):
    from PIL import Image
    image = Image.frombytes("RGB", shot.size, shot.rgb)
    image.thumbnail((1600, 1600))
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=75)
    return b"\x01" + buffer.getvalue()


class PetClient:
    def __init__(self):
        self.events = queue.Queue()
        self.outgoing = queue.Queue(maxsize=200)
        self.microphone = queue.Queue(maxsize=25)
        self.voice = threading.Event()
        self.screen = threading.Event()
        self.snapshot_pending = threading.Event()
        self.monitor = 1
        self.closed = threading.Event()
        self.playback = PlaybackBuffer()
        self.headphones = False
        self.bypass_until = 0
        self.discard_until = 0
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.closed.clear()
        self.thread = threading.Thread(target=lambda: asyncio.run(self.run()), daemon=True)
        self.thread.start()

    def send(self, text):
        self.start()
        self.outgoing.put_nowait(json.dumps({"type": "text", "text": text}))

    def send_snapshot(self, image):
        buffer = BytesIO()
        image.thumbnail((1600, 1600))
        image.convert("RGB").save(buffer, format="JPEG", quality=75)
        self.start()
        self.outgoing.put_nowait(("snapshot", b"\x01" + buffer.getvalue()))

    def set_voice(self, enabled):
        if enabled:
            self.voice.set()
            self.start()
        else:
            self.voice.clear()

    def set_screen(self, monitor=None):
        if monitor is not None:
            self.monitor = monitor
            self.screen.set()
            self.start()
        else:
            self.screen.clear()

    def close(self):
        self.voice.clear()
        self.screen.clear()
        self.closed.set()
        self.playback.clear()

    def interrupt(self):
        self.playback.clear()
        self.bypass_until = time.monotonic() + 4
        self.discard_until = time.monotonic() + .7

    async def run(self):
        try:
            port = os.environ.get("SCREEN_ASSISTANT_PORT", "8000")
            async with connect(f"ws://127.0.0.1:{port}/ws?pet=1", max_size=4_000_000) as ws:
                async def receive():
                    async for raw in ws:
                        message = json.loads(raw)
                        if message.get("type") == "audio":
                            # Text requests also receive spoken audio from Gemini. Keep
                            # playback independent from the microphone/listening toggle.
                            if time.monotonic() >= self.discard_until:
                                self.playback.push(base64.b64decode(message["data"]))
                        else:
                            if message.get("type") == "interrupted":
                                self.playback.clear()
                            elif message.get("type") == "turn_complete":
                                self.playback.finish()
                                if self.snapshot_pending.is_set():
                                    self.snapshot_pending.clear()
                                    if not self.screen.is_set():
                                        self.outgoing.put_nowait(json.dumps({"type": "screen_end"}))
                            self.events.put(message)

                async def send():
                    import sounddevice as sd
                    input_stream = output_stream = None
                    screen_worker = None
                    screen_stop = None
                    screen_frames = queue.Queue(maxsize=1)
                    snapshot = None
                    snapshot_at = 0
                    snapshot_count = 0

                    def capture_screen(stop):
                        try:
                            import mss
                            with mss.MSS() as capture:
                                while self.screen.is_set() and not stop.is_set():
                                    frame = encode_screen(capture.grab(capture.monitors[self.monitor]))
                                    if stop.is_set():
                                        break
                                    try:
                                        screen_frames.put_nowait(frame)
                                    except queue.Full:
                                        try:
                                            screen_frames.get_nowait()
                                            screen_frames.put_nowait(frame)
                                        except (queue.Empty, queue.Full):
                                            pass
                                    stop.wait(1)
                        except Exception as exc:
                            if not stop.is_set():
                                self.screen.clear()
                                self.events.put({"type": "pet_screen_error", "text": str(exc)})
                    def capture(data, frames, timing, status):
                        if self.voice.is_set():
                            try:
                                echo_gate = (not self.headphones and self.playback.active
                                             and time.monotonic() >= self.bypass_until)
                                pcm = bytes(len(data)) if echo_gate else bytes(data)
                                self.microphone.put_nowait(b"\x02" + pcm)
                            except queue.Full:
                                try:
                                    self.microphone.get_nowait()
                                    self.microphone.put_nowait(b"\x02" + pcm)
                                except (queue.Empty, queue.Full):
                                    pass
                    def playback(data, frames, timing, status):
                        data[:] = self.playback.read(len(data))
                    try:
                        # Keep the speaker output ready for text-only turns. The mic
                        # remains opt-in and is opened only while voice mode is active.
                        try:
                            output_stream = sd.RawOutputStream(samplerate=24000, channels=1,
                                dtype="int16", callback=playback)
                            output_stream.start()
                        except Exception as exc:
                            output_stream = None
                            self.events.put({"type": "pet_error", "text": "Audio playback: " + str(exc)})
                        while not self.closed.is_set():
                            if snapshot is not None and time.monotonic() >= snapshot_at:
                                await ws.send(snapshot)
                                snapshot_count += 1
                                snapshot_at = time.monotonic() + 1
                                if snapshot_count >= 4:
                                    await ws.send(json.dumps({"type": "text", "text": "Describe the screenshot I just shared."}))
                                    self.snapshot_pending.set()
                                    snapshot = None
                            if self.screen.is_set() and screen_worker is None:
                                screen_stop = threading.Event()
                                screen_worker = threading.Thread(target=capture_screen, args=(screen_stop,), daemon=True)
                                screen_worker.start()
                            elif not self.screen.is_set() and screen_worker is not None:
                                screen_stop.set()
                                screen_worker = None
                                try:
                                    screen_frames.get_nowait()
                                except queue.Empty:
                                    pass
                                await ws.send(json.dumps({"type": "screen_end"}))
                            if self.screen.is_set():
                                try:
                                    frame = screen_frames.get_nowait()
                                except queue.Empty:
                                    pass
                                else:
                                    await ws.send(frame)
                            if self.voice.is_set() and input_stream is None:
                                try:
                                    input_stream = sd.RawInputStream(samplerate=16000, blocksize=320,
                                        channels=1, dtype="int16", callback=capture)
                                    input_stream.start()
                                    self.events.put({"type": "pet_voice", "state": "listening"})
                                except Exception as exc:
                                    if input_stream:
                                        input_stream.close()
                                    input_stream = None
                                    self.voice.clear()
                                    self.events.put({"type": "pet_error", "text": "Microphone: " + str(exc)})
                            elif not self.voice.is_set() and input_stream is not None:
                                input_stream.stop()
                                input_stream.close()
                                input_stream = None
                                self.playback.clear()
                                while not self.microphone.empty():
                                    try:
                                        self.microphone.get_nowait()
                                    except queue.Empty:
                                        break
                                await ws.send(json.dumps({"type": "audio_end"}))
                            for _ in range(25):
                                try:
                                    pcm = self.microphone.get_nowait()
                                except queue.Empty:
                                    break
                                if self.voice.is_set():
                                    await ws.send(pcm)
                            for _ in range(20):
                                try:
                                    item = self.outgoing.get_nowait()
                                except queue.Empty:
                                    break
                                if isinstance(item, tuple) and item[0] == "snapshot":
                                    snapshot, snapshot_count, snapshot_at = item[1], 0, 0
                                    continue
                                if isinstance(item, bytes) and item[:1] == b"\x02" and not self.voice.is_set():
                                    continue
                                await ws.send(item)
                            await asyncio.sleep(.02)
                    finally:
                        if screen_stop is not None:
                            screen_stop.set()
                        for stream in (input_stream, output_stream):
                            if stream:
                                try:
                                    stream.stop()
                                except Exception:
                                    pass
                                stream.close()

                tasks = [asyncio.create_task(receive()), asyncio.create_task(send())]
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)
                results = await asyncio.gather(*done, return_exceptions=True)
                for result in results:
                    if isinstance(result, Exception):
                        raise result
        except Exception as exc:
            self.events.put({"type": "pet_error", "text": "Connection: " + str(exc)})
        finally:
            self.voice.clear()
            self.screen.clear()
            self.events.put({"type": "pet_disconnected"})
