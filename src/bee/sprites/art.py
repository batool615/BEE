"""BEE's pixel art: a round little honeybee, painted from simple shapes.

Original artwork for BEE. Rather than hand-typed grids, each pose is painted by
the functions here from ellipses and lines on a 52x40 grid, so every pose shares
the same proportions and a change to the bee changes all of them at once. The
result is still a plain :class:`~bee.sprites.compose.Layer` of palette keys; the
dark outline is generated afterwards by :func:`~bee.sprites.compose.compose`.

Side views face right, her feet on row 28 and the gap between them at column 30.
Front and back views are symmetric about column 30.
"""

from __future__ import annotations

import math

from bee.sprites.compose import Layer

WIDTH, HEIGHT = 52, 39
FEET_ROW = 28
MIDDLE = 30


class _Grid:
    def __init__(self) -> None:
        self.cells: dict[tuple[int, int], str] = {}

    def dot(self, x: float, y: float, key: str) -> None:
        x, y = round(x), round(y)
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            self.cells[x, y] = key

    def line(self, x0: float, y0: float, x1: float, y1: float, key: str) -> None:
        steps = max(1, round(max(abs(x1 - x0), abs(y1 - y0))))
        for i in range(steps + 1):
            self.dot(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps, key)

    def ellipse(self, cx, cy, rx, ry, paint, angle: float = 0.0, rim: str | None = None) -> None:
        """Fill an ellipse. ``paint`` is a key, or a function of (x, y) giving one.
        ``rim`` edges it where it overlaps something already painted."""
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        reach = int(max(rx, ry)) + 1

        def inside(x: int, y: int) -> bool:
            dx, dy = x - cx, y - cy
            u, v = dx * c + dy * s, -dx * s + dy * c
            return (u / rx) ** 2 + (v / ry) ** 2 <= 1.04

        points = [
            (x, y)
            for y in range(int(cy) - reach, int(cy) + reach + 2)
            for x in range(int(cx) - reach, int(cx) + reach + 2)
            if inside(x, y)
        ]
        edge = set()
        if rim is not None:
            for x, y in points:
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if not inside(nx, ny) and (nx, ny) in self.cells:
                        edge.add((x, y))
        for x, y in points:
            self.dot(x, y, rim if (x, y) in edge else paint(x, y) if callable(paint) else paint)

    def layer(self) -> Layer:
        rows = tuple(
            "".join(self.cells.get((x, y), ".") for x in range(WIDTH)) for y in range(HEIGHT)
        )
        return Layer(rows)


# --- Parts --------------------------------------------------------------------


def _wing(g: _Grid, cx, cy, rx, ry, angle, far: bool = False) -> None:
    g.ellipse(cx, cy, rx, ry, "7" if far else "6", angle, rim="7")
    if not far:
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        long, a, b = (rx, c, s) if rx >= ry else (ry, -s, c)
        g.line(
            cx - a * long * 0.5, cy - b * long * 0.5, cx + a * long * 0.4, cy + b * long * 0.4, "7"
        )


# (cx, cy, rx, ry, angle) of the near wing in side view, for each beat.
_BEATS = {
    "up": (26, 9, 3.8, 8.0, -18),
    "level": (20, 11.5, 9.5, 3.8, 22),
    "down": (23, 24, 8.5, 3.6, -34),
    "recover": (22, 14, 9.0, 3.4, -4),
    "half": (22, 11, 7.0, 3.8, 34),
    "folded": (21, 14.5, 8.0, 3.2, 12),
}


def _antennae(g: _Grid, x: float, y: float, style: str) -> None:
    """Two feelers from the top of a side-on head centred on ``(x, y)``."""
    tips = {
        "normal": ((-4, -11), (6, -11)),
        "up": ((-2, -12), (3, -12)),
        "flat": ((-9, -8), (-4, -10)),
        "forward": ((1, -11), (9, -9)),
        "cocked": ((-6, -9), (5, -12)),
        "droop": ((-8, -6), (9, -6)),
    }[style]
    for root, (tx, ty) in zip((-2, 2), tips, strict=True):
        mx, my = (root + tx) / 2, y - 9 if ty < -8 else y - 8
        g.line(x + root, y - 6, x + mx, my, "4")
        g.line(x + mx, my, x + tx, y + ty, "4")
        g.ellipse(x + tx, y + ty, 1.1, 1.1, "4")


