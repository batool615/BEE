"""The state machine driving BEE, and the entry point for user input."""

from __future__ import annotations

from bee.behavior.bath import BathCycle
from bee.behavior.bond import Bond
from bee.behavior.context import Context
from bee.behavior.food import STAND_OFF, Food, Hunger
from bee.behavior.garden import Garden
from bee.behavior.hive import BELOW_FLOOR, at_corner
from bee.behavior.moult import Moult
from bee.behavior.needs import Needs
from bee.behavior.states import (
    Alert,
    Away,
    Dragged,
    Fall,
    Fly,
    FocusRest,
    Follow,
    FollowCursor,
    Gather,
    Idle,
    InHive,
    Listen,
    OnBranch,
    Sleep,
    State,
    Stretch,
    Walk,
    can_fly,
    cursor_is_inviting,
    focus_rest,
    go_home,
    go_to_you,
)
from bee.behavior.status import Status
from bee.behavior.status import read as read_status
from bee.behavior.vocabulary import Lesson, Vocabulary
from bee.sounds import BUZZS
from bee.sprites.looks import Look

ASK_BACK_EVERY = 90.0
"""Seconds between his asks, while the next focus session waits for you."""


class Brain:
    def __init__(self, ctx: Context, initial: State | None = None) -> None:
        self.ctx = ctx
        self._grab_offset = (0.0, 0.0)
        self._state: State = initial or Idle()
        self._state.enter(ctx)
        self._facing = ctx.body.facing
        self._asks = 0
        """Times he's asked for food since he got hungry."""
        self._welcome_wait = 0.0
        self._break_due = 0.0
        self._ask_back_in = 0.0
        self._nudge_due = 0.0
        self._screens: tuple | None = None

    @property
    def state(self) -> State:
        return self._state

    def transition(self, state: State) -> None:
        self._state = state
        state.enter(self.ctx)

    def tick(self, dt: float) -> None:
        ctx = self.ctx
        ctx.animator.update(dt)
        self._mind_the_screens()
        ctx.scenery.update(ctx, dt, occupied=self._state.holds_branch)
        ctx.effects.update(dt, ctx.config.scale)
        self._mind_the_focus(dt)
        ctx.bath.update(
            ctx,
            dt,
            occupied=self._state.holds_bath,
            free=not (self.at_home or self.away or ctx.focus.focusing),
        )
        ctx.damp = max(0.0, ctx.damp - dt)
        ctx.toys.update(
            ctx, dt, at_home=self.at_home, away=self.away, at_mirror=self._state.at_mirror
        )
        on_branch = isinstance(self._state, OnBranch)
        ctx.moult.update(ctx, dt, free=not (self.at_home or self.away), on_branch=on_branch)
        ctx.weather.update(ctx, dt, on_branch=on_branch)
        if ctx.speech is not None:
            ctx.speech.remaining -= dt
            if ctx.speech.remaining <= 0:
                ctx.speech = None
        if ctx.hive is not None:
            ctx.hive.update(ctx, dt)
        ctx.petting.update(ctx, dt)
        if ctx.petting.active and (following := self._state.petted(ctx)) is not None:
            self.transition(following)
        ctx.typing.update(ctx, dt)
        if ctx.typing.active and (following := self._state.typing(ctx)) is not None:
            self.transition(following)
        ctx.wiggle.update(ctx, dt)
        if ctx.wiggle.active and (following := self._state.wiggled(ctx)) is not None:
            self.transition(following)
        if (following := self._state.update(ctx, dt)) is not None:
            self.transition(following)
        ctx.hunger.update(ctx, dt, self._state.effort)
        ctx.needs.update(
            dt,
            effort=self._state.effort,
            asleep=isinstance(self._state, Sleep),
            at_home=self.at_home,
            petted=ctx.petting.active,
            fullness=ctx.hunger.fullness,
        )
        flower = (
            getattr(self._state, "flower", None) if isinstance(self._state, Fly | Gather) else None
        )
        ctx.garden.update(ctx, dt, busy=flower)
        ctx.bond.update(ctx, dt, petted=ctx.petting.active)
        self._mind_the_pointer()
        self._welcome_back(dt)
        if ctx.food is not None:
            ctx.food.pile.update(dt)
        self._mind_the_food()
        self._maybe_buzz(dt)
        self._show_talking()
        if self._state.grounded:
            self._settle()
            if ctx.body.facing is not self._facing:
                # Turning round on the ground: a glimpse of his front, not a flip.
                ctx.animator.interject("ground_turn")
        self._facing = ctx.body.facing

    def _mind_the_screens(self) -> None:
        """A screen unplugged (or the screens rearranged): anything left off them
        all comes onto the nearest one. He flies in; his hive, seeds, bath and
        mirror are moved over; feathers lying there are gone, and so is the branch
        if its screen is."""
        ctx = self.ctx
        areas = tuple(ctx.world.areas())
        if areas == self._screens:
            return
        first, self._screens = self._screens is None, areas
        if first or not areas:
            return

        def on_screen(x: float, y: float) -> bool:
            return any(a.contains(x, y) for a in areas)

        cfg = ctx.config
        hive = ctx.hive
        if hive is not None and not on_screen(hive.x, hive.y - cfg.px(4)):
            area = ctx.world.area_at(hive.x, hive.y)
            hive.x = area.clamp_x(hive.x, cfg.px(16))
            hive.y, hive.mount = area.bottom - cfg.px(BELOW_FLOOR), "ground"
            hive.pivot, hive.sway, hive.sway_speed = None, 0.0, 0.0
        for thing in (ctx.food, ctx.bath.dish):
            if thing is not None and not on_screen(thing.x, thing.y - 1):
                area = ctx.world.area_at(thing.x, thing.y)
                thing.x = area.clamp_x(thing.x, ctx.margin + cfg.px(STAND_OFF))
                thing.y = area.bottom
        ctx.moult.feathers = [f for f in ctx.moult.feathers if on_screen(f.x, f.y - 1)]
        ctx.garden.flowers = [f for f in ctx.garden.flowers if on_screen(f.x, f.y - 1)]
        branch = ctx.scenery.branch
        if branch is not None and not on_screen(branch.edge - branch.side, branch.top):
            if isinstance(self._state, OnBranch):
                self.transition(Fall())
            ctx.scenery.branch, ctx.scenery.phase = None, "waiting"
        body = ctx.body
        lost = not on_screen(body.x, body.y - cfg.px(4))
        if lost and not (self.at_home or self.away or isinstance(self._state, Dragged)):
            self.transition(Fly.home(ctx))

    def _welcome_back(self, dt: float) -> None:
        """You're back after being away. Devoted, he flies to you with a song;
        grumpy, he gives you one look; otherwise a cheerful buzz. If he's busy
        (asleep, mid-flight), he gets round to it within half a minute."""
        ctx, cfg = self.ctx, self.ctx.config
        if ctx.bond.welcome_due:
            ctx.bond.welcome_due, self._welcome_wait = False, 30.0
        if ctx.focus.focusing:
            self._welcome_wait = 0.0  # no fuss while you're focusing
        if self._welcome_wait <= 0:
            return
        self._welcome_wait -= dt
        if not self._state.buzzy:
            return
        self._welcome_wait = 0.0
        if ctx.bond.grumpy(cfg):
            ctx.body.face_towards(ctx.world.cursor()[0])
            if self._state.grounded:
                self.transition(Alert())
            return
        if not ctx.bond.close(cfg):
            ctx.say("oh, hi! ♪", 1.8)
            ctx.play("buzz_a")
            return
        ctx.say(ctx.phrase("greeting"), 2.2, mood="love")
        ctx.play("greeting")
        if can_fly(ctx) and cursor_is_inviting(ctx):
            self.transition(Fly.to_cursor(ctx))
        elif self._state.grounded:
            self.transition(Follow())

    def _maybe_buzz(self, dt: float) -> None:
        """Now and then, pottering about, a little buzz: more often when he's
        devoted to you, less when he's grumpy."""
        ctx, cfg = self.ctx, self.ctx.config
        if not self._state.buzzy or ctx.speech is not None or ctx.hushed:
            return
        every = cfg.buzz_every * (
            0.6 if ctx.bond.close(cfg) else 2.0 if ctx.bond.grumpy(cfg) else 1.0
        )
        if ctx.season() == "spring":
            every *= 0.6  # full of song
        if ctx.rng.random() < dt / every:
            ctx.play(ctx.rng.choice(BUZZS))
            ctx.say(ctx.phrase("random"), 1.4)

    def _show_talking(self) -> None:
        """He's just said one of your words: his beak works as he says it, if he's
        sitting side-on on the ground (other poses keep their own beaks)."""
        ctx = self.ctx
        if not ctx.talking:
            return
        ctx.talking = False
        clip = ctx.animator.clip_name
        side_on = not clip.startswith(("front_", "branch_", "back_", "ledge_"))
        if side_on and self._state.grounded and not isinstance(self._state, Listen):
            ctx.animator.interject("talk")

    def _mind_the_focus(self, dt: float) -> None:
        """Keep time for the focus timer, and act on what it says."""
        ctx = self.ctx
        ctx.focus.update(ctx.clock())
        for event in ctx.focus.take_events():
            if event == "focus" and self._state.pottering:
                self.transition(focus_rest(ctx))  # settle down somewhere out of the way
            elif event == "stopped" and isinstance(self._state, FocusRest):
                self.transition(Idle())
            elif event == "break":
                ctx.bond.played(ctx.config, ctx.config.bond_focus)  # well done, you two
                self._break_due = 30.0
            elif event == "back" and not self.away:
                ctx.say(ctx.phrase("back"), 6.0)
                ctx.play("buzz_a")
                self._ask_back_in = ASK_BACK_EVERY
        self._call_break(dt)
        if ctx.reminders.update(ctx, dt):
            self._nudge_due = 60.0
        self._nudge(dt)
        if ctx.focus.phase == "waiting" and not self.away:
            # Still waiting for you: he asks again now and then, quietly.
            self._ask_back_in -= dt
            if self._ask_back_in <= 0 and ctx.speech is None:
                ctx.say(ctx.phrase("back"), 4.0)
                self._ask_back_in = ASK_BACK_EVERY

    def _nudge(self, dt: float) -> None:
        """A break reminder: over to you to suggest one, as soon as he's free (or
        from the hive). If he's busy for a minute, never mind."""
        if self._nudge_due <= 0:
            return
        self._nudge_due -= dt
        ctx = self.ctx
        if self.away:
            self._nudge_due = 0.0
        elif self.at_home:
            self._nudge_due = 0.0
            ctx.say(ctx.phrase("nudge"), 3.0, mood="love")
            ctx.play("buzz_c")
        elif self._state.pottering:
            self._nudge_due = 0.0
            self.transition(go_to_you(ctx, "nudge"))

    def _call_break(self, dt: float) -> None:
        """Break time: he wakes, stretches and comes to call you, as soon as he's
        free to (within half a minute; caged, he calls from there)."""
        if self._break_due <= 0:
            return
        self._break_due -= dt
        ctx = self.ctx
        if self.away or not ctx.focus.on_break:
            self._break_due = 0.0
        elif self.at_home:
            self._break_due = 0.0
            ctx.say(ctx.phrase("break"), 2.4)
            ctx.play("break")
        elif isinstance(self._state, FocusRest) or self._state.pottering:
            self._break_due = 0.0
            self.transition(Stretch() if self._state.grounded else go_to_you(ctx))

    def _mind_the_food(self) -> None:
        """Hunger, and what he does about it given what he's up to."""
        ctx = self.ctx
        food = ctx.food
        if food is not None and food.pile.seeds <= 0 and food.pile.shown <= 0:
            ctx.food = food = None  # all eaten
        if not ctx.hunger.hungry:
            self._asks = 0
            return
        following = None
        if food is not None and food.pile.seeds > 0:
            following = self._state.go_eat(ctx)
        elif ctx.hunger.wants_to_ask and not ctx.focus.focusing:  # he'll ask at the break
            following = self._state.ask_for_food(ctx)
            if following is not None:
                ctx.hunger.asked(ctx)
                self._asks += 1
                if self._asks > 1:  # you didn't answer last time
                    ctx.bond.ignored(ctx.config)
        if following is not None:
            self.transition(following)

    def _settle(self) -> None:
        """Keep a grounded pet on the ground line and on-screen.

        Handles the desktop changing underneath BEE: panels resizing, screens
        being unplugged, resolution changes.
        """
        body, area = self.ctx.body, self.ctx.area()
        body.y = area.bottom
        body.x = area.clamp_x(body.x, self.ctx.margin)

    # --- Input -------------------------------------------------------------

    def click(self) -> None:
        """A poke: what it does depends on what she's doing (see :meth:`State.clicked`).
        Grumpy, she ignores the first one."""
        if self.ctx.bond.snubs(self.ctx.config):
            self.ctx.say("hmph", 1.2, mood="angry")
            return
        if (following := self._state.clicked(self.ctx)) is not None:
            self.transition(following)

    def double_click(self) -> None:
        """Double-clicked: a whistle, when he's settled (see :meth:`State.double_clicked`)."""
        if (following := self._state.double_clicked(self.ctx)) is not None:
            self.transition(following)

    def resume(self, inside: bool = False) -> None:
        """Pick up where things were left, after her memory has been restored."""
        if inside and self.ctx.hive is not None:
            self.transition(InHive())

    # --- The hive ------------------------------------------------------------------

    @property
    def at_home(self) -> bool:
        return isinstance(self._state, InHive)

    def can_go_home(self) -> bool:
        return not (
            self.at_home
            or self.away
            or self.ctx.follow_mouse
            or isinstance(self._state, Dragged)
            or not can_fly(self.ctx)
        )

    def send_home(self) -> bool:
        """Fly to the hive and stay until called out."""
        if not self.can_go_home():
            return False
        if self.ctx.hive is None:
            self.ctx.hive = at_corner(self.ctx)
        flight = go_home(self.ctx)
        flight.asked = True
        self.ctx.say("going home ♪", 1.6)
        self.transition(flight)
        return True

    def call_out(self) -> bool:
        if not isinstance(self._state, InHive):
            return False
        self.transition(self._state.come_out(self.ctx))
        return True

    def plant_flower(self) -> bool:
        """Plant a flower on her screen now. False if the garden's full."""
        return self.ctx.garden.plant(self.ctx) is not None

    def set_follow(self, on: bool) -> None:
        self.ctx.follow_mouse = on

    def _mind_the_pointer(self) -> None:
        """Asked to follow your mouse, she drops what she's doing as soon as she
        can, except while you're focusing."""
        ctx, state = self.ctx, self._state
        if not ctx.follow_mouse or ctx.focus.focusing or not can_fly(ctx):
            if isinstance(state, FollowCursor):
                self.transition(Fall())
            return
        if isinstance(state, FollowCursor | Dragged | Away | Listen):
            return
        if isinstance(state, InHive) or state.pottering or isinstance(state, Sleep | Fly | Fall):
            if isinstance(state, Fly) and state.onto == "away":
                return
            self.transition(FollowCursor())

    # --- From the tray ------------------------------------------------------------

    @property
    def away(self) -> bool:
        """Out of sight, sent off by Hide."""
        state = self._state
        return isinstance(state, Away) or (isinstance(state, Fly) and state.onto == "away")

    def can_hide(self) -> bool:
        """She flies off unless she's at home, being carried, or damp from her bath."""
        return not (
            self.away
            or self.at_home
            or self.ctx.follow_mouse
            or isinstance(self._state, Dragged)
            or not can_fly(self.ctx)
        )

    def hide(self) -> bool:
        if not can_fly(self.ctx) and not self.away:
            self.ctx.say("still drying off!", 1.8)
            return False
        if not self.can_hide():
            return False
        self.transition(Fly.away(self.ctx))
        return True

    def show(self) -> None:
        """Back in from the side he left by."""
        if isinstance(self._state, Away):
            self.transition(Fly.back(self.ctx, self._state))

    def summon(self) -> None:
        """Here I am! He flies to the middle of the screen (in his hive, he just calls)."""
        ctx = self.ctx
        if isinstance(self._state, Away):
            self.show()
        if self.ctx.follow_mouse or isinstance(self._state, Dragged):
            ctx.say("here I am! ♪", 2.0)
            ctx.play("buzz_a")
            return
        if isinstance(self._state, Fly) and self._state.onto == "away":
            return  # leaving: Show brings him back
        ctx.say("here I am! ♪", 2.0)
        ctx.play("buzz_a")
        area = ctx.area()
        middle = (area.left + area.right) / 2
        near = abs(ctx.body.x - middle) < ctx.config.px(30)
        on_ground = self._state.grounded and ctx.body.y >= area.bottom - 1
        if near and on_ground:
            return
        if not can_fly(ctx):
            # Damp: he can't fly, so he waddles over (or finishes his bath first).
            if on_ground:
                self.transition(Walk(middle))
            return
        self.transition(Fly.to_middle(ctx))

    # --- Lessons -------------------------------------------------------------------

    def can_learn(self) -> str | None:
        """Why he can't have a lesson right now, or ``None`` if he can."""
        if self.away:
            return "He's away. Show him first."
        if self.at_home:
            return "She's in her hive: call her out first."
        if isinstance(self._state, Listen):
            return "He's still on the last one."
        on_ground = self.ctx.body.y >= self.ctx.area().bottom - 1
        if not (self._state.grounded and on_ground):
            return "He's busy. Try again when he's settled on the ground."
        return None

    def lesson(self, text: str, moment: str) -> Lesson | None:
        """Teach him ``text`` (to say at ``moment`` once learned): he listens, then
        tries it. ``None`` if he can't now (see :meth:`can_learn`) or it's empty."""
        ctx = self.ctx
        if self.can_learn() is not None:
            return None
        lesson = ctx.vocabulary.teach(text, moment, ctx.clock(), ctx.words_needed(), ctx.rng)
        if lesson is not None:
            self.transition(Listen(lesson.said, lesson.learned))
        return lesson

    def forget(self) -> None:
        """Start over, as a new bee: her friendship, needs, honey, flowers, hive and
        the words you've taught her all back to how they are the first time she
        runs; dropped fuzz and her bath gone, and dry."""
        ctx = self.ctx
        ctx.bond, ctx.hunger = Bond(), Hunger()
        ctx.needs, ctx.garden = Needs(), Garden()
        ctx.food = ctx.speech = None
        ctx.hive = at_corner(ctx)
        ctx.vocabulary = Vocabulary()
        ctx.moult, ctx.bath, ctx.damp = Moult(), BathCycle(), 0.0
        ctx.effects.clear()
        self._asks = 0
        self._welcome_wait = 0.0
        ctx.body.vx = ctx.body.vy = 0.0
        self.transition(Fall() if ctx.body.y < ctx.area().bottom - 1 else Idle())

    @property
    def look(self) -> Look:
        """How he looks just now: damp after a bath, wrapped up in winter, dimmed
        late in the evening (the last two only with seasons on)."""
        ctx = self.ctx
        season = ctx.season()
        return Look(
            damp=ctx.damp > 0,
            scarf=season == "winter",
            dim=season is not None and ctx.config.is_dusk(ctx.world.local_hour()),
        )

    def feed(self) -> bool:
        """Put out a stack of honey drops in front of her. At most three stacks:
        False, and a word from her, if there's no room for more."""
        ctx, cfg = self.ctx, self.ctx.config
        if ctx.food is None:
            area, reach = ctx.area(), cfg.px(STAND_OFF)
            x = ctx.body.x + int(ctx.body.facing) * cfg.px(45)
            lo, hi = area.left + ctx.margin + reach, area.right - ctx.margin - reach
            ctx.food = Food(min(max(x, lo), hi), area.bottom)
        added = ctx.food.pile.add_stack()
        real = added and ctx.garden.take_honey()
        if added:
            ctx.bond.fed(cfg, hungry=ctx.hunger.hungry)
            ctx.needs.cheer(0.04)
        if real:  # a jar of her own honey: a real treat
            ctx.bond.fed(cfg, hungry=ctx.hunger.hungry)
            ctx.needs.cheer(0.1)
            ctx.needs.energy = min(1.0, ctx.needs.energy + 0.15)
            ctx.love(4)
        if not added:
            ctx.say("that's plenty! ♥", 1.8, mood="love")
        elif ctx.hunger.hungry:
            ctx.say("honey!! ♥", 1.6, mood="love")
        else:
            ctx.say("for later! ♥", 1.6, mood="love")
        return added

    def status(self) -> Status:
        """His needs, for showing: fullness, hunger odds, seeds, escape odds."""
        return read_status(self.ctx, self.food_stacks, self.at_home)

    @property
    def food_stacks(self) -> int:
        """Stacks of seeds out for him where he'd eat them now: his dish, or the pile."""
        ctx = self.ctx
        return ctx.food.pile.stacks if ctx.food is not None else 0

    def pick_feather(self, index: int) -> None:
        """You clicked one of the feathers he's dropped: it goes."""
        self.ctx.moult.pick_up(index)

    def hive_grab(self, x: float, y: float) -> None:
        self.ctx.petting.suppress()
        if self.ctx.hive is not None:
            self.ctx.hive.grab(x, y)

    def hive_drag(self, x: float, y: float) -> None:
        self.ctx.petting.suppress()
        if self.ctx.hive is not None:
            self.ctx.hive.drag(x, y, self.ctx)

    def hive_release(self) -> None:
        self.ctx.petting.suppress()
        if self.ctx.hive is not None:
            self.ctx.hive.release(self.ctx)

    def grab(self, x: float, y: float) -> None:
        """Mouse pressed on BEE at screen ``(x, y)`` and started moving."""
        self.ctx.petting.suppress()
        body = self.ctx.body
        self._grab_offset = (body.x - x, body.y - y)
        self.transition(Dragged(target=(body.x, body.y)))

    def drag(self, x: float, y: float) -> None:
        if isinstance(self._state, Dragged):
            self.ctx.petting.suppress()
            dx, dy = self._grab_offset
            self._state.target = (x + dx, y + dy)

    def release(self) -> None:
        """Let go: he keeps the speed the drag gave him (see :class:`Fall`)."""
        if isinstance(self._state, Dragged):
            ctx = self.ctx
            ctx.petting.suppress()
            if ctx.area().bottom - ctx.body.y > ctx.config.px(ctx.config.drop_height):
                ctx.bond.dropped(ctx.config)  # that was a long way down
            self.transition(Fall())
