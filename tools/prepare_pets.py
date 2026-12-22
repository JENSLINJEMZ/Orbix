"""Prepare pet artwork with transparent, consistently aligned frames.

Install requirements-assets.txt before running this optional build tool.
Original artwork is left untouched.
"""
from pathlib import Path
import argparse

import cv2
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
cv2.setNumThreads(1)


def foreground(image):
    rgb = np.asarray(image.convert("RGB"))
    h, w = rgb.shape[:2]
    # The supplied artwork has a nearly uniform dark backdrop.
    border = np.concatenate((rgb[:8].reshape(-1, 3), rgb[-8:].reshape(-1, 3),
                             rgb[:, :8].reshape(-1, 3), rgb[:, -8:].reshape(-1, 3)))
    background = np.median(border, axis=0)
    distance = np.linalg.norm(rgb.astype(float) - background, axis=2)
    seed = (distance > 27).astype("uint8") * 255
    seed = cv2.morphologyEx(seed, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(seed)
    if count < 2:
        raise ValueError("No foreground found")
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    alpha = (labels == largest).astype("uint8") * 255
    # Fill tiny interior gaps in dark fur, retaining larger openings around the pose.
    holes = cv2.bitwise_not(alpha)
    n, hole_labels, hole_stats, _ = cv2.connectedComponentsWithStats(holes)
    for i in range(1, n):
        x, y, width, height, area = hole_stats[i]
        if x > 0 and y > 0 and x+width < w and y+height < h and area < 350:
            alpha[hole_labels == i] = 255
    edge = cv2.dilate(alpha, np.ones((3, 3), np.uint8))
    alpha[(edge > 0) & (distance > 17)] = 255
    rgba = Image.fromarray(rgb).convert("RGBA")
    rgba.putalpha(Image.fromarray(alpha))
    return rgba


def prepare(path, destination):
    frames, durations = [], []
    with Image.open(path) as source:
        for i in range(getattr(source, "n_frames", 1)):
            source.seek(i)
            frame = source.convert("RGBA")
            duration = max(40, int(source.info.get("duration", 100)))
            frame.thumbnail((640, 640), Image.Resampling.LANCZOS)
            if frame.getchannel("A").getextrema() == (255, 255):
                frame = foreground(frame)
            frames.append(frame)
            durations.append(duration)
    boxes = [f.getchannel("A").getbbox() for f in frames]
    boxes = [b for b in boxes if b]
    if not boxes:
        raise ValueError(f"Empty artwork: {path}")
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes),
           max(b[2] for b in boxes), max(b[3] for b in boxes))
    # Use a shared crop across frames to keep animation stable.
    width, height = box[2]-box[0], box[3]-box[1]
    scale = min(176/width, 176/height)
    size = (max(1, round(width*scale)), max(1, round(height*scale)))
    output = []
    for frame in frames:
        sprite = frame.crop(box).resize(size, Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (192, 192))
        canvas.alpha_composite(sprite, ((192-size[0])//2, 184-size[1]))
        output.append(canvas)
    destination.parent.mkdir(parents=True, exist_ok=True)
    output[0].save(destination, "WEBP", save_all=True, append_images=output[1:],
                   duration=durations, loop=0, lossless=True, method=4)
    print(path.name, len(output), "frames", "crop", box, "size", size)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pet", nargs="?", default="shiro")
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    folder = ROOT / "pets" / args.pet
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in {".gif", ".png"})
    if args.only:
        files = [p for p in files if p.name in args.only]
    for path in files:
        # Prefer animation when a PNG and GIF share a name.
        if path.suffix.lower() == ".png" and path.with_suffix(".gif").exists():
            continue
        prepare(path, folder / "processed" / (path.stem + ".webp"))


if __name__ == "__main__":
    main()