def _eye(g: _Grid, x: int, y: int, style: str) -> None:
    """An eye whose top-left pixel is ``(x, y)``, 3 wide and 4 tall when open."""
    if style == "open":
        for dy in range(4):
            for dx in range(3):
                if not (dy in (0, 3) and dx in (0, 2)):
                    g.dot(x + dx, y + dy, "K")
        g.dot(x + 1, y + 1, "W")
    elif style == "wide":
        for dy in range(-1, 4):
            for dx in range(3):
                if not (dy in (-1, 3) and dx in (0, 2)):
                    g.dot(x + dx, y + dy, "K")
        g.dot(x + 1, y, "W")
        g.dot(x + 2, y, "W")
    elif style == "closed":
        g.line(x, y + 2, x + 2, y + 2, "K")
    elif style == "happy":  # ^
        g.dot(x, y + 2, "K")
        g.dot(x + 1, y + 1, "K")
        g.dot(x + 2, y + 2, "K")
    elif style == "angry":
        g.line(x, y, x + 2, y + 1, "K")
        g.line(x, y + 2, x + 2, y + 2, "K")
        g.line(x, y + 3, x + 2, y + 3, "K")


def _legs(g: _Grid, style: str, hip: float) -> None:
    """Three little legs a side, shown as three. Standing, the feet are on the
    ground row whatever height the body is at."""
    if style in ("stand", "back", "front"):
        offsets = {"stand": (0, 0, 0), "back": (-2, 0, -1), "front": (2, 0, 1)}[style]
        for x, dx in zip((22, 28, 33), offsets, strict=True):
            lifted = 1 if style != "stand" and dx < 0 else 0
            g.line(x, hip, x + dx, FEET_ROW - lifted, "F")
            g.dot(x + dx + 1, FEET_ROW - lifted, "F")
    else:
        slant = {"tucked": (-2, 2), "dangle": (0, 4), "kick_f": (3, 3), "kick_b": (-3, 3)}[style]
        for x in (24, 29, 33):
            g.line(x, hip, x + slant[0], hip + slant[1], "F")


def _side(
    *,
    bob: int = 0,
    head: tuple[int, int] = (0, 0),
    eyes: str = "open",
    antennae: str = "normal",
    wings: str = "folded",
    legs: str = "stand",
    mouth: str = "smile",
    puff: float = 0.0,
    droop: int = 0,
    face: str = "side",
) -> Layer:
    g = _Grid()
    beat = _BEATS[wings]
    # The far wing, peeking out behind the near one.
    _wing(g, beat[0] + 5, beat[1] + (bob - 1), beat[2] * 0.85, beat[3] * 0.85, beat[4], far=True)
    _legs(g, legs, 24 + bob)

    ax, ay = 22 - puff / 2, 20 + bob + droop
    g.dot(ax - 10 - puff, ay + 1 + droop, "4")  # the sting, tiny and harmless
    g.dot(ax - 9 - puff, ay + 1 + droop, "4")
    g.dot(ax - 9 - puff, ay + droop, "4")

    def stripes(x: int, y: int) -> str:
        offset = x - ax + (y - ay) * (y - ay) / 18
        black = -5.5 <= offset < -2.5 or 0.5 <= offset < 3.5
        if black:
            return "5" if y <= ay - 3 else "4"
        return "3" if y <= ay - 3 else "2" if y >= ay + 3 else "1"

    g.ellipse(ax, ay, 8.5 + puff, 6.5 + puff, stripes, rim="2")
    g.ellipse(
        29, 20 + bob, 5 + puff, 5 + puff,
        lambda x, y: "3" if (x + y) % 3 == 0 or y < 19 + bob else "1", rim="2",
    )  # fmt: skip

    hx, hy = 36 + head[0], 17 + bob + head[1]
    g.ellipse(hx, hy, 7.6, 7.2, lambda x, y: "3" if y < hy - 3 else "1", rim="2")
    if face == "side":
        _eye(g, hx + 2, hy - 2, eyes)
        g.line(hx - 2, hy + 2, hx - 1, hy + 2, "8")
        if mouth == "smile":
            g.dot(hx + 3, hy + 4, "4")
            g.dot(hx + 4, hy + 3, "4")
        elif mouth == "open":
            for dx, dy in ((3, 3), (4, 3), (3, 4), (4, 4)):
                g.dot(hx + dx, hy + dy, "4")
            g.dot(hx + 3, hy + 4, "q")
    elif face == "turned":  # looking out at you
        _eye(g, hx - 3, hy - 2, eyes)
        _eye(g, hx + 2, hy - 2, eyes)
        g.dot(hx, hy + 3, "4")
        g.dot(hx + 1, hy + 3, "4")
        g.dot(hx - 5, hy + 2, "8")
        g.dot(hx + 6, hy + 2, "8")
    _antennae(g, hx, hy, antennae)
    # Near wing last: it lies over her back.
    _wing(g, beat[0], beat[1] + bob, beat[2], beat[3], beat[4])
    return g.layer()


