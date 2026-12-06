"""Needs, flowers, nectar and honey."""

from itertools import pairwise

import pytest
from conftest import go_home

from bee.behavior import garden
from bee.behavior.garden import Flower, Garden
from bee.behavior.machine import Brain
from bee.behavior.needs import Needs
from bee.behavior.states import Fly, Gather, Idle, InHive, flower_to_visit, go_to_flower

DT = 1 / 30


def run(brain, seconds):
    for _ in range(round(seconds / DT)):
        brain.tick(DT)


def run_until(brain, kind, limit=60.0):
    for _ in range(round(limit / DT)):
        brain.tick(DT)
        if isinstance(brain.state, kind):
            return
    raise AssertionError(f"never reached {kind.__name__}; in {brain.state!r}")


# --- Energy and happiness -----------------------------------------------------


def test_flying_drains_energy_and_resting_at_home_restores_it_faster_than_a_nap():
    n = Needs()
    n.update(600, effort=3.0, asleep=False, at_home=False, petted=False, fullness=1.0)
    assert n.energy < 1.0
    tired = n.energy
    n.update(60, effort=0.4, asleep=True, at_home=False, petted=False, fullness=1.0)
    napped = n.energy - tired
    n.energy = tired
    n.update(60, effort=0.4, asleep=False, at_home=True, petted=False, fullness=1.0)
    assert n.energy - tired > napped > 0


def test_happiness_follows_comfort_and_petting_lifts_it():
    n = Needs(energy=0.0, happiness=0.9)
    n.update(600, effort=1, asleep=False, at_home=False, petted=False, fullness=0.0)
    assert n.happiness < 0.9
    low = n.happiness
    n.update(5, effort=1, asleep=False, at_home=False, petted=True, fullness=0.0)
    assert n.happiness > low


def test_values_stay_between_zero_and_one():
    n = Needs()
    n.update(10**6, effort=5, asleep=False, at_home=False, petted=False, fullness=0)
    assert 0 <= n.energy <= 1 and 0 <= n.happiness <= 1
    n.cheer(5)
    assert n.happiness == 1.0


def test_tired_she_goes_home_to_rest_and_comes_back_when_rested(ctx):
    ctx.hive = None
    brain = Brain(ctx, Idle())
    ctx.needs.energy = 0.1
    from bee.behavior.hive import at_corner

    ctx.hive = at_corner(ctx)
    run_until(brain, InHive, limit=120)
    run(brain, 600)
    assert ctx.needs.rested


# --- Flowers ------------------------------------------------------------------


def test_flowers_grow_on_their_own_and_never_more_than_the_limit(ctx):
    g = ctx.garden
    for _ in range(round(3000 / DT / 10)):
        g.update(ctx, DT * 10)
    assert 0 < len(g.flowers) <= garden.MAX_FLOWERS


def test_flowers_can_be_turned_off(ctx):
    ctx.flowers_on = False
    for _ in range(3000):
        ctx.garden.update(ctx, 1.0)
    assert ctx.garden.flowers == []


def test_a_new_flower_blooms_then_a_drained_one_wilts_away(ctx):
    g = ctx.garden
    f = g.plant(ctx)
    assert f is not None and not f.ready
    g.update(ctx, 2.5)
    assert f.ready
    f.nectar = 0
    for _ in range(5):
        g.update(ctx, 1.0)
    assert f not in g.flowers


def test_flowers_keep_clear_of_each_other(ctx):
    for _ in range(garden.MAX_FLOWERS):
        ctx.garden.plant(ctx)
    xs = sorted(f.x for f in ctx.garden.flowers)
    assert all(b - a >= 1 for a, b in pairwise(xs))
    assert ctx.garden.plant(ctx) is None


# --- Nectar and honey ---------------------------------------------------------


def test_sipping_fills_the_pouch_up_to_its_limit():
    g, f = Garden(), Flower(0, 0, nectar=10, grown=1.0)
    assert all(g.sip(f) for _ in range(garden.POUCH))
    assert not g.sip(f) and g.pouch == garden.POUCH and f.nectar == 10 - garden.POUCH


def test_delivered_nectar_ripens_into_honey_one_jar_at_a_time():
    g = Garden(pouch=3)
    assert g.deliver() == 3 and g.pouch == 0 and g.nectar == 3
    g.update_honey = None
    g._make_honey(garden.SECONDS_PER_SIP * 3 + 1)
    assert g.honey == 1 and g.nectar == 0 and g.made == 1


def test_a_jar_can_be_taken_only_when_there_is_one():
    g = Garden(honey=1)
    assert g.take_honey() and not g.take_honey()


def test_she_flies_to_a_flower_sips_then_carries_the_nectar_home(ctx):
    brain = Brain(ctx, Idle())
    flower = ctx.garden.plant(ctx)
    ctx.garden.update(ctx, 3)
    from bee.behavior.hive import at_corner

    ctx.hive = at_corner(ctx)
    assert flower_to_visit(ctx) is flower
    brain.transition(go_to_flower(ctx))
    run_until(brain, Gather, limit=30)
    assert (ctx.body.x, ctx.body.y) == pytest.approx(
        (flower.x, flower.y - ctx.config.px(__import__("bee.sprites.flowers").sprites.flowers.SEAT))
    )
    run_until(brain, Fly, limit=30)  # pouch full (or flower empty): off she goes
    assert ctx.garden.pouch >= 1
    run_until(brain, InHive, limit=60)
    assert ctx.garden.pouch == 0 and ctx.garden.nectar >= 1


def test_her_own_honey_is_a_better_treat_than_a_plain_drop(ctx):
    brain = Brain(ctx, Idle())
    ctx.garden.honey = 1
    ctx.bond.level = 0.5
    brain.feed()
    with_honey = ctx.bond.level
    assert ctx.garden.honey == 0
    ctx.bond.level = 0.5
    brain.feed()
    assert with_honey > ctx.bond.level


def test_hearts_rise_when_she_is_happy(ctx):
    ctx.love(3)
    assert [p.kind for p in ctx.effects.particles] == ["heart"] * 3
    y0 = ctx.effects.particles[0].y
    ctx.effects.update(0.5, ctx.config.scale)
    assert ctx.effects.particles[0].y < y0
    ctx.effects.update(3, ctx.config.scale)
    assert not ctx.effects.particles


def test_home_with_nectar_she_cheers_and_it_is_stored(ctx):
    brain = Brain(ctx, Idle())
    ctx.garden.pouch = 2
    before = ctx.needs.happiness
    ctx.needs.happiness = 0.5
    go_home(ctx, brain)
    assert ctx.garden.nectar == 2 and ctx.needs.happiness > 0.5 > 0 and before > 0
    assert any(p.kind == "heart" for p in ctx.effects.particles)
