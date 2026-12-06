"""BEE's beehive, and where it ends up.

The hive stays on the desktop and is moved by dragging it. Let go near the top of
the screen and it hangs from a rope, swinging a little before it settles; near a
side edge and it sits on a shelf fixed to that edge; anywhere else it falls to
the ground. BEE rests on its landing board, so wherever the hive goes while
she's home, she goes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from bee.sprites.hive import FLOOR, HIVE_HEIGHT, HIVE_WIDTH, SHELF_HEIGHT, SHELF_WIDTH

if TYPE_CHECKING:
    from bee.behavior.context import Context
    from bee.world import Area

BELOW_FLOOR = HIVE_HEIGHT - FLOOR
"""Art rows from the tray's top surface down to the bottom of the hive."""


@dataclass
class Hive:
    x: float
    """Screen x of the hive's centre line, where BEE's anchor is."""
    y: float
    """Screen y of the tray's top surface, where his feet rest."""
    mount: str = "falling"
    """``"ground"``, ``"chain"``, ``"shelf"``, ``"held"`` (being dragged) or ``"falling"``."""
    side: int = 0
    """For a shelf: -1 on the left edge of the screen, +1 on the right."""
    vx: float = 0.0
    vy: float = 0.0
    sway: float = 0.0
    """Hanging: how far the hive has swung sideways from under the chain's top."""
    sway_speed: float = 0.0
    pivot: tuple[float, float] | None = None
    """Hanging: where the chain is fixed, on the top edge of the screen."""
    events: list[str] = field(default_factory=list)
    """What happened to the hive since BEE last looked: ``"bump"``, ``"hung"``, ``"shelved"``."""
    _grab: tuple[float, float] = (0.0, 0.0)
    _last_held: tuple[float, float] | None = None

    @property
    def shown_x(self) -> float:
        """Where the hive is drawn, swing included."""
        return self.x + self.sway

    def top(self, ctx: Context) -> float:
        """Screen y of the top of the hook."""
        return self.y - ctx.config.px(FLOOR)

    def take_events(self) -> list[str]:
        events, self.events = self.events, []
        return events

    # --- Dragging ------------------------------------------------------------

    def grab(self, x: float, y: float) -> None:
        self._grab = (self.x - x, self.y - y)
        self.mount, self.sway, self.sway_speed, self.pivot = "held", 0.0, 0.0, None
        self.vx = self.vy = 0.0
        self._last_held = None

    def drag(self, x: float, y: float, ctx: Context) -> None:
        """Follow the mouse, but stay whole on the screen: it stops at the edges
        rather than sliding off them."""
        if self.mount != "held":
            return
        dx, dy = self._grab
        x, y = x + dx, y + dy
        cfg = ctx.config
        area = ctx.world.area_at(x, y - cfg.px(FLOOR / 2))
        half = cfg.px(HIVE_WIDTH / 2)
        self.x = min(max(x, area.left + half), area.right - half)
        self.y = min(max(y, area.top + cfg.px(FLOOR)), area.bottom - cfg.px(BELOW_FLOOR))

    def release(self, ctx: Context) -> None:
        """Let go: hang it from the top, stand it on a side shelf, or let it fall."""
        if self.mount != "held":
            return
        cfg, area = ctx.config, self._area(ctx)
        half = cfg.px(HIVE_WIDTH / 2)
        self.x = min(max(self.x, area.left + half), area.right - half)
        if self.top(ctx) - area.top <= cfg.px(cfg.hive_hang_reach):
            self._hang(ctx, area)
        elif not self.shelf_fits(ctx, area):
            self.mount = "falling"  # too near the floor for a shelf under it
            self.vy = max(self.vy, 0.0)
        elif self.x - half - area.left <= cfg.px(cfg.hive_shelf_reach):
            self._shelve(ctx, area, side=-1)
        elif area.right - (self.x + half) <= cfg.px(cfg.hive_shelf_reach):
            self._shelve(ctx, area, side=1)
        else:
            self.mount = "falling"
            self.vy = max(self.vy, 0.0)

    def _hang(self, ctx: Context, area: Area) -> None:
        cfg = ctx.config
        self.mount, self.pivot = "chain", (self.x, area.top)
        self.y = max(self.y, area.top + cfg.px(cfg.hive_min_chain + FLOOR))
        # Swing off with some of the speed it was let go at.
        limit = cfg.px(80)
        self.sway, self.sway_speed = 0.0, min(max(self.vx * 0.5, -limit), limit) or cfg.px(25)
        self.events.append("hung")

    def shelf_fits(self, ctx: Context, area: Area) -> bool:
        """Is there room on screen for a shelf under the tray? Too near the floor,
        the shelf would hang off the bottom edge (and get pushed up into the hive)."""
        return self.y + ctx.config.px(BELOW_FLOOR + SHELF_HEIGHT + 1) <= area.bottom

    def _shelve(self, ctx: Context, area: Area, side: int) -> None:
        cfg = ctx.config
        self.mount, self.side = "shelf", side
        inset = cfg.px(SHELF_WIDTH / 2 + 1)
        self.x = area.left + inset if side < 0 else area.right - inset
        self.events.append("shelved")

    # --- Each tick ---------------------------------------------------------------

    def update(self, ctx: Context, dt: float) -> None:
        cfg = ctx.config
        if self.mount == "held":
            if self._last_held is not None and dt > 0:
                self.vx = (self.x - self._last_held[0]) / dt
                self.vy = (self.y - self._last_held[1]) / dt
            self._last_held = (self.x, self.y)
        elif self.mount == "falling":
            self.vy = min(self.vy + cfg.px(cfg.gravity) * dt, cfg.px(400))
            self.y += self.vy * dt
            ground = self._area(ctx).bottom - cfg.px(BELOW_FLOOR)
            if self.y >= ground:
                self.y, self.vy, self.mount = ground, 0.0, "ground"
                self.events.append("bump")
        elif self.mount == "chain":
            # A damped pendulum, small enough to treat as a sideways spring.
            k, c = cfg.hive_swing_stiffness, cfg.hive_swing_damping
            self.sway_speed += (-k * self.sway - c * self.sway_speed) * dt
            self.sway += self.sway_speed * dt
        elif self.mount == "ground":
            self.y = self._area(ctx).bottom - cfg.px(BELOW_FLOOR)  # follows the desktop

    def _area(self, ctx: Context) -> Area:
        return ctx.world.area_at(self.x, self.y - ctx.config.px(4))


def at_corner(ctx: Context) -> Hive:
    """A new hive standing near the right-hand end of her screen."""
    area, cfg = ctx.area(), ctx.config
    x = area.right - cfg.px(HIVE_WIDTH / 2 + 24)
    return Hive(x=x, y=area.bottom - cfg.px(BELOW_FLOOR), mount="ground")