def _sip(head: tuple[int, int], bob: int = 0) -> Layer:
    """Head down, tongue out to the drop on the ground."""
    base = _side(head=head, bob=bob, eyes="happy", antennae="forward", mouth="none")
    g = _Grid()
    hx, hy = 36 + head[0], 17 + bob + head[1]
    g.line(hx + 4, hy + 4, 46, 27, "q")
    g.dot(46, 27, "Q")
    g.dot(45, 27, "Q")
    return _over(base, g.layer())


def _over(under: Layer, top: Layer) -> Layer:
    rows = tuple(
        "".join(a if b == "." else b for a, b in zip(r1, r2, strict=True))
        for r1, r2 in zip(under.rows, top.rows, strict=True)
    )
    return Layer(rows)


def _front(
    *,
    bob: int = 0,
    head: tuple[int, int] = (0, 0),
    eyes: str = "open",
    antennae: str = "normal",
    wings: str = "rest",
    mouth: str = "smile",
    puff: float = 0.0,
    legs: str = "stand",
    back: bool = False,
    peek: bool = False,
) -> Layer:
    g = _Grid()
    cx = MIDDLE
    wing = {
        "rest": (9.5, 19, 5.5, 3.6, 25),
        "up": (9.5, 9, 3.8, 8.0, 38),
        "down": (10.5, 25, 7.5, 3.4, -28),
        "out": (11, 16, 8.0, 3.8, 6),
    }[wings]
    dx, wy, rx, ry, angle = wing
    for side in (-1, 1):
        _wing(g, cx + side * dx, wy + bob, rx, ry, angle * side)
    for side in (-1, 1):
        if legs == "stand":
            g.line(cx + side * 3, 24 + bob, cx + side * 3, FEET_ROW, "F")
            g.dot(cx + side * 4, FEET_ROW, "F")
        else:
            g.line(cx + side * 3, 25 + bob, cx + side * 4, 29 + bob, "F")

    def stripes(x: int, y: int) -> str:
        band = y - (22 + bob) + (x - cx) * (x - cx) / 22
        return "4" if 0 <= band < 2 or 3.5 <= band < 5.5 else "1"

    g.ellipse(cx, 22 + bob, 7 + puff, 5.5 + puff / 2, stripes, rim="2")

    hx, hy = cx + head[0], 15 + bob + head[1]
    g.ellipse(hx, hy, 8.5 + puff / 2, 7.5, lambda x, y: "3" if y < hy - 3 else "1", rim="2")
    if not back:
        for side in (-1, 1):
            _eye(g, hx + side * 4 - 1, hy - 2, eyes)
            g.line(hx + side * 5, hy + 3, hx + side * 6, hy + 3, "8")
        if mouth == "smile":
            for px, py in ((-1, 3), (0, 4), (1, 3)):
                g.dot(hx + px, hy + py, "4")
        elif mouth == "open":
            g.ellipse(hx, hy + 4, 1.4, 1.4, "4")
            g.dot(hx, hy + 5, "q")
    else:
        g.ellipse(hx, hy + 1, 4, 2, "3")
        if peek:
            _eye(g, hx - 8, hy - 1, "open")

    spread = {"normal": (7, -12), "up": (4, -13), "flat": (11, -8), "droop": (11, -5),
              "cocked": (8, -12), "left": (6, -12), "right": (6, -12)}[antennae]  # fmt: skip
    lean = {"left": -2, "right": 2}.get(antennae, 0)
    for side in (-1, 1):
        tx, ty = hx + side * spread[0] + lean, hy + spread[1]
        if antennae == "cocked" and side < 0:
            ty += 3
        g.line(hx + side * 3, hy - 7, tx, ty, "4")
        g.ellipse(tx, ty, 1.1, 1.1, "4")
    return g.layer()


