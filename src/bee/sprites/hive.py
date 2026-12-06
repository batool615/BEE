"""BEE's beehive, and what it hangs from or stands on.

A woven straw skep seen from the front, with its doorway and a wooden landing
board. Painted from rounded straw coils; BEE rests on the board in front of the
door.
"""

from __future__ import annotations

from bee.sprites.compose import Frame, Layer, compose
from bee.sprites.palette import PALETTE, outline_for

HIVE_WIDTH = 41
HIVE_HEIGHT = 52

CENTRE = 20
"""Column BEE's anchor lines up with."""

FLOOR = 46
"""Row of the landing board's top surface, where her feet rest."""

_COILS = ((5, 9), (9, 13), (14, 16), (19, 18), (25, 19), (31, 19), (37, 18))
"""(top row, half width) of each straw coil, each overlapping the one above."""


def _paint() -> Layer:
    cells = [["."] * HIVE_WIDTH for _ in range(HIVE_HEIGHT)]

    def put(x: int, y: int, key: str) -> None:
        if 0 <= x < HIVE_WIDTH and 0 <= y < HIVE_HEIGHT:
            cells[y][x] = key

    # The loop it hangs by.
    for x, y in ((19, 0), (20, 0), (21, 0), (18, 1), (22, 1), (18, 2), (22, 2), (19, 3), (21, 3)):
        put(x, y, "n")
    tops = [top for top, _ in _COILS] + [FLOOR]
    for (top, half), bottom in zip(_COILS, tops[1:], strict=True):
        height = bottom - top
        for row in range(height):
            inset = 2 if row == 0 else 1 if row in (1, height - 1) else 0
            for x in range(CENTRE - half + inset, CENTRE + half - inset + 1):
                key = "h" if row <= 1 else "g" if row == height - 1 else "G"
                if row == 2 and (x + top) % 5 == 0:
                    key = "g"  # a stitch in the straw
                put(x, top + row, key)
    # The doorway: a dark arch.
    for y in range(34, FLOOR):
        half = {34: 3, 35: 5, 36: 6}.get(y, 7)
        for x in range(CENTRE - half, CENTRE + half + 1):
            put(x, y, "n" if abs(x - CENTRE) == half or y == 34 else "4")
    # A drip of honey from the third coil.
    for x, y in ((8, 19), (9, 19), (10, 19), (9, 20), (9, 21), (9, 22)):
        put(x, y, "1")
    put(9, 21, "3")
    # The landing board and its two stumps.
    for x in range(HIVE_WIDTH):
        put(x, FLOOR, "O")
        put(x, FLOOR + 1, "N")
        put(x, FLOOR + 2, "n")
    for left in (6, HIVE_WIDTH - 10):
        for y in range(FLOOR + 3, HIVE_HEIGHT):
            for x in range(left, left + 4):
                put(x, y, "N" if x < left + 2 else "n")
    return Layer(tuple("".join(row) for row in cells))


HIVE = _paint()

CHAIN_LINK = Layer.parse(
    """
    ..N..
    ..N..
    ..O..
    ..N..
    ..n..
    """
)
"""A length of the rope the hive hangs from; repeated down from the top of the screen."""

CHAIN_CENTRE = 2

SHELF = Layer.parse(
    """
    OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO
    NNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNN
    nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn
    .mMMMMMMMMM
    .m.......M
    .m......M
    .m.....M
    .m....M
    .m...M
    .m..M
    .m.M
    .mm
    """
)
"""A plank on a bracket against the screen edge."""

SHELF_WIDTH = max(len(row) for row in SHELF.rows)
SHELF_HEIGHT = len(SHELF.rows)


def build_hive() -> Frame:
    return compose([HIVE.shifted(1, 1)], HIVE_WIDTH + 2, HIVE_HEIGHT + 2, PALETTE, outline_for)


def build_chain_link() -> Frame:
    width, height = max(len(r) for r in CHAIN_LINK.rows), len(CHAIN_LINK.rows)
    return compose([CHAIN_LINK.shifted(1, 0)], width + 2, height, PALETTE, outline_for)


def build_shelf() -> Frame:
    return compose([SHELF.shifted(0, 1)], SHELF_WIDTH + 1, SHELF_HEIGHT + 2, PALETTE, outline_for)
