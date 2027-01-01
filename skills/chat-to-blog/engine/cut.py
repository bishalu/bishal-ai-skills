"""Trims each page picture and cuts it into pieces. Runs with Pillow through uvx."""
import sys
from pathlib import Path

from PIL import Image, ImageChops

for path in list(Path(sys.argv[1]).glob("*.png")):
    page = Image.open(path).convert("RGB")
    bottom = ImageChops.difference(page, Image.new("RGB", page.size, page.getpixel((0, 0)))).getbbox()[3] + 30
    for n, top in enumerate(range(0, bottom, 1500), 1):
        page.crop((0, top, page.width, min(top + 1600, bottom))).save(path.with_name(f"{path.stem}-{n:02}.png"))
    path.unlink()
