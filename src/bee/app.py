"""Composition root: builds the pieces, wires them together, runs the frame loop."""

from __future__ import annotations

import argparse
import os
import random
import signal
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QWidgetAction

from bee.animation import Animator
from bee.behavior.body import Body, Facing
from bee.behavior.context import Context
from bee.behavior.garden import MAX_FLOWERS
from bee.behavior.hive import at_corner
from bee.behavior.machine import Brain
from bee.behavior.memory import restore, snapshot
from bee.behavior.moult import MAX_FEATHERS
from bee.behavior.seasons import SEASONS, hemisphere_of
from bee.behavior.states import Away
from bee.behavior.vocabulary import Lesson
from bee.behavior.voice import Voice, VoiceFiles
from bee.config import Config
from bee.settings import Flags, Settings, build_config, migrated
from bee.sprites.clips import CLIPS
from bee.sprites.compose import Frame
from bee.sprites.food import MAX_STACKS
from bee.sprites.frames import ANCHOR_COLUMN, CANVAS_WIDTH, GROUND_ROW, build_frames
from bee.sprites.hive import HIVE_WIDTH
from bee.ui.autostart import Autostart
from bee.ui.bath_window import BathWindow
from bee.ui.branch_window import BranchWindow
from bee.ui.bubble_window import BubbleWindow
from bee.ui.effects_window import EffectsWindow
from bee.ui.feather_window import FeatherWindow
from bee.ui.flower_window import FlowerWindow
from bee.ui.focus_tab import describe
from bee.ui.food_window import FoodWindow
from bee.ui.hive_window import HiveWindow, MountWindow
from bee.ui.menu_entry import ensure_menu_entry
from bee.ui.qt_world import QtWorld, time_zone
from bee.ui.recorder import RecorderBox, microphone
from bee.ui.settings_window import SettingsWindow
from bee.ui.sheet_loader import SheetError, load_sheet
from bee.ui.sound import SoundPlayer
from bee.ui.sprites import SpriteSheet
from bee.ui.start_button import StartButton
from bee.ui.state_file import StateFile
from bee.ui.status_panel import StatusPanel
from bee.ui.teach_box import TeachBox
from bee.ui.toy_window import BellWindow, MirrorWindow
from bee.ui.tray import Tray, head_icon
from bee.ui.voice_tabs import SoundsTab, WordsTab, voice_with
from bee.ui.window import PetWindow

MAX_FRAME_DT = 0.1
"""Cap on simulated time per tick, so a suspended laptop doesn't fling BEE off-screen."""

SPEECH_HEIGHT = 32
"""Art px above his feet where a speech cloud's tail points: just over his crest
at its tallest, so no pose of his pokes into the cloud."""

MENU_STYLE = """
QMenu { background: #231c1f; color: #f1e6da; border: 1px solid #3a3034; padding: 4px 0; }
QMenu::item { padding: 6px 22px; background: transparent; }
QMenu::item:selected { background: #3a3034; }
QMenu::item:disabled { color: #6e6064; }
QMenu::separator { height: 1px; background: #3a3034; margin: 4px 8px; }
"""
"""Dark, to match the needs panel at its top."""

RESTACK_EVERY = 1.0
"""Seconds between checks that the windows are in their proper order."""

SAVE_EVERY_MS = 15_000
"""How often what he remembers is written down, besides when he quits."""

SPEECH_GLIDE = 0.3
"""Share of the way a speech cloud moves towards where it belongs each frame."""


def _open_menus() -> list[QMenu]:
    return [w for w in QApplication.topLevelWidgets() if isinstance(w, QMenu) and w.isVisible()]


def _menu_open() -> bool:
    return bool(_open_menus())


