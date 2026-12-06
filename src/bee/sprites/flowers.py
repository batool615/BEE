"""The flowers BEE gathers nectar from: a daisy, a tulip-pink bloom, a cornflower.

Each is a round head on a stem with two leaves, painted at four stages from
shoot to full bloom.
"""

from __future__ import annotations

from bee.sprites.compose import Frame, Layer, compose
from bee.sprites.palette import PALETTE, outline_for

KINDS = ("daisy", "rose", "cornflower")
_PETALS = {"daisy": ("W", "U", "1"), "rose": ("8", "q", "1"), "cornflower": ("a", "A", "3")}
"""Petal, petal shade, and heart keys."""

WIDTH, HEIGHT = 21, 24
CENTRE = 10
SEAT = 19
"""Art px from the ground up to where BEE's feet rest on a full bloom."""
STAGES = 4

_HEAD_Y = 10


def _paint(kind: str, stage: int) -> Layer:
    cells = [["."] * WIDTH for _ in range(HEIGHT)]

    def disc(cx: float, cy: float, rx: float, ry: float, key: str) -> None:
        for y in range(HEIGHT):
            for x in range(WIDTH):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.05:
                    cells[y][x] = key

    petal, shade, heart = _PETALS[kind]
    top = HEIGHT - 1 - round((HEIGHT - 1 - _HEAD_Y) * (0.35 + 0.65 * stage / (STAGES - 1)))
    for y in range(top, HEIGHT):
        cells[y][CENTRE] = "V"
        cells[y][CENTRE + 1] = "v"
    disc(CENTRE - 3, HEIGHT - 5, 3, 1.6, "Y")
    disc(CENTRE + 4, HEIGHT - 8 if stage > 1 else HEIGHT - 3, 3, 1.6, "V")
    if stage < 2:
        disc(CENTRE + 0.5, top, 2 + stage, 2 + stage, "V")
        disc(CENTRE + 0.5, top - 1, 1.2 + stage / 2, 1.5, petal)
    else:
        size = 1.0 if stage == STAGES - 1 else 0.7
        for dx, dy in ((-6, 0), (6, 0), (-3.5, -4), (3.5, -4), (-3.5, 4), (3.5, 4)):
            disc(CENTRE + 0.5 + dx * size, top + dy * size, 3.4 * size, 3.0 * size, shade)
            disc(CENTRE + 0.5 + dx * size, top + dy * size - 0.5, 2.6 * size, 2.2 * size, petal)
        disc(CENTRE + 0.5, top, 4 * size, 3.5 * size, heart)
        disc(CENTRE - 0.5, top - 1, 1.4 * size, 1.1 * size, "3")
    return Layer(tuple("".join(row) for row in cells))


def build_flowers() -> dict[tuple[int, int], Frame]:
    """Keyed by ``(kind, stage)``, each with a clear border for the outline."""
    return {
        (index, stage): compose(
            [_paint(kind, stage).shifted(1, 1)], WIDTH + 2, HEIGHT + 2, PALETTE, outline_for
        )
        for index, kind in enumerate(KINDS)
        for stage in range(STAGES)
    }
