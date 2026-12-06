"""What BEE remembers between runs: where he was and which way he faced, whether
he was caged (and where the hive hung or stood, and the seeds in its dish), how
full he is, whether he's hungry, the seeds you've put out, how far he's got
towards escaping, the words you've taught him, and a focus session under way.

Plain data in and out, so the app can keep it in a file. Restoring is forgiving:
anything missing, of the wrong type or out of range is left at its default, so a
damaged or old file never stops him starting. Timers pick up where they left off
rather than counting the time he was closed, so he isn't starving the moment
he's opened again.

Places are checked against the screens as they are now: anything remembered off
them is brought back on. Anywhere passing (the branch, your pointer, mid-air) he
comes back on the ground below.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from bee.behavior import garden, vocabulary
from bee.behavior.body import Facing
from bee.behavior.focus import PHASES, Plan
from bee.behavior.food import STAND_OFF, Food, Pile
from bee.behavior.hive import BELOW_FLOOR, Hive
from bee.behavior.voice import MOMENTS
from bee.sprites.flowers import KINDS
from bee.sprites.food import MAX_SEEDS
from bee.sprites.hive import FLOOR, HIVE_WIDTH

if TYPE_CHECKING:
    from bee.behavior.context import Context

VERSION = 1


def snapshot(ctx: Context) -> dict[str, Any]:
    hunger, food = ctx.hunger, ctx.food
    return {
        "version": VERSION,
        "hunger": {
            "fullness": round(hunger.fullness, 4),
            "hungry": hunger.hungry,
            "check_in": round(hunger.check_in, 2),
            "ask_in": round(max(0.0, hunger._ask_in), 2),
        },
        "food": None if food is None else {"x": round(food.x, 1), "seeds": food.pile.seeds},
        "bee": {"x": round(ctx.body.x, 1), "facing": int(ctx.body.facing)},
        "hive": _hive_snapshot(ctx.hive),
        "bond": round(ctx.bond.level, 4),
        "needs": {
            "energy": round(ctx.needs.energy, 4),
            "happiness": round(ctx.needs.happiness, 4),
        },
        "garden": garden.to_json(ctx.garden),
        "vocabulary": vocabulary.to_json(ctx.vocabulary),
        "focus": _focus_snapshot(ctx),
    }


def restore(ctx: Context, data: object) -> None:
    """Take up what ``data`` remembers. Anything unusable is ignored."""
    if not isinstance(data, dict) or data.get("version") != VERSION:
        return
    cfg = ctx.config
    ctx.bond.level = _number(data.get("bond"), 0.0, 1.0, ctx.bond.level)
    if "vocabulary" in data:
        ctx.vocabulary = vocabulary.from_json(data["vocabulary"], tuple(MOMENTS))
    needs = data.get("needs")
    if isinstance(needs, dict):
        ctx.needs.energy = _number(needs.get("energy"), 0.0, 1.0, ctx.needs.energy)
        ctx.needs.happiness = _number(needs.get("happiness"), 0.0, 1.0, ctx.needs.happiness)
    if isinstance(data.get("garden"), dict):
        _garden_restored(ctx, data["garden"])
    hunger = data.get("hunger")
    if isinstance(hunger, dict):
        h = ctx.hunger
        h.fullness = _number(hunger.get("fullness"), 0.0, 1.0, h.fullness)
        if isinstance(hunger.get("hungry"), bool):
            h.hungry = hunger["hungry"]
        h._check_in = _number(hunger.get("check_in"), 0.0, cfg.hunger_check_every, None)
        h._ask_in = _number(hunger.get("ask_in"), 0.0, cfg.nag_every, 0.0)

    bee = data.get("bee")
    if isinstance(bee, dict):
        x = _number(bee.get("x"), -math.inf, math.inf, None)
        if x is not None:
            area = ctx.world.area_at(x, ctx.body.y - 1)
            ctx.body.x, ctx.body.y = area.clamp_x(x, ctx.margin), area.bottom
        if bee.get("facing") in (-1, 1):
            ctx.body.facing = Facing(bee["facing"])

    hive = data.get("hive")
    if isinstance(hive, dict):
        ctx.hive = _hive_restored(ctx, hive)

    focus = data.get("focus")
    if isinstance(focus, dict):
        _focus_restored(ctx, focus)

    food = data.get("food")
    if isinstance(food, dict):
        seeds = _number(food.get("seeds"), 0, MAX_SEEDS, 0)
        x = _number(food.get("x"), -math.inf, math.inf, None)
        if seeds >= 1 and x is not None:
            # Screens may have changed since: put it back on his, within his reach.
            area, reach = ctx.area(), cfg.px(STAND_OFF)
            lo, hi = area.left + ctx.margin + reach, area.right - ctx.margin - reach
            pile = Pile(seeds=int(seeds), shown=int(seeds))
            ctx.food = Food(min(max(x, lo), hi), area.bottom, pile)


def _focus_snapshot(ctx: Context) -> dict[str, Any] | None:
    focus = ctx.focus
    if focus.phase == "off":
        return None
    s = focus.session
    return {
        "phase": focus.phase,
        "long_break": focus.long_break,
        "ends_at": None if focus.ends_at is None else round(focus.ends_at, 1),
        "paused_left": None if focus.paused_left is None else round(focus.paused_left, 1),
        "done": focus.done,
        "suggested": focus.suggested,
        "session": {
            "focus": s.focus,
            "short_break": s.short_break,
            "long_break": s.long_break,
            "long_after": s.long_after,
            "auto": s.auto,
        },
    }


def _focus_restored(ctx: Context, data: dict) -> None:
    """A session under way when he was closed: picked up where it would be now."""
    phase = data.get("phase")
    if phase not in PHASES or phase == "off":
        return
    focus, day = ctx.focus, 24 * 3600.0
    session = data.get("session") if isinstance(data.get("session"), dict) else {}
    default = focus.plan
    focus.session = Plan(
        focus=_number(session.get("focus"), 1.0, day, default.focus),
        short_break=_number(session.get("short_break"), 1.0, day, default.short_break),
        long_break=_number(session.get("long_break"), 1.0, day, default.long_break),
        long_after=int(_number(session.get("long_after"), 0, 100, default.long_after)),
        auto=session["auto"] if isinstance(session.get("auto"), bool) else default.auto,
    )
    focus.phase = phase
    focus.long_break = data.get("long_break") is True
    focus.done = int(_number(data.get("done"), 0, 100, 0))
    focus.suggested = data.get("suggested") is True
    focus.paused_left = _number(data.get("paused_left"), 0.0, day, None)
    focus.ends_at = _number(data.get("ends_at"), 0.0, math.inf, None)
    if focus.running and focus.ends_at is None and focus.paused_left is None:
        focus.phase = "off"  # no idea when it ends: drop it
        return
    focus.catch_up(ctx.clock())


def _garden_restored(ctx: Context, data: dict) -> None:
    g = ctx.garden
    g.pouch = int(_number(data.get("pouch"), 0, garden.POUCH, 0))
    g.nectar = int(_number(data.get("nectar"), 0, 10_000, 0))
    g.honey = int(_number(data.get("honey"), 0, garden.MAX_HONEY, 0))
    g.made = int(_number(data.get("made"), 0, 10**9, 0))
    g.comb = int(_number(data.get("comb"), 0, garden.SIPS_PER_JAR - 1, 0))
    flowers = data.get("flowers")
    for item in flowers[: garden.MAX_FLOWERS] if isinstance(flowers, list) else []:
        if not isinstance(item, dict):
            continue
        x = _number(item.get("x"), -math.inf, math.inf, None)
        if x is None:
            continue
        area = ctx.world.area_at(x, ctx.body.y - 1)
        g.flowers.append(
            garden.Flower(
                area.clamp_x(x, ctx.margin),
                area.bottom,
                int(_number(item.get("kind"), 0, len(KINDS) - 1, 0)),
                int(_number(item.get("nectar"), 1, garden.SIPS, garden.SIPS)),
                _number(item.get("age"), 0.0, garden.LASTS, 0.0),
                grown=1.0,
            )
        )


def _number(value: object, low: float, high: float, default):
    if isinstance(value, bool) or not isinstance(value, int | float) or math.isnan(value):
        return default
    return min(max(value, low), high)


def _hive_snapshot(hive: Hive | None) -> dict[str, Any] | None:
    if hive is None:
        return None
    mount = hive.mount if hive.mount in ("chain", "shelf") else "ground"
    return {
        "x": round(hive.x, 1),
        "y": round(hive.y, 1),
        "mount": mount,
        "side": hive.side,
    }


def _hive_restored(ctx: Context, data: dict) -> Hive | None:
    """The hive put back where it was: hung, shelved or standing, on today's screens."""
    x = _number(data.get("x"), -math.inf, math.inf, None)
    y = _number(data.get("y"), -math.inf, math.inf, None)
    if x is None or y is None:
        return None
    cfg = ctx.config
    area = ctx.world.area_at(x, y - cfg.px(FLOOR / 2))
    half = cfg.px(HIVE_WIDTH / 2)
    x = min(max(x, area.left + half), area.right - half)
    y = min(max(y, area.top + cfg.px(FLOOR)), area.bottom - cfg.px(BELOW_FLOOR))
    hive = Hive(x=x, y=y, mount="held")
    mount = data.get("mount")
    if mount == "chain":
        hive._hang(ctx, area)
        hive.sway_speed = 0.0  # hanging still, not swinging from a throw
    elif mount == "shelf" and data.get("side") in (-1, 1) and hive.shelf_fits(ctx, area):
        hive._shelve(ctx, area, side=data["side"])
    else:
        hive.mount, hive.y = "ground", area.bottom - cfg.px(BELOW_FLOOR)
    hive.events.clear()  # nothing happened to it: it's simply where it was
    return hive