def _stinger_below() -> Layer:
    """Sitting on the branch, the tip of her tail shows below it."""
    g = _Grid()
    g.ellipse(MIDDLE, 29, 3, 2.5, "4")
    g.line(MIDDLE - 2, 29, MIDDLE + 2, 29, "1")
    g.dot(MIDDLE, 32, "4")
    return g.layer()


def _mirror(layer: Layer) -> Layer:
    return layer.mirrored(MIDDLE)


# --- Side poses ----------------------------------------------------------------

SIDE: dict[str, Layer] = {
    "perch": _side(),
    "blink": _side(eyes="closed"),
    "alert": _side(eyes="wide", antennae="up", wings="half", mouth="open"),
    "step_back": _side(bob=-1, legs="back"),
    "step_front": _side(bob=-1, legs="front", antennae="forward"),
    # Grooming: washing her face with her head down, antennae pulled forward.
    "preen_a": _side(head=(0, 2), antennae="forward", eyes="closed"),
    "preen_b": _side(head=(-1, 3), antennae="droop", eyes="happy", wings="half"),
    "sleep": _side(bob=2, head=(0, 1), eyes="closed", antennae="droop", puff=0.5, mouth="none"),
    "held": _side(legs="dangle", eyes="wide", antennae="up", mouth="open"),
    "held_blink": _side(legs="dangle", eyes="closed", antennae="up", mouth="open"),
    "held_kick_a": _side(legs="kick_f", eyes="wide", antennae="up"),
    "held_kick_b": _side(legs="kick_b", eyes="wide", antennae="up"),
    "held_look": _side(legs="dangle", head=(0, 2), antennae="forward"),
    "held_flick": _side(legs="dangle", wings="half", antennae="up"),
    "shake_a": _side(puff=1, face="turned", antennae="cocked", wings="half", eyes="closed"),
    "shake_mid": _side(puff=1, antennae="up", wings="folded", eyes="closed"),
    "shake_b": _side(puff=1, antennae="flat", wings="up", eyes="closed"),
    "petted_a": _side(puff=1, eyes="happy", antennae="flat"),
    "petted_b": _side(puff=1, head=(0, 1), eyes="happy", antennae="droop"),
    "puffed": _side(puff=1.5, antennae="flat"),
    "puffed_blink": _side(puff=1.5, antennae="flat", eyes="closed"),
    "stretch_a": _side(head=(0, -2), wings="up", antennae="up", eyes="closed", mouth="open"),
    "stretch_b": _side(head=(1, -2), wings="level", antennae="cocked", eyes="closed"),
    "crouch": _side(bob=2, head=(1, 0), antennae="forward", eyes="wide"),
    "pounce": _side(bob=-1, head=(1, 1), legs="kick_f", wings="up", antennae="forward"),
    "bob_fwd": _side(head=(0, 1), antennae="forward", eyes="happy"),
    "bob": _side(head=(0, 2), antennae="droop", eyes="happy"),
    "grip": _side(head=(-1, 1), wings="half", antennae="up", eyes="wide"),
    "whistle_a": _side(head=(0, -1), eyes="happy", antennae="up", mouth="open", wings="half"),
    "whistle_b": _side(head=(0, -1), eyes="happy", antennae="cocked"),
    "listen_turn": _side(face="turned", antennae="up"),
    "listen_cock": _side(face="turned", head=(1, 1), antennae="cocked"),
    "talk_a": _side(mouth="open", antennae="up"),
    "talk_b": _side(antennae="up"),
    "hop": _side(bob=-2, legs="dangle", wings="up", antennae="up", eyes="happy"),
    "splash_a": _side(bob=1, head=(0, 3), wings="up", puff=1, eyes="happy", antennae="forward"),
    "splash_b": _side(bob=1, head=(0, 4), wings="level", puff=1, eyes="closed", antennae="droop"),
    "peck_down": _side(head=(1, 4), antennae="forward", eyes="open"),
    "peck_low": _sip((1, 6)),
    "chew_a": _side(mouth="open", eyes="happy"),
    "chew_b": _side(eyes="happy"),
    "wings_up": _side(wings="up", legs="tucked"),
    "wings_level": _side(wings="level", legs="tucked"),
    "wings_down": _side(bob=-1, wings="down", legs="tucked"),
    "wings_recover": _side(wings="recover", legs="tucked"),
    "startle_up": _side(wings="up", legs="dangle", eyes="wide", antennae="up", mouth="open"),
    "startle_level": _side(wings="level", legs="dangle", eyes="wide", antennae="up"),
    "startle_down": _side(bob=-1, wings="down", legs="dangle", eyes="wide", antennae="up"),
    "startle_recover": _side(wings="recover", legs="dangle", eyes="wide", antennae="up"),
    # Hovering on the spot: the wings blur while she rides up and down.
    "hover_a": _side(wings="up", legs="dangle"),
    "hover_b": _side(bob=-1, wings="level", legs="dangle"),
    "hover_c": _side(bob=-2, wings="down", legs="dangle"),
    "hover_d": _side(bob=-1, wings="recover", legs="dangle"),
    # Overjoyed: little jumps, wings out, eyes shut in a grin.
    "happy_a": _side(bob=-3, legs="dangle", wings="up", eyes="happy", antennae="up", mouth="open"),
    "happy_b": _side(wings="level", eyes="happy", antennae="cocked", mouth="open"),
}

