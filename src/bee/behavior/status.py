"""A read-out of BEE's needs, for showing to you: how full he is and his odds
of getting hungry, his seeds, and how far he's got towards escaping a hive."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from bee.behavior.food import hunger_chance

if TYPE_CHECKING:
    from bee.behavior.context import Context


@dataclass(frozen=True)
class Status:
    fullness: float
    hungry: bool
    hunger_chance: float
    """Odds he gets hungry at the next check (0 when he's hungry already)."""
    hunger_check_in: float
    food_stacks: int
    at_home: bool = False
    energy: float = 1.0
    happiness: float = 0.7
    honey: int = 0
    pouch: int = 0
    nectar: int = 0
    bond: float = 0.5
    """How close he feels to you, 0 (grumpy) to 1 (devoted)."""
    bond_mood: str = "content"
    """``"devoted"``, ``"content"`` or ``"grumpy"``."""
    focus_phase: str = "off"
    """The focus timer: ``"off"``, ``"focus"``, ``"break"`` or ``"waiting"``."""
    focus_left: float = 0.0
    focus_paused: bool = False


def read(ctx: Context, food_stacks: int, at_home: bool = False) -> Status:
    cfg, hunger = ctx.config, ctx.hunger
    return Status(
        fullness=hunger.fullness,
        hungry=hunger.hungry,
        hunger_chance=0.0 if hunger.hungry else hunger_chance(cfg, hunger.fullness),
        hunger_check_in=0.0 if hunger.hungry else hunger.check_in,
        food_stacks=food_stacks,
        at_home=at_home,
        energy=ctx.needs.energy,
        happiness=ctx.needs.happiness,
        honey=ctx.garden.honey,
        pouch=ctx.garden.pouch,
        nectar=ctx.garden.nectar,
        bond=ctx.bond.level,
        focus_phase=ctx.focus.phase,
        focus_left=ctx.focus.left(ctx.clock()),
        focus_paused=ctx.focus.paused,
        bond_mood="devoted"
        if ctx.bond.close(cfg)
        else "grumpy"
        if ctx.bond.grumpy(cfg)
        else "content",
    )
