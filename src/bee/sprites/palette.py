"""BEE's colours, and those of the things round her."""

RGBA = tuple[int, int, int, int]

TRANSPARENT = "."
"""Leaves the pixel underneath untouched."""

ERASE = "_"
"""Clears the pixel underneath, so a layer can cut into the layers below it."""


def _rgb(hex_code: str) -> RGBA:
    value = int(hex_code.lstrip("#"), 16)
    return (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF, 0xFF


PALETTE: dict[str, RGBA] = {
    # Plumage.
    "W": _rgb("#fcf7ef"),  # white face mask
    "P": _rgb("#f7f0e6"),  # pale wing patch
    "L": _rgb("#efe4d6"),  # light fawn: head, chest
    "B": _rgb("#dbc9ba"),  # mid fawn: body
    "S": _rgb("#baa5a0"),  # shadow, shifted towards mauve
    "C": _rgb("#cbac94"),  # cinnamon coverts
    "D": _rgb("#a08076"),  # cinnamon primaries
    "T": _rgb("#d6c4b6"),  # tail
    "t": _rgb("#aa9187"),  # tail shadow
    # Bare parts.
    "K": _rgb("#2a1c22"),  # eye
    "Q": _rgb("#ff9db0"),  # tongue tip
    "q": _rgb("#d4607a"),  # tongue
    "F": _rgb("#4a332a"),  # feet
    # BEE: honey yellows, soft black stripes, glassy wings, rosy cheeks.
    "1": _rgb("#ffc928"),  # yellow
    "2": _rgb("#e89a12"),  # yellow in shadow
    "3": _rgb("#ffe27a"),  # yellow, lit and fuzzy
    "4": _rgb("#35261f"),  # stripe, antennae
    "5": _rgb("#5a4334"),  # stripe, lit
    "6": _rgb("#e4f6ff"),  # wing
    "7": _rgb("#a9d4ee"),  # wing vein and shade
    "8": _rgb("#ff8f8f"),  # blush
    # Scenery: the branch's bark and leaves.
    "O": _rgb("#a8876c"),  # bark, lit upper surface
    "N": _rgb("#8b6b55"),  # bark
    "n": _rgb("#634a3c"),  # bark shadow
    "Y": _rgb("#aecb8f"),  # leaf, lit side
    "V": _rgb("#86a86e"),  # leaf
    "v": _rgb("#5f8052"),  # leaf shadow
    # The hive: brass bars, and the iron chain and bracket it hangs from.
    "G": _rgb("#d4b06a"),  # brass
    "g": _rgb("#a07f3f"),  # brass in shadow
    "h": _rgb("#efd99a"),  # brass highlight
    "M": _rgb("#a3a3ab"),  # iron
    "m": _rgb("#66666e"),  # iron in shadow
    # Food: sunflower seeds, black with pale stripes (the black is the eye colour, K).
    "k": _rgb("#d9d2c4"),  # seed stripe
    # Water (his bath, droplets) and autumn leaves.
    "A": _rgb("#b4e0f2"),  # water, lit
    "a": _rgb("#78bcdb"),  # water
    "E": _rgb("#e39a48"),  # autumn leaf
    "e": _rgb("#b8642e"),  # autumn leaf in shadow
    # His bath dish: glazed ceramic.
    "U": _rgb("#e2e7ec"),  # glaze, lit
    "u": _rgb("#a6b0bc"),  # glaze in shadow
    # His winter scarf: red wool, knitted in ribs.
    "R": _rgb("#c4524b"),  # wool
    "r": _rgb("#97393a"),  # wool in the rib
}


def outline_for(neighbour: RGBA) -> RGBA:
    """Outline colour for an edge next to ``neighbour``: a dark, mauve-shifted shade of it.

    Edges take their colour from what they border instead of one flat line
    colour, so the pink beak gets a rosy edge and the white face a soft grey one.
    """
    r, g, b, _ = neighbour
    return int(r * 0.42) + 10, int(g * 0.34) + 8, int(b * 0.38) + 14, 0xFF
