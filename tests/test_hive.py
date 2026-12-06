"""The beehive: going home, resting, coming out, and moving it about."""

from bee.behavior.hive import BELOW_FLOOR, Hive, at_corner
from bee.behavior.machine import Brain
from bee.behavior.states import Fall, FollowCursor, Idle, InHive, perchable_ledges
from bee.sprites.hive import FLOOR, HIVE_HEIGHT, HIVE_WIDTH, build_hive
from bee.world import Ledge

DT = 1 / 30


def run(brain, seconds):
    for _ in range(round(seconds / DT)):
        brain.tick(DT)


def run_until(brain, kind, limit=60.0):
    for _ in range(round(limit / DT)):
        brain.tick(DT)
        if isinstance(brain.state, kind):
            return
    raise AssertionError(f"never reached {kind.__name__}; stuck in {brain.state!r}")


def home(ctx):
    ctx.hive = at_corner(ctx)
    brain = Brain(ctx)
    assert brain.send_home()
    run_until(brain, InHive)
    return brain


def test_the_hive_art_matches_its_size():
    frame = build_hive()
    assert (frame.width, frame.height) == (HIVE_WIDTH + 2, HIVE_HEIGHT + 2)
    assert FLOOR < HIVE_HEIGHT


def test_sent_home_she_flies_to_the_board_and_stays(ctx):
    brain = home(ctx)
    assert (ctx.body.x, ctx.body.y) == (ctx.hive.x, ctx.hive.y)
    run(brain, 200)
    assert brain.at_home


def test_called_out_she_lands_on_the_ground(ctx):
    brain = home(ctx)
    assert brain.call_out()
    run_until(brain, Idle)
    assert ctx.body.y == ctx.area().bottom and not brain.at_home


def test_wherever_the_hive_is_carried_she_goes(ctx):
    brain = home(ctx)
    hive = ctx.hive
    brain.hive_grab(hive.x, hive.y - 20)
    brain.hive_drag(600, 500)
    run(brain, 0.5)
    assert ctx.body.x == hive.x and ctx.body.y == hive.y
    brain.hive_release()
    run(brain, 5)
    assert hive.mount == "ground"
    assert hive.y == ctx.area().bottom - ctx.config.px(BELOW_FLOOR)
    assert ctx.body.y == hive.y


def test_let_go_near_the_top_it_hangs(ctx):
    ctx.hive = Hive(x=900, y=500, mount="ground")
    ctx.hive.grab(900, 500)
    ctx.hive.drag(900, 0, ctx)
    ctx.hive.release(ctx)
    assert ctx.hive.mount == "chain"


def test_following_the_mouse_she_catches_up_and_stops_when_turned_off(ctx, world):
    brain = Brain(ctx)
    world.cursor_pos = (300.0, 400.0)
    brain.set_follow(True)
    run(brain, 4)
    assert isinstance(brain.state, FollowCursor)
    assert abs(ctx.body.x - 300) < ctx.config.px(40)
    assert abs(ctx.body.y - 400) < ctx.config.px(20)
    brain.set_follow(False)
    run(brain, 0.2)
    assert isinstance(brain.state, Fall)
    run(brain, 20)
    assert not isinstance(brain.state, FollowCursor)


def test_landing_on_windows_can_be_turned_off(ctx, world):
    world.windows_on_top = [Ledge(1, 300, 900, 500, 300)]
    assert perchable_ledges(ctx)
    ctx.land_on_windows = False
    assert not perchable_ledges(ctx)
