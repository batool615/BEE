"""Energy and happiness.

BEE's four needs are fullness (:mod:`bee.behavior.food`), friendship
(:mod:`bee.behavior.bond`) and these two, both from 0 to 1. Working drains her
energy and resting restores it, fastest at home in the hive. Happiness drifts
towards how comfortable she is (fed and rested), and good moments lift it.

Pure Python: no Qt.
"""

from __future__ import annotations

from dataclasses import dataclass

DRAIN = 0.012
"""Energy a minute for each unit of effort: about 40 minutes of steady flying."""
NAP_GAIN, HIVE_GAIN = 0.12, 0.2
"""Energy a minute, asleep outside and resting at home."""
TIRED = 0.2
"""Below this she heads home to rest."""
RESTED = 0.85
"""At least this before she sets out again by herself."""
SETTLE = 0.03
"""Happiness a minute drifting towards her comfort."""
PETTING = 0.01
"""Happiness a second while being petted."""


@dataclass
class Needs:
    energy: float = 1.0
    happiness: float = 0.7

    def update(
        self,
        dt: float,
        *,
        effort: float,
        asleep: bool,
        at_home: bool,
        petted: bool,
        fullness: float,
    ) -> None:
        if at_home:
            self.energy += HIVE_GAIN / 60 * dt
        elif asleep:
            self.energy += NAP_GAIN / 60 * dt
        else:
            self.energy -= DRAIN / 60 * effort * dt
        self.energy = min(1.0, max(0.0, self.energy))
        comfort = 0.2 + 0.4 * fullness + 0.4 * self.energy
        step = SETTLE / 60 * dt
        self.happiness += max(-step, min(step, comfort - self.happiness))
        if petted:
            self.cheer(PETTING * dt)

    def cheer(self, amount: float) -> None:
        self.happiness = min(1.0, max(0.0, self.happiness + amount))

    @property
    def tired(self) -> bool:
        return self.energy <= TIRED

    @property
    def rested(self) -> bool:
        return self.energy >= RESTED
