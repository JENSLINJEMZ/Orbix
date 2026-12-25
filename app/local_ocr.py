"""On-device OCR of a single explicitly selected Windows window."""
import asyncio

from .agent_contracts import ActionKind, ActionRequest
from .safety_policy import authorize_action


async def recognize(image):
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter
    engine = OcrEngine.try_create_from_user_profile_languages()
    if not engine:
        raise RuntimeError("Install a Windows OCR language")
    image.thumbnail((OcrEngine.max_image_dimension, OcrEngine.max_image_dimension))
    with DataWriter() as writer:
        writer.write_bytes(image.convert("RGBA").tobytes("raw", "BGRA"))
        with SoftwareBitmap(BitmapPixelFormat.BGRA8, *image.size) as bitmap:
            bitmap.copy_from_buffer(writer.detach_buffer())
            result = await engine.recognize_async(bitmap)
            return result.text


def read_window(handle, expected, context, stop):
    from PIL import ImageGrab
    from .window_agent import access
    if not authorize_action(ActionRequest("ocr", ActionKind.OBSERVE_SCREEN), context).allowed:
        raise PermissionError()
    current = access(handle, stop, context=context)
    if current["identity"] != expected or current.get("private", True) or stop.is_set():
        raise PermissionError()
    with ImageGrab.grab(window=handle) as image:
        current = access(handle, stop, context=context)
        if current["identity"] != expected or current.get("private", True) or stop.is_set():
            raise PermissionError()
        return asyncio.run(recognize(image))