class Pet:
    def __init__(
        self,
        config: Config,
        frames: Mapping[str, Frame],
        rng: random.Random | None = None,
        *,
        branch_now: bool = False,
        bath_now: bool = False,
        memory: StateFile | None = None,
        settings: Settings | None = None,
        settings_file: StateFile | None = None,
        flags: Flags | None = None,
        autostart: Autostart | None = None,
        voice_files: VoiceFiles | None = None,
        custom: frozenset[str] = frozenset(),
    ) -> None:
        self._config = config
        self._frames = frames
        self._custom = custom
        """Frames replaced from an Aseprite sheet."""
        self._settings = settings or Settings(scale=config.scale)
        self._settings_file = settings_file
        self._flags = flags or Flags()
        self._autostart = autostart or Autostart(None)
        self._voice_files = voice_files
        self._settings_window: SettingsWindow | None = None
        self._teach_box: TeachBox | None = None
        self._words_tab: WordsTab | None = None
        self._sounds_tab: SoundsTab | None = None
        self._recorder: RecorderBox | None = None
        self._world = QtWorld()

        area = self._world.area_at(*self._world.cursor())
        body = Body(x=(area.left + area.right) / 2, y=area.bottom)
        animator = Animator(CLIPS, initial="idle")
        self._brain = Brain(Context(body, self._world, animator, config, rng or random.Random()))
        if voice_files is not None:
            self._brain.ctx.voice = voice_files.load()
        if branch_now:
            self._brain.ctx.scenery.grow(self._brain.ctx)
        if bath_now:
            self._brain.ctx.bath.fill(self._brain.ctx)
        self._memory = memory
        inside = False
        if memory is not None:
            data = memory.load()
            restore(self._brain.ctx, data)
            inside = isinstance(data, dict) and data.get("inside") is True
            self._save_timer = QTimer(interval=SAVE_EVERY_MS)
            self._save_timer.timeout.connect(self.save)
            app = QApplication.instance()
            if app is not None:
                app.aboutToQuit.connect(self.save)

        if self._brain.ctx.hive is None:
            self._brain.ctx.hive = at_corner(self._brain.ctx)
        self._brain.resume(inside)
        self._brain.ctx.sound_on = self._settings.sound
        self._brain.ctx.seasons.zone_hemisphere = hemisphere_of(time_zone())
        self._brain.ctx.seasons.forced = self._flags.season
        self._apply_life()
        self._window = PetWindow(config.drag_threshold)
        self._window.clicked.connect(self._brain.click)
        self._window.double_clicked.connect(self._brain.double_click)
        self._window.grabbed.connect(self._brain.grab)
        self._window.dragged.connect(self._brain.drag)
        self._window.released.connect(self._brain.release)
        # Windows that must stay in front of him are made his window's transients:
        # the window manager then keeps them above it whatever it's asked or clicked.
        # (Asking it to raise them doesn't work: it refuses, to stop windows that
        # never take focus from pushing in front of others.)
        self._branch = BranchWindow(config, in_front_of=self._window)
        # A click or drag makes the window manager raise his window over the
        # branch and hive: put the stacking right again straight away.
        for gesture in (self._window.clicked, self._window.double_clicked, self._window.released):
            gesture.connect(self.restack)
        self._window.grabbed.connect(lambda *_: self.restack())
        self._window.menu_requested.connect(self._show_menu)
        self._build_windows()
        self._sound = SoundPlayer(self._settings.volume, self._brain.ctx.voice.sounds)
        if (app := QApplication.instance()) is not None:
            app.aboutToQuit.connect(self._sound.close)  # tidy away the sound files
        self._restacked = -RESTACK_EVERY
        self._showing: tuple[bool, ...] = ()
        self._speech_at: QPointF | None = None
        self._speech_of: object = None

        self._tray: Tray | None = None
        if Tray.available():
            self._tray = Tray(
                frames,
                {
                    "summon": self._brain.summon,
                    "show": self._brain.show,
                    "hide": self._brain.hide,
                    "feed": self._brain.feed,
                    "focus": lambda: self.open_settings("Focus"),
                    "pause": self.pause_focus,
                    "stop": self.stop_focus,
                    "settings": self.open_settings,
                    "quit": QApplication.quit,
                },
                MENU_STYLE,
            )

        self._timer = QTimer(timerType=Qt.TimerType.PreciseTimer, interval=1000 // config.fps)
        self._timer.timeout.connect(self._tick)
        self._last_tick = time.monotonic()

    def _build_windows(self) -> None:
        """Make the windows drawn at his size: everything but his own window,
        which simply takes whatever sprite it's given."""
        config = self._config
        self._sheet = SpriteSheet(self._frames, config.scale, self._custom)
        self._branch = BranchWindow(config, in_front_of=self._window)
        self._bubble = BubbleWindow(config.scale, in_front_of=self._window)
        self._hive = HiveWindow(config, config.drag_threshold, in_front_of=self._window)
        self._hive.grabbed.connect(self._brain.hive_grab)
        self._hive.dragged.connect(self._brain.hive_drag)
        self._hive.released.connect(self._brain.hive_release)
        self._hive.menu_requested.connect(self._show_menu)
        self._mount = MountWindow(config)
        self._food = FoodWindow(config)
        self._effects = EffectsWindow(config.scale, in_front_of=self._window)
        self._bath = BathWindow(config, in_front_of=self._window)
        self._bell = BellWindow(config, in_front_of=self._window)
        self._mirror = MirrorWindow(config, in_front_of=self._window)
        self._flowers = [FlowerWindow(config) for _ in range(MAX_FLOWERS)]
        self._start_button = StartButton(config.scale)
        self._start_button.clicked.connect(self.start_focus)
        # One more than can lie about: the oldest fades as a new one falls.
        self._feathers = [FeatherWindow(config.scale) for _ in range(MAX_FEATHERS + 1)]
        for index, feather in enumerate(self._feathers):
            feather.clicked.connect(lambda i=index: self._brain.pick_feather(i))

    def _scaled_windows(self) -> list:
        """The windows drawn at his size, made again when it changes."""
        return [
            self._branch,
            self._bubble,
            self._hive,
            self._mount,
            self._food,
            self._effects,
            self._bath,
            self._bell,
            self._mirror,
            *self._feathers,
            *self._flowers,
            self._start_button,
        ]

    def _resize(self) -> None:
        """He's changed size: redraw everything at the new scale and put him and
        his hive where they belong at it."""
        for window in self._scaled_windows():
            window.hide()
            window.deleteLater()
        self._build_windows()
        self._speech_at = None
        ctx = self._brain.ctx
        area = ctx.area()
        ctx.body.x = area.clamp_x(ctx.body.x, ctx.margin)
        hive = ctx.hive
        if hive is not None and hive.mount in ("chain", "shelf"):
            hive.grab(hive.x, hive.y)  # hang it again, or shelve it, at the new size
            hive.release(ctx)
            hive.sway_speed = 0.0
            hive.events.clear()
        self._showing = ()
        self._render()

    def start(self) -> None:
        self._render()
        if not self._brain.away:
            self._window.show()
        if self._tray is not None:
            self._tray.show()
        self.restack()  # windows restored from memory came up before his
        self._last_tick = time.monotonic()
        self._timer.start()
        if self._memory is not None:
            self._save_timer.start()

    def save(self) -> None:
        """Write down what he remembers: fullness, hunger, the seeds put out."""
        if self._memory is not None:
            self._memory.save({**snapshot(self._brain.ctx), "inside": self._brain.at_home})

    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(now - self._last_tick, MAX_FRAME_DT)
        self._last_tick = now
        self._world.sample()
        self._brain.tick(dt)
        self._render()

    def _render(self) -> None:
        ctx = self._brain.ctx
        self._update_tray()
        body = ctx.body
        sprite = self._sheet.get(ctx.animator.frame, body.facing, self._brain.look)
        # Mirroring flips the anchor column too; +0.5 centres on the column.
        anchor = ANCHOR_COLUMN if body.facing is Facing.RIGHT else CANVAS_WIDTH - 1 - ANCHOR_COLUMN
        left = body.x - self._config.px(anchor + 0.5)
        top = body.y - self._config.px(GROUND_ROW + 1)
        desktop = QGuiApplication.primaryScreen().virtualGeometry()
        if isinstance(self._brain.state, Away):
            self._window.hide()  # out of sight; the rest follows as it would
        else:
            at = QPoint(round(left), round(top))
            self._window.show_sprite(sprite, at, desktop, show=self._timer.isActive())
        self._branch.show_branch(ctx.scenery.branch)
        food = ctx.food
        if food is None:
            self._food.show_pile(None)
        else:
            self._food.show_pile(food.pile, food.x, food.y)
        self._bath.show_dish(ctx.bath.dish, time.monotonic())
        self._bell.show_bell(ctx.toys.bell)
        self._mirror.show_mirror(ctx.toys.mirror)
        feathers = ctx.moult.feathers
        for index, window in enumerate(self._feathers):
            window.show_feather(feathers[index] if index < len(feathers) else None)
        flowers = ctx.garden.flowers
        for index, window in enumerate(self._flowers):
            window.show_flower(flowers[index] if index < len(flowers) else None)
        self._show_hive()
        self._effects.show_particles(ctx.effects.particles)
        self._show_speech()
        self._show_start_button()
        if self._settings_window is not None and self._settings_window.isVisible():
            self._show_timer()
        self._play_sounds()
        showing = tuple(w.isVisible() for w in self._layers())
        if _menu_open():
            pass  # leave the order alone while his menu is up: it stays on top
        elif showing != self._showing or time.monotonic() - self._restacked >= RESTACK_EVERY:
            self._showing = showing  # one has just come or gone: order them at once
            self.restack()

    def _update_tray(self) -> None:
        if self._tray is None:
            return
        brain = self._brain
        focus = brain.ctx.focus
        now = brain.ctx.clock()
        words = "" if focus.phase == "off" else describe(focus.phase, focus.left(now), focus.paused)
        self._tray.update(
            needs_you=brain.ctx.hunger.hungry,
            away=isinstance(brain.state, Away),
            can_hide=brain.can_hide(),
            can_feed=brain.food_stacks < MAX_STACKS,
            focus=(focus.phase, focus.fraction_left(now), focus.paused, words.rstrip(".")),
        )

    def _layers(self) -> list:
        return [
            self._mount,
            self._hive,
            *self._flowers,
            *self._feathers,
            self._food,
            self._window,
            self._bath,
            self._branch,
            self._bell,
            self._mirror,
            self._effects,
            self._bubble,
            self._start_button,
        ]

    def restack(self) -> None:
        """Put the windows in their proper order, back to front: the hive and its
        rope behind BEE, so she rests in front of its door; her water dish, branch,
        toys, particles and speech cloud in front of her."""
        self._restacked = time.monotonic()
        back_to_front = self._layers()
        for window in back_to_front:
            if window.isVisible():
                window.raise_()
        for menu in _open_menus():  # his menu, if it's open, above them all
            menu.raise_()

    def _play_sounds(self) -> None:
        ctx = self._brain.ctx
        for name in ctx.sounds:
            if ctx.sound_on:
                self._sound.play(name)
        ctx.sounds.clear()

    def _show_hive(self) -> None:
        hive = self._brain.ctx.hive
        self._mount.show_mount(hive)
        self._hive.show_hive(hive, QGuiApplication.primaryScreen().virtualGeometry())

    # --- Menu -------------------------------------------------------

    def _show_menu(self, where: QPoint) -> None:
        menu = QMenu()
        menu.setStyleSheet(MENU_STYLE)
        panel = QWidgetAction(menu)
        panel.setDefaultWidget(StatusPanel(self._brain.status))
        menu.addAction(panel)
        menu.addSeparator()
        stacks = self._brain.food_stacks
        feed = menu.addAction(f"Feed BEE ({stacks}/{MAX_STACKS})", self._brain.feed)
        feed.setEnabled(stacks < MAX_STACKS)
        if self._brain.at_home:
            menu.addAction("Call BEE out", self._brain.call_out)
        else:
            home = menu.addAction("Send BEE home", self._brain.send_home)
            home.setEnabled(self._brain.can_go_home())
        plant = menu.addAction("Plant a flower", self._brain.plant_flower)
        plant.setEnabled(len(self._brain.ctx.garden.flowers) < MAX_FLOWERS)
        follow = menu.addAction("Follow my mouse", self.toggle_follow)
        follow.setCheckable(True)
        follow.setChecked(self._settings.follow_mouse)
        menu.addAction("Settings…", self.open_settings)  # everything else lives there
        menu.addSeparator()
        menu.addAction("Quit BEE", QApplication.quit)
        menu.aboutToShow.connect(menu.raise_)
        menu.exec(where)

    @property
    def settings(self) -> Settings:
        return self._settings

    def change_settings(self, settings: Settings, *, keep: bool = True) -> None:
        """Take up new settings at once, and keep them unless ``keep`` is false
        (a volume slider still being dragged)."""
        if settings != self._settings:
            old_scale = self._config.scale
            self._settings = settings
            self._config = build_config(settings, self._flags)
            self._brain.ctx.config = self._config
            if settings.sound and not self._brain.ctx.sound_on:
                self._brain.ctx.play("buzz_a")  # a little hello, so you know it's on
            self._brain.ctx.sound_on = settings.sound
            self._sound.set_volume(settings.volume)
            self._apply_life()
            if self._config.scale != old_scale:
                self._resize()
        if keep and self._settings_file is not None:
            self._settings_file.save(settings.to_json())
        if keep and self._settings_window is not None:
            # (Not while the volume is being dragged: the window's own copy has to
            # stay as it was, so letting go is seen as a change and kept.)
            self._settings_window.show_settings(settings, self._settings_window_autostart())

    def _apply_life(self) -> None:
        """Seasons, toys and where she may go, as your settings have them."""
        self._brain.set_follow(self._settings.follow_mouse)
        self._brain.ctx.land_on_windows = self._settings.land_on_windows
        self._brain.ctx.flowers_on = self._settings.flowers
        seasons = self._brain.ctx.seasons
        seasons.enabled, seasons.setting = self._settings.seasons, self._settings.hemisphere
        self._brain.ctx.toys.put_out(frozenset(self._settings.toys))
        self._brain.ctx.reminders.minutes = self._settings.reminder_minutes

    def _settings_window_autostart(self) -> bool | None:
        return self._autostart.enabled()

    def set_autostart(self, on: bool) -> None:
        self._autostart.set(on)
        if self._settings_window is not None:
            self._settings_window.show_settings(self._settings, self._autostart.enabled())

    def open_settings(self, tab: str | None = None) -> None:
        """Show the settings window (at ``tab``, if given): one, reused, brought
        to the front."""
        if self._settings_window is None:
            window = SettingsWindow(
                self._settings,
                scale_locked=self._flags.scale is not None,
                hemisphere_found=self._brain.ctx.seasons.zone_hemisphere,
            )
            window.changed.connect(self.change_settings)
            window.previewed.connect(lambda s: self.change_settings(s, keep=False))
            window.reset_confirmed.connect(self.reset)
            window.autostart_changed.connect(self.set_autostart)
            window.focus_start.connect(self.start_focus)
            window.focus_pause.connect(self.pause_focus)
            window.focus_stop.connect(self.stop_focus)
            if self._voice_files is not None:
                self._add_voice_tabs(window)
            self._settings_window = window
        self._settings_window.show_settings(self._settings, self._settings_window_autostart())
        if tab is not None:
            self._settings_window.show_tab(tab)
        self._show_timer()
        self._settings_window.show()
        self._settings_window.raise_()
        self._settings_window.activateWindow()

    def _add_voice_tabs(self, window: SettingsWindow) -> None:
        voice = self._brain.ctx.voice
        self._words_tab = WordsTab()
        self._words_tab.show_phrases(voice.phrases)
        self._words_tab.edited.connect(lambda p: self.change_voice(voice_with(self.voice, p)))
        self._words_tab.forget.connect(self.forget_word)
        self._words_tab.teach.connect(self.open_teach_box)
        self._show_taught()
        self._sounds_tab = SoundsTab()
        self._sounds_tab.show_sounds(voice.sounds)
        self._sounds_tab.edited.connect(
            lambda s: self.change_voice(voice_with(self.voice, sounds=s))
        )
        self._sounds_tab.play.connect(self._sound.play)
        self._sounds_tab.record.connect(self.open_recorder)
        device, why_not = microphone()
        self._sounds_tab.set_recording(device is not None, why_not)
        window.add_tab(self._words_tab, "Words")
        window.add_tab(self._sounds_tab, "Sounds")

    def open_recorder(self, cue: str) -> None:
        """The recording box, for a sound to replace ``cue``."""
        if self._voice_files is None:
            return
        if self._recorder is not None:
            self._recorder.close()
        self._recorder = RecorderBox(
            self._voice_files.folder, self._keep_recording, self._sound.preview, cue
        )
        self._recorder.show()
        self._recorder.raise_()
        self._recorder.activateWindow()

    def _keep_recording(self, cue: str, path: Path) -> None:
        self.change_voice(voice_with(self.voice, sounds={**self.voice.sounds, cue: path}))
        if self._sounds_tab is not None:
            self._sounds_tab.show_sounds(self.voice.sounds)

    def open_teach_box(self) -> None:
        if self._teach_box is None:
            self._teach_box = TeachBox(self.teach, self._brain.can_learn)
        self._teach_box.show()
        self._teach_box.raise_()
        self._teach_box.activateWindow()

    def teach(self, text: str, moment: str) -> Lesson | None:
        lesson = self._brain.lesson(text, moment)
        if lesson is not None:
            self.save()
            self._show_taught()
        return lesson

    def forget_word(self, text: str) -> None:
        self._brain.ctx.vocabulary.forget(text)
        self.save()
        self._show_taught()

    def _show_taught(self) -> None:
        if self._words_tab is None:
            return
        ctx = self._brain.ctx
        needed = ctx.words_needed()
        self._words_tab.show_taught(
            [(w.text, w.moment, w.lessons, needed) for w in ctx.vocabulary.words]
        )

    @property
    def voice(self) -> Voice:
        return self._brain.ctx.voice

    def change_voice(self, voice: Voice) -> None:
        """New phrases or sounds: used at once, and saved to his voice files."""
        old = self._brain.ctx.voice
        self._brain.ctx.voice = voice
        if voice.sounds != old.sounds:
            self._sound.use(voice.sounds)
        if self._voice_files is not None:
            self._voice_files.save(voice)

    def reset(self) -> None:
        """Start over: he forgets everything he remembers (your settings stay)."""
        self._brain.forget()
        self.save()
        self._show_taught()
        self._render()

    # --- Focus ----------------------------------------------------------------------

    def start_focus(self) -> None:
        ctx = self._brain.ctx
        ctx.focus.plan = self._settings.focus_plan()
        ctx.focus.start(ctx.clock())
        self._focus_changed()

    def pause_focus(self) -> None:
        ctx = self._brain.ctx
        if ctx.focus.paused:
            ctx.focus.resume(ctx.clock())
        else:
            ctx.focus.pause(ctx.clock())
        self._focus_changed()

    def stop_focus(self) -> None:
        self._brain.ctx.focus.stop()
        self._focus_changed()

    def _focus_changed(self) -> None:
        self.save()
        self._render()

    def _show_timer(self) -> None:
        """Keep the Focus tab's time left up to date while the window's open."""
        window = self._settings_window
        if window is None or (not window.isVisible() and not self._timer.isActive()):
            return
        focus = self._brain.ctx.focus
        window.focus.show_timer(focus.phase, focus.left(self._brain.ctx.clock()), focus.paused)

    def _show_start_button(self) -> None:
        """By his head while he waits for you to start the next session."""
        ctx = self._brain.ctx
        if ctx.focus.phase != "waiting" or self._brain.away or not self._window.isVisible():
            self._start_button.show_beside(None, 1, QRect())
            return
        body, px = ctx.body, self._config.px
        side = int(body.facing)
        head = QPoint(round(body.x + side * px(14)), round(body.y - px(16)))
        screen = QGuiApplication.screenAt(head) or QGuiApplication.primaryScreen()
        self._start_button.show_beside(head, side, screen.availableGeometry())

    def toggle_follow(self) -> None:
        self.change_settings(replace(self._settings, follow_mouse=not self._settings.follow_mouse))

    def _show_speech(self) -> None:
        """Put the cloud above him. One anchor whatever he's doing: centred over his
        anchor, just clear of his tallest pose (crest up), or above the hive he's in.
        It glides after him rather than snapping, so turning round, nodding or being
        swung about doesn't make it jump."""
        ctx = self._brain.ctx
        speech = ctx.speech
        if speech is None:
            self._bubble.say(None, QPoint(), QRect())
            self._speech_at = None
            return
        body, px = ctx.body, self._config.px
        target, keep_clear = QPointF(body.x, body.y - px(SPEECH_HEIGHT)), None
        hive = ctx.hive
        if self._brain.at_home and hive is not None and hive.pivot is not None:
            # Hung: beside her, keeping the rope in view.
            half = px(HIVE_WIDTH / 2)
            keep_clear = QRect(
                round(hive.shown_x - half),
                round(hive.pivot[1]),
                round(2 * half),
                round(hive.y - hive.pivot[1]),
            )
            target = QPointF(hive.shown_x, hive.y - px(20))
        if self._speech_at is None or speech is not self._speech_of:
            self._speech_at = target  # a new cloud appears right where it belongs
        else:
            self._speech_at += (target - self._speech_at) * SPEECH_GLIDE
        self._speech_of = speech
        head = self._speech_at.toPoint()
        screen = QGuiApplication.screenAt(head) or QGuiApplication.primaryScreen()
        self._bubble.say(speech.text, head, screen.availableGeometry(), speech.mood, keep_clear)


@dataclass(frozen=True)
class Options:
    flags: Flags
    """What the command line says, to be laid over your settings."""
    sprites: Path | None
    """Aseprite JSON export whose frames replace the built-in ones by name."""
    branch_now: bool = False
    """Grow a branch straight away instead of waiting for one."""
    bath_now: bool = False
    """Put his bath out straight away."""


def parse_args(argv: list[str]) -> Options:
    parser = argparse.ArgumentParser(prog="bee", description="BEE the desktop honeybee.")
    parser.add_argument(
        "--scale", type=int, help="screen pixels per art pixel (overrides your settings)"
    )
    parser.add_argument("--fps", type=int, help=f"frames per second (default {Config.fps})")
    parser.add_argument(
        "--sprites",
        type=Path,
        metavar="SHEET.json",
        help="Aseprite JSON export overriding built-in frames by name",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="short timers for trying things out: flowers every few seconds, hunger every 20 s",
    )
    parser.add_argument(
        "--branch-now",
        action="store_true",
        help="grow a branch for BEE straight away instead of waiting for one",
    )
    parser.add_argument(
        "--bath-now",
        action="store_true",
        help="put BEE's bath out straight away instead of waiting for it",
    )
    parser.add_argument(
        "--season",
        choices=SEASONS,
        help="show this season whatever the date, to try it out",
    )
    args = parser.parse_args(argv)
    if (args.scale is not None and args.scale < 1) or (args.fps is not None and args.fps < 1):
        parser.error("--scale and --fps must be positive")
    flags = Flags(scale=args.scale, fps=args.fps, quick=args.quick, season=args.season)
    return Options(flags, args.sprites, args.branch_now, args.bath_now)


def _png(pixmap: QPixmap) -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice

    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buffer, "PNG")
    return bytes(data.data())