# --- Front and back --------------------------------------------------------------

FRONT: dict[str, Layer] = {
    "front_perch": _front(),
    "front_blink": _front(eyes="closed"),
    "front_look_l": _front(head=(-1, 0), antennae="left"),
    "front_look_r": _front(head=(1, 0), antennae="right"),
    "front_alert": _front(eyes="wide", antennae="up", wings="out"),
    "front_preen_a": _front(head=(-2, 2), eyes="closed", antennae="left"),
    "front_preen_b": _front(head=(2, 2), eyes="closed", antennae="right"),
    "front_fluff_a": _front(puff=1.5, wings="out", antennae="left", eyes="angry"),
    "front_fluff_b": _front(puff=1.5, wings="up", antennae="right", eyes="angry"),
    "front_petted_a": _front(puff=1, eyes="happy", antennae="flat"),
    "front_petted_b": _front(puff=1, head=(0, 1), eyes="happy", antennae="droop"),
    "front_bob": _front(head=(0, 2), eyes="happy"),
    "front_whistle_a": _front(eyes="happy", mouth="open", antennae="up", wings="out"),
    "front_peck": _front(head=(0, 4), eyes="closed", antennae="flat"),
    "front_chew": _front(mouth="open", eyes="happy"),
    "front_sleep": _front(bob=1, head=(0, 2), puff=1, eyes="closed", antennae="droop"),
}

BACK: dict[str, Layer] = {
    "sulk": _front(back=True, antennae="droop"),
    "sulk_peek": _front(back=True, antennae="flat", peek=True, head=(-1, 0)),
    "sulk_huff": _front(back=True, puff=1.5, antennae="up", wings="out"),
}

TURN: dict[str, Layer] = {
    "turn_up": _front(wings="up", legs="tucked"),
    "turn_down": _front(wings="down", legs="tucked"),
}

BRANCH_TAIL = _stinger_below()

LEDGE: dict[str, Layer] = {
    "perch": _side(droop=1),
    "blink": _side(droop=1, eyes="closed"),
    "alert": _side(droop=1, eyes="wide", antennae="up", wings="half", mouth="open"),
    "sleep": _side(droop=1, bob=2, head=(0, 1), eyes="closed", antennae="droop", mouth="none"),
    "grip": _side(droop=1, head=(-1, 1), wings="half", antennae="up", eyes="wide"),
    "whistle_a": _side(droop=1, head=(0, -1), eyes="happy", antennae="up", mouth="open"),
    "whistle_b": _side(droop=1, head=(0, -1), eyes="happy", antennae="cocked"),
    "preen_a": _side(droop=1, head=(0, 2), antennae="forward", eyes="closed"),
    "preen_b": _side(droop=1, head=(-1, 3), antennae="droop", eyes="happy"),
    "shake_a": _side(droop=1, puff=1, face="turned", antennae="cocked", eyes="closed"),
    "shake_mid": _side(droop=1, puff=1, antennae="up", eyes="closed"),
    "shake_b": _side(droop=1, puff=1, antennae="flat", wings="up", eyes="closed"),
    "petted_a": _side(droop=1, puff=1, eyes="happy", antennae="flat"),
    "petted_b": _side(droop=1, puff=1, head=(0, 1), eyes="happy", antennae="droop"),
    "bob_fwd": _side(droop=1, head=(0, 1), antennae="forward", eyes="happy"),
    "bob": _side(droop=1, head=(0, 2), antennae="droop", eyes="happy"),
}

__all__ = ["BACK", "BRANCH_TAIL", "FRONT", "LEDGE", "SIDE", "TURN", "_mirror"]
