"""Turn the generated running-cat sprite sheet into menu-bar frames.

`art/run-sheet.png` is a 1x5 sheet of a white running cat on a dark glow.
This slices it into five frames, drops the background to transparent, keeps a
clean white silhouette, and writes `assets/run_0.png` … `assets/run_4.png`
sized for a Retina menu bar.

    python tools/make_frames.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "donecat" / "assets"
SHEET = ROOT / "art" / "run-sheet.png"
FRAMES = 5
SIZE = 44          # output canvas (square), ~22pt @2x
LO, HI = 246, 253  # luminance window: the cat sits at ~253-255, the glow <=245


def to_silhouette(img: Image.Image) -> Image.Image:
    """White cat, alpha from brightness, background gone."""
    img = img.convert("RGBA")
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, _a = px[x, y]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            alpha = int(max(0, min(1, (lum - LO) / (HI - LO))) * 255)
            px[x, y] = (255, 255, 255, alpha)
    return img


def crop_to_content(img: Image.Image, pad: int = 6) -> Image.Image:
    bbox = img.getbbox()
    if not bbox:
        return img
    l, t, r, b = bbox
    l, t = max(0, l - pad), max(0, t - pad)
    r, b = min(img.width, r + pad), min(img.height, b + pad)
    return img.crop((l, t, r, b))


def square(img: Image.Image, size: int) -> Image.Image:
    img.thumbnail((size, size), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(img, ((size - img.width) // 2, (size - img.height) // 2), img)
    return canvas


def main() -> None:
    sheet = to_silhouette(Image.open(SHEET))
    w, h = sheet.size
    step = w // FRAMES
    for i in range(FRAMES):
        col = sheet.crop((i * step, 0, (i + 1) * step, h))
        frame = square(crop_to_content(col), SIZE)
        out = ASSETS / f"run_{i}.png"
        frame.save(out)
        print("wrote", out.name, frame.size)


if __name__ == "__main__":
    main()