def quiet_bundled_libraries() -> None:
    """In the standalone Linux build, keep the desktop's own add-ons out.

    The binary carries older GTK and GLib than most desktops. At start-up Qt's GTK
    theme would load the desktop's GTK modules (Linux Mint's xapp module) and GLib
    its gvfs modules, which don't fit the older libraries and print warnings. BEE
    needs neither: his menu is styled by hand and he opens no files over the
    network. ``setdefault`` leaves any value the user set alone.
    """
    # Qt's sound support announces its FFmpeg version on every start; he needn't.
    os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.ffmpeg*=false")
    if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORMTHEME", "generic")
        os.environ.setdefault("GIO_MODULE_DIR", "/nonexistent")


def main(argv: list[str] | None = None) -> int:
    options = parse_args(sys.argv[1:] if argv is None else argv)
    quiet_bundled_libraries()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("BEE")
    # Closing his settings (or the teach or record box) must not end him: he quits
    # only from his menu, the tray, or the session ending.
    app.setQuitOnLastWindowClosed(False)

    frames = build_frames()
    custom: frozenset[str] = frozenset()
    if options.sprites is not None:
        try:
            loaded = load_sheet(options.sprites, frames.keys())
            frames.update(loaded)
            custom = frozenset(loaded)
        except (OSError, KeyError, SheetError) as error:
            print(f"bee: cannot load sprites from {options.sprites}: {error}", file=sys.stderr)
            return 2

    # Quit cleanly on Ctrl+C in a terminal, and when the session ends (logout and
    # shutdown send SIGTERM), so what he remembers gets saved. The frame timer gives
    # Python a chance to run the handlers.
    for stop in (signal.SIGINT, signal.SIGTERM):
        signal.signal(stop, lambda *_: app.quit())

    memory = StateFile.default()
    settings_file = StateFile(memory.path.with_name("settings.json"))
    settings_data = settings_file.load()
    settings = Settings.from_json(settings_data)
    if (carried := migrated(settings_data, memory.load())) is not None:
        settings = carried
        settings_file.save(settings.to_json())  # sound on/off moved over from the state file
    config = build_config(settings, options.flags)
    icon = head_icon(frames["perch"], 256)
    app.setWindowIcon(QIcon(icon))  # his settings and the other boxes
    if sys.platform.startswith("linux"):
        ensure_menu_entry(_png(icon))
    autostart = Autostart.for_this_system()
    autostart.refresh()
    pet = Pet(
        config,
        frames,
        branch_now=options.branch_now,
        bath_now=options.bath_now,
        memory=memory,
        settings=settings,
        settings_file=settings_file,
        flags=options.flags,
        autostart=autostart,
        voice_files=VoiceFiles(memory.path.parent),
        custom=custom,
    )
    pet.start()
    return app.exec()
