"""Quiet animation frames for the desktop pet."""
from PIL import Image, ImageDraw


def quiet_frames(frames, is_shiro=False, ambient=False):
    """Keep the face still. Shiro's tail can use a few source frames."""
    if ambient and len(frames) > 1:
        return frames, [max(120, 1000 // len(frames))] * len(frames)
    if not is_shiro or len(frames) < 2:
        return [frames[0]], [1000]
    mask = Image.new("L", frames[0].size)
    ImageDraw.Draw(mask).polygon([(76, 34), (99, 34), (99, 67), (78, 67), (74, 59)], fill=255)
    indices = [0, len(frames)//4, len(frames)//2, 3*len(frames)//4, len(frames)//2, len(frames)//4]
    return [Image.composite(frames[i], frames[0], mask) for i in indices], [300] * len(indices)
