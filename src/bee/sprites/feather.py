"""A puff of pollen she's shaken off: golden, or pale."""

from __future__ import annotations

from bee.sprites.compose import Frame, Layer, compose
from bee.sprites.palette import PALETTE, outline_for

_ART: dict[int, tuple[str, ...]] = {
    0: (".131.", "13321", ".121."),
    1: ("..13", ".132", "132.", "12.."),
    -1: ("31..", "231.", ".231", "..21"),
}
"""A soft clump, level or tipped either way as it sways."""

_PALE = str.maketrans({"1": "3", "2": "1", "3": "W"})

SIZE = 9
"""Its picture is this many art px square, the outline included."""


def build_feathers() -> dict[tuple[int, bool], Frame]:
    """Each tilt, golden and pale, keyed by ``(tilt, white)``."""
    frames = {}
    for tilt, rows in _ART.items():
        for white in (False, True):
            drawn = tuple(row.translate(_PALE) for row in rows) if white else rows
            width = max(len(row) for row in drawn)
            layer = Layer(drawn, 1 + (SIZE - 2 - width) // 2, 1 + (SIZE - 2 - len(drawn)) // 2)
            frames[tilt, white] = compose([layer], SIZE, SIZE, PALETTE, outline_for)
    return frames
