"""Record docs/bee-demo.gif: BEE doing what she does, rendered from the real app.

The frames are captured by running the app offscreen and compositing its windows onto a
plain backdrop (no desktop is shown). Nothing is drawn by hand for the GIF.

    python scripts/make_demo.py
"""

import os
import random
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

app = QApplication([])

from bee.app import Pet  # noqa: E402
from bee.behavior.states import Fly, Happy, Hover, Sleep, Walk, go_to_flower  # noqa: E402
from bee.settings import Settings, build_config  # noqa: E402
from bee.sprites.frames import build_frames  # noqa: E402

FPS = 30
KEEP_EVERY = 2  # one frame in two: 15 fps in the GIF
CROP = (0, 470, 800, 800)  # the bottom strip of the 800x800 test screen
BACKDROP = QColor("#5b7fa6")


def make() -> Pet:
    settings = Settings()
    pet = Pet(build_config(settings), build_frames(), random.Random(4), settings=settings)
    pet.start()
    pet._timer.stop()
    return pet


def grab(pet: Pet) -> Image.Image:
    screen = app.primaryScreen().geometry()
    image = QImage(screen.size(), QImage.Format.Format_ARGB32)
    image.fill(BACKDROP)
    painter = QPainter(image)
    for window in pet._layers():
        if window.isVisible():
            painter.drawPixmap(window.pos(), window.grab())
    painter.end()
    path = ROOT / "build" / "_frame.png"
    path.parent.mkdir(exist_ok=True)
    image.save(str(path))
    return Image.open(path).convert("RGB").crop(CROP)


def caption(frame: Image.Image, text: str) -> Image.Image:
    draw = ImageDraw.Draw(frame)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    draw.rectangle((0, 0, frame.width, 40), fill=(31, 26, 20))
    draw.text((14, 8), text, fill=(245, 184, 46), font=font)
    return frame


def main() -> None:
    pet = make()
    ctx = pet._brain.ctx
    frames: list[Image.Image] = []
    tick = 0

    def scene(label: str, seconds: float, start=None) -> None:
        nonlocal tick
        if start is not None:
            start()
        for _ in range(int(seconds * FPS)):
            pet._world.sample()
            pet._brain.tick(1 / FPS)
            pet._render()
            app.processEvents()
            tick += 1
            if tick % KEEP_EVERY == 0:
                frames.append(caption(grab(pet), label))

    go = pet._brain.transition
    scene("Hi! I'm BEE", 1.5)
    scene("I walk about", 3, lambda: go(Walk()))
    scene("I fly", 3, lambda: go(Fly.hop(ctx)))
    scene("I hover", 3, lambda: go(Hover.above(ctx)))
    scene("I get happy", 1.5, lambda: (go(Happy()), ctx.love(4)))

    def plant() -> None:
        for _ in range(3):
            ctx.garden.plant(ctx)
        ctx.garden.update(ctx, 3)
        go(go_to_flower(ctx))

    scene("I visit flowers and collect nectar", 6, plant)
    scene("I take it home and make honey", 7, lambda: pet._brain.send_home())
    scene("I nap when I'm tired", 3, lambda: go(Sleep()))

    out = ROOT / "docs" / "bee-demo.gif"
    palette = frames[0].quantize(colors=128)
    quantized = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    quantized[0].save(
        out,
        save_all=True,
        append_images=quantized[1:],
        duration=round(1000 * KEEP_EVERY / FPS),
        loop=0,
        optimize=True,
    )
    print(f"wrote {out} ({len(frames)} frames, {out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
