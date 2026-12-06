"""Flowers on the desktop, the nectar in them, and the honey made from it.

Every so often a flower grows along the bottom of BEE's screen. She visits,
sips its nectar into her pouch, carries it home, and the hive slowly turns it
into jars of honey. A flower with nothing left wilts away.

Pure Python: no Qt.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from bee.sprites.flowers import KINDS

if TYPE_CHECKING:
    from bee.behavior.context import Context

MAX_FLOWERS = 4
SIPS = 3
"""Sips of nectar in a new flower."""
POUCH = 3
"""Sips BEE can carry at once."""
BLOOM_SECONDS = 2.0
WILT_SECONDS = 3.0
LASTS = 600.0
"""Seconds an unvisited flower stays."""
SIPS_PER_JAR = 3
"""Sips of nectar that make one jar of honey."""
SECONDS_PER_SIP = 40.0
"""How long the hive takes to turn one sip into honey."""
MAX_HONEY = 99


@dataclass
class Flower:
    x: float
    y: float
    """Screen position of the foot of its stem."""
    kind: int = 0
    nectar: int = SIPS
    age: float = 0.0
    grown: float = 0.0
    """0 (a shoot, or wilted away) to 1 (in full bloom)."""

    @property
    def wilting(self) -> bool:
        return self.nectar <= 0 or self.age >= LASTS

    @property
    def ready(self) -> bool:
        return self.grown >= 1.0 and not self.wilting


@dataclass
class Garden:
    flowers: list[Flower] = field(default_factory=list)
    pouch: int = 0
    """Sips of nectar BEE is carrying."""
    nectar: int = 0
    """Sips delivered to the hive, waiting to become honey."""
    honey: int = 0
    """Jars of honey in store."""
    made: int = 0
    """Jars ever made."""
    comb: int = 0
    """Sips already worked into the jar being filled."""
    _working: float = 0.0
    _next: float | None = None

    def update(self, ctx: Context, dt: float, *, busy: Flower | None = None) -> None:
        """``busy``: the flower BEE is on or heading for, which won't wilt yet."""
        cfg = ctx.config
        if self._next is None:
            self._next = ctx.rng.uniform(*cfg.flower_every) / 4  # the first comes soon
        self._next -= dt
        if self._next <= 0 and ctx.flowers_on:
            self._next = ctx.rng.uniform(*cfg.flower_every)
            self.plant(ctx)
        for flower in self.flowers:
            flower.age += dt
            if flower.wilting and flower is not busy:
                flower.grown -= dt / WILT_SECONDS
            else:
                flower.grown = min(1.0, flower.grown + dt / BLOOM_SECONDS)
        self.flowers = [f for f in self.flowers if f.grown > 0 or not f.wilting]
        self._make_honey(dt)

    def _make_honey(self, dt: float) -> None:
        if self.nectar <= 0 or self.honey >= MAX_HONEY:
            self._working = 0.0
            return
        self._working += dt
        while self._working >= SECONDS_PER_SIP and self.nectar > 0:
            self._working -= SECONDS_PER_SIP
            self.nectar -= 1
            self.comb += 1
            if self.comb >= SIPS_PER_JAR:
                self.comb = 0
                self.honey += 1
                self.made += 1

    def plant(self, ctx: Context) -> Flower | None:
        """A new flower somewhere along the ground, clear of the others and the hive."""
        if len(self.flowers) >= MAX_FLOWERS:
            return None
        area, cfg = ctx.area(), ctx.config
        lo, hi = area.left + ctx.margin, area.right - ctx.margin
        taken = [f.x for f in self.flowers]
        if ctx.hive is not None:
            taken.append(ctx.hive.x)
        x = ctx.rng.uniform(lo, hi)
        for _ in range(20):
            if all(abs(x - other) >= cfg.px(34) for other in taken):
                break
            x = ctx.rng.uniform(lo, hi)
        flower = Flower(x, area.bottom, ctx.rng.randrange(len(KINDS)))
        self.flowers.append(flower)
        return flower

    def sip(self, flower: Flower) -> bool:
        """Take one sip into the pouch. False if she can't."""
        if flower.nectar <= 0 or self.pouch >= POUCH:
            return False
        flower.nectar -= 1
        self.pouch += 1
        return True

    def deliver(self) -> int:
        """Empty the pouch into the hive; how many sips that was."""
        sips, self.pouch = self.pouch, 0
        self.nectar += sips
        return sips

    def take_honey(self) -> bool:
        if self.honey <= 0:
            return False
        self.honey -= 1
        return True


def to_json(garden: Garden) -> dict:
    return {
        "pouch": garden.pouch,
        "nectar": garden.nectar,
        "honey": garden.honey,
        "made": garden.made,
        "comb": garden.comb,
        "flowers": [
            {"x": round(f.x, 1), "kind": f.kind, "nectar": f.nectar, "age": round(f.age, 1)}
            for f in garden.flowers
            if not f.wilting
        ],
    }
