"""How she looks just now, on top of whatever pose she's in: damp after a dip,
a scarf in winter, dimmed late in the evening. Pure Python: no Qt."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from bee.sprites import art
from bee.sprites.compose import Frame, Layer, compose
from bee.sprites.frames import (
    ART_HEIGHT,
    ART_WIDTH,
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    FRAME_LAYERS,
    PADDING,
)
from bee.sprites.palette import PALETTE, RGBA, outline_for


@dataclass(frozen=True)
class Look:
    damp: bool = False
    scarf: bool = False
    dim: bool = False


PLAIN = Look()

PLUMAGE = "123"
"""Palette keys for her fuzz: what a bath darkens."""


def _wet(colour: RGBA) -> RGBA:
    r, g, b, a = colour
    return round(r * 0.88), round(g * 0.84), round(b * 0.92), a


def _dimmed(colour: RGBA) -> RGBA:
    r, g, b, a = colour
    return round(r * 0.84), round(g * 0.85), round(b * 0.94), a


DAMP_PALETTE: dict[str, RGBA] = {
    key: _wet(colour) if key in PLUMAGE else colour for key, colour in PALETTE.items()
}

# Wool round her neck, only ever drawn where she is already drawn, so it never
# changes her outline.
_SIDE_SCARF = Layer(("RRRRRRRR", "rrrrrrrr", "..Rr....", "..rR...."), 28, 23)
_FRONT_SCARF = Layer(("RRRRRRRRRRR", "rrrrrrrrrrr", "......Rr...", "......rR..."), 25, 20)


def _scarf_for(layers: tuple[Layer, ...]) -> Layer:
    front = any(layer in layers for layer in (*art.FRONT.values(), *art.BACK.values()))
    return _FRONT_SCARF if front else _SIDE_SCARF


def _within(scarf: Layer, layers: tuple[Layer, ...]) -> Layer:
    """``scarf`` with every pixel that would fall outside her left out."""
    drawn = compose(layers, ART_WIDTH, ART_HEIGHT, PALETTE)
    rows = []
    for r, row in enumerate(scarf.rows):
        y = scarf.y + r
        rows.append(
            "".join(
                key
                if key != "." and 0 <= (x := scarf.x + i) < ART_WIDTH and 0 <= y < ART_HEIGHT
                and drawn.pixel(x, y) is not None
                else "."
                for i, key in enumerate(row)
            )
        )  # fmt: skip
    return Layer(tuple(rows), scarf.x, scarf.y)


def layers_with(layers: tuple[Layer, ...], look: Look) -> tuple[Layer, ...]:
    """A pose's layers, with a scarf when wrapped up."""
    if not look.scarf:
        return layers
    return (*layers, _within(_scarf_for(layers), layers))


def recoloured(frame: Frame, change: Mapping[RGBA, RGBA]) -> Frame:
    return Frame(
        frame.width, frame.height, tuple(change.get(p, p) if p else p for p in frame.pixels)
    )  # type: ignore[arg-type]


_WET_COLOURS: dict[RGBA, RGBA] = {}
for _key in PLUMAGE:
    _WET_COLOURS[PALETTE[_key]] = DAMP_PALETTE[_key]
    _WET_COLOURS[outline_for(PALETTE[_key])] = outline_for(DAMP_PALETTE[_key])


def dimmed(frame: Frame) -> Frame:
    return Frame(
        frame.width, frame.height, tuple(None if p is None else _dimmed(p) for p in frame.pixels)
    )


def frame_in(name: str, look: Look, frames: Mapping[str, Frame], custom: frozenset[str]) -> Frame:
    """Frame ``name`` with ``look`` on it. ``frames`` are the plain ones; ``custom``
    names those replaced from an Aseprite sheet."""
    if look == PLAIN:
        return frames[name]
    if (look.damp or look.scarf) and name in FRAME_LAYERS and name not in custom:
        frame = compose(
            (layer.shifted(PADDING, PADDING) for layer in layers_with(FRAME_LAYERS[name], look)),
            CANVAS_WIDTH,
            CANVAS_HEIGHT,
            DAMP_PALETTE if look.damp else PALETTE,
            outline_for,
        )
    elif look.damp:
        frame = recoloured(frames[name], _WET_COLOURS)
    else:
        frame = frames[name]
    return dimmed(frame) if look.dim else frame
