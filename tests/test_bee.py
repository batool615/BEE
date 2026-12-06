"""What's new in BEE: her own art and behaviours."""

from bee.behavior.machine import Brain
from bee.behavior.states import Happy, Hover, Idle
from bee.sprites.clips import CLIPS
from bee.sprites.frames import build_frames
from bee.sprites.palette import PALETTE


def test_she_is_yellow_and_black():
    frame = build_frames()["perch"]
    assert PALETTE["1"] in frame.pixels and PALETTE["4"] in frame.pixels


def test_every_main_animation_really_moves():
    frames = build_frames()
    for name in ("fly", "hover", "walk", "happy"):
        assert len({frames[f].pixels for f in CLIPS[name].frames}) >= 2, name


def test_hovering_rises_then_comes_back_to_the_ground(ctx):
    brain = Brain(ctx)
    ground = ctx.area().bottom
    brain.transition(Hover.above(ctx))
    highest = ground
    for _ in range(900):
        brain.tick(1 / 30)
        highest = min(highest, ctx.body.y)
        if isinstance(brain.state, Idle):
            break
    assert highest < ground - ctx.config.px(20)
    assert ctx.body.y == ground


def test_a_happy_bounce_ends_by_itself(ctx):
    brain = Brain(ctx)
    brain.transition(Happy())
    for _ in range(90):
        brain.tick(1 / 30)
    assert not isinstance(brain.state, Happy)
