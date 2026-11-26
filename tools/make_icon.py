"""Draws assets/icon.ico: a 3x3 grid of coloured discs with a purple-ringed triangle disc."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "assets"
COLORS = [(79, 125, 255), (176, 76, 255), (240, 180, 41), (63, 191, 63), None,
          (232, 69, 44), (191, 234, 255), (240, 180, 41), (79, 125, 255)]


def draw(size: int = 256) -> Image.Image:
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, s - 4, s - 4], radius=s // 5, fill=(30, 31, 38, 255),
                        outline=(185, 140, 255, 255), width=max(2, s // 28))
    pad, g = s * 0.14, (s - 2 * s * 0.14) / 3
    for i, col in enumerate(COLORS):
        r, c = divmod(i, 3)
        x0, y0 = pad + c * g, pad + r * g
        d.rounded_rectangle([x0 + g * 0.06, y0 + g * 0.06, x0 + g * 0.94, y0 + g * 0.94],
                            radius=int(g * 0.18), fill=(44, 46, 56, 255))
        cx, cy, rr = x0 + g / 2, y0 + g / 2, g * 0.34
        if col is None:   # the special disc in the middle
            pts = [(cx, cy - rr * 1.15), (cx + rr * 1.05, cy + rr * 0.75),
                   (cx - rr * 1.05, cy + rr * 0.75)]
            d.polygon(pts, fill=(20, 12, 30, 255), outline=(185, 140, 255, 255),
                      width=max(2, s // 40))
            e = rr * 0.32
            d.ellipse([cx - e, cy - e + rr * 0.1, cx + e, cy + e + rr * 0.1],
                      fill=(255, 64, 96, 255))
        else:
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col + (255,))
            h = rr * 0.35
            d.ellipse([cx - rr * 0.55, cy - rr * 0.6, cx - rr * 0.55 + h, cy - rr * 0.6 + h],
                      fill=(255, 255, 255, 110))
    return img


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    big = draw(256)
    big.save(OUT / "icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32),
                                      (16, 16)])
    big.save(OUT / "icon.png")
    print("wrote", OUT / "icon.ico")
