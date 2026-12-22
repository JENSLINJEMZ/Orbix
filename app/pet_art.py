"""Pixel artwork for the desktop companion."""
from PIL import Image, ImageDraw, ImageFilter
from functools import lru_cache

SIZE = (52, 56)


@lru_cache(maxsize=32)
def pet_frame(phase=0, state="idle"):
    image = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(image)
    outline = "#293d91"

    def shaded(mask, top, bottom):
        layer = Image.new("RGBA", SIZE)
        pixels = layer.load()
        for y in range(SIZE[1]):
            t = max(0, min(1, y / 45))
            color = tuple(round(a + (b-a)*t) for a, b in zip(top, bottom))
            for x in range(SIZE[0]):
                pixels[x, y] = (*color, 255)
        layer.putalpha(mask)
        image.alpha_composite(layer)
        edge = Image.new("RGBA", SIZE, outline)
        from PIL import ImageChops
        edge.putalpha(ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3))))
        image.alpha_composite(edge)

    body = Image.new("L", SIZE)
    b = ImageDraw.Draw(body)
    b.rounded_rectangle((17, 35, 35, 47), radius=5, fill=255)
    if state == "jump":
        lift = (0, 2, 4, 1)[phase % 4]
        b.rounded_rectangle((12, 38-lift, 18, 46-lift), radius=3, fill=255)
        b.rounded_rectangle((34, 38-lift, 40, 46-lift), radius=3, fill=255)
        b.rounded_rectangle((18, 45, 25, 52-(phase % 2)), radius=2, fill=255)
        b.rounded_rectangle((28, 45, 35, 53-(phase % 2)), radius=2, fill=255)
    else:
        b.rounded_rectangle((13, 38, 18, 47), radius=3, fill=255)
        b.rounded_rectangle((34, 38, 39, 47), radius=3, fill=255)
        b.rounded_rectangle((19, 45, 25, 53), radius=2, fill=255)
        b.rounded_rectangle((28, 45, 34, 53), radius=2, fill=255)
    shaded(body, (120, 158, 255), (63, 94, 218))
    head = Image.new("L", SIZE)
    h = ImageDraw.Draw(head)
    h.rounded_rectangle((4, 12, 47, 38), radius=11, fill=255)
    h.ellipse((7, 8, 23, 24), fill=255)
    h.ellipse((15, 4, 35, 24), fill=255)
    h.ellipse((29, 8, 43, 24), fill=255)
    shaded(head, (142, 174, 255), (65, 96, 222))
    draw = ImageDraw.Draw(image)
    draw.line([(11, 14), (14, 11), (18, 11)], fill="#a6beff", width=1)
    draw.line([(19, 9), (22, 7), (27, 7)], fill="#b1c5ff", width=1)
    ox, oy = (-3, 2) if state == "looking" else (0, 0)
    draw.rounded_rectangle((11+ox, 17+oy, 40+ox, 33+oy), radius=5, fill="#17274c", outline="#334b9b", width=2)
    if state == "speaking":
        # Keep the eyes steady throughout speech. Only the mouth follows audio.
        draw.line([(16, 23), (18, 21), (20, 23)], fill="#82eaff", width=2)
        draw.line([(29, 23), (31, 21), (33, 23)], fill="#82eaff", width=2)
        if phase == 0:
            draw.arc((21, 23, 28, 29), 0, 180, fill="#82eaff", width=2)
        else:
            draw.ellipse((22, 25, 27, 27+phase), fill="#82eaff")
    else:
        draw.line([(17+ox, 22+oy), (20+ox, 25+oy), (17+ox, 28+oy)], fill="#82eaff", width=2)
        if phase % 4 != 3 or state == "listening":
            draw.line((25+ox, 28+oy, 31+ox, 28+oy), fill="#82eaff", width=2)
    draw.line([(22, 40), (24, 42), (22, 44)], fill="#b3efff", width=1)
    draw.line((27, 44, 30, 44), fill="#b3efff", width=1)
    if state == "research":
        # Laptop lid, keyboard and alternating hands.
        draw.polygon([(13, 37), (38, 37), (40, 49), (15, 49)], fill="#263b82", outline="#19285d")
        draw.polygon([(15, 39), (36, 39), (37, 46), (17, 46)], fill="#75a5ff")
        draw.line([(24, 41), (26, 43), (24, 45)], fill="#d0faff", width=1)
        draw.line((28, 45, 31, 45), fill="#d0faff", width=1)
        draw.polygon([(15, 49), (40, 49), (44, 53), (12, 53)], fill="#587be5", outline="#263b82")
        for x in range(17, 39, 3):
            draw.point((x, 51), fill="#adcaff")
        for x, active in ((13, phase % 2 == 0), (38, phase % 2 == 1)):
            y = 48 if active else 46
            draw.rounded_rectangle((x, y, x+4, y+3), radius=1, fill="#86a9ff", outline="#354fa0")
    return image.resize((104, 112), Image.Resampling.NEAREST)
