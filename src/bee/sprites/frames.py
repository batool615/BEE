"""Named frames assembled from art layers, plus the canvas geometry they share."""

from __future__ import annotations

from collections.abc import Callable, Mapping

from bee.sprites import art
from bee.sprites.compose import Frame, Layer, compose
from bee.sprites.palette import PALETTE, RGBA, outline_for

ART_WIDTH = 52
ART_HEIGHT = 40
"""Size of the grid the art in :mod:`bee.sprites.art` is drawn on."""

PADDING = 1
"""Clear border around the art so the generated outline is never clipped."""

CANVAS_WIDTH = ART_WIDTH + 2 * PADDING
CANVAS_HEIGHT = ART_HEIGHT + 2 * PADDING

GROUND_ROW = 28 + PADDING
"""Lowest row of the feet when perched. Rows below it only hold the flight downstroke."""

ANCHOR_COLUMN = 30 + PADDING
"""Column between the feet. The pet's x position refers to this column."""


FRAME_LAYERS: Mapping[str, tuple[Layer, ...]] = {
    **{name: (layer,) for name, layer in art.SIDE.items()},
    **{name: (layer,) for name, layer in art.TURN.items()},
}

FRONT_LAYERS: Mapping[str, tuple[Layer, ...]] = {n: (a,) for n, a in art.FRONT.items()}
"""Facing you."""

BACK_LAYERS: Mapping[str, tuple[Layer, ...]] = {n: (a,) for n, a in art.BACK.items()}

BRANCH_LAYERS: Mapping[str, tuple[Layer, ...]] = {
    name.replace("front_", "branch_"): (art.BRANCH_TAIL, *layers)
    for name, layers in FRONT_LAYERS.items()
}
"""The same poses sitting on the branch, the tip of her tail below it."""

LEDGE_LAYERS: Mapping[str, tuple[Layer, ...]] = {
    f"ledge_{name}": (layer,) for name, layer in art.LEDGE.items()
}
"""Side-on poses sitting on something thin (your pointer, a window's top edge)."""

FRAME_LAYERS = {
    **FRAME_LAYERS,
    **FRONT_LAYERS,
    **BRANCH_LAYERS,
    **BACK_LAYERS,
    **LEDGE_LAYERS,
}


def build_frames(
    palette: Mapping[str, RGBA] = PALETTE,
    outline: Callable[[RGBA], RGBA] | None = outline_for,
) -> dict[str, Frame]:
    """Render every frame in :data:`FRAME_LAYERS`."""
    return {
        name: compose(
            (layer.shifted(PADDING, PADDING) for layer in layers),
            CANVAS_WIDTH,
            CANVAS_HEIGHT,
            palette,
            outline,
        )
        for name, layers in FRAME_LAYERS.items()
    }
