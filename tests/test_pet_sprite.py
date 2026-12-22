from PIL import Image

from app.pet_assets import desktop_sprite


def test_desktop_sprite_removes_partial_alpha_without_recoloring():
    source = Image.new("RGBA", (4, 1))
    source.putdata([(40, 50, 60, 0), (80, 90, 100, 127),
                    (120, 130, 140, 128), (160, 170, 180, 255)])
    result = desktop_sprite(source)
    assert [result.getpixel((x, 0))[3] for x in range(4)] == [0, 0, 255, 255]
    assert result.getpixel((2, 0)) == (120, 130, 140, 255)
    assert source.getpixel((2, 0))[3] == 128
