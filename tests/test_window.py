"""Mouse gestures on the pet window: clicks, double-clicks, drags."""

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPixmap, QRegion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bee.ui.sprites import Sprite
from bee.ui.window import PetWindow


@pytest.fixture
def window():
    pixmap = QPixmap(40, 40)
    pixmap.fill(Qt.GlobalColor.white)
    win = PetWindow(drag_threshold=4)
    win.show_sprite(Sprite(pixmap, QRegion(0, 0, 40, 40)), QPoint(0, 0))
    win.show()
    events = []
    win.clicked.connect(lambda: events.append("click"))
    win.double_clicked.connect(lambda: events.append("double"))
    win.grabbed.connect(lambda *_: events.append("grab"))
    win.released.connect(lambda: events.append("release"))
    yield win, events
    win.close()


def wait_out_double_click_interval():
    QTest.qWait(QApplication.styleHints().mouseDoubleClickInterval() + 80)


def test_a_single_click_is_a_poke_once_no_second_click_follows(window):
    win, events = window
    QTest.mouseClick(win, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
    assert events == []  # held back: it might be the start of a double-click
    wait_out_double_click_interval()
    assert events == ["click"]


def test_a_double_click_is_not_also_a_poke(window):
    win, events = window
    QTest.mouseDClick(win, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
    wait_out_double_click_interval()
    assert events == ["double"]


def test_pressing_and_moving_is_a_drag_not_a_click(window):
    win, events = window
    QTest.mousePress(win, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
    QTest.mouseMove(win, QPoint(40, 30))
    QTest.mouseRelease(win, Qt.MouseButton.LeftButton, pos=QPoint(40, 30))
    wait_out_double_click_interval()
    assert events == ["grab", "release"]


# --- Catching overlay and hive window ------------------------------------------


def test_the_hive_window_reports_drags():
    from bee.config import Config
    from bee.ui.hive_window import HiveWindow

    hive = HiveWindow(Config(), drag_threshold=4)
    hive.show()
    events = []
    hive.grabbed.connect(lambda *_: events.append("grab"))
    hive.dragged.connect(lambda *_: events.append("drag"))
    hive.released.connect(lambda: events.append("release"))
    middle = QPoint(hive.width() // 2, hive.height() // 2)
    QTest.mousePress(hive, Qt.MouseButton.LeftButton, pos=middle)
    QTest.mouseMove(hive, middle + QPoint(30, -40))
    QTest.mouseRelease(hive, Qt.MouseButton.LeftButton, pos=middle + QPoint(30, -40))
    assert events[0] == "grab" and "drag" in events and events[-1] == "release"
    hive.close()


def test_a_sprite_near_the_desktop_edge_is_trimmed_not_moved():
    """A window manager would push a window that sticks off the screen back on,
    shifting him; so the window is trimmed and the sprite drawn offset in it."""
    from PySide6.QtCore import QRect

    pixmap = QPixmap(40, 40)
    pixmap.fill(Qt.GlobalColor.red)
    win = PetWindow(drag_threshold=4)
    desktop = QRect(0, 0, 800, 600)
    win.show_sprite(Sprite(pixmap, QRegion(0, 0, 40, 40)), QPoint(-15, 100), desktop)
    assert win.geometry() == QRect(0, 100, 25, 40)
    win.show_sprite(Sprite(pixmap, QRegion(0, 0, 40, 40)), QPoint(780, 100), desktop)
    assert win.geometry() == QRect(780, 100, 20, 40)
    win.show_sprite(Sprite(pixmap, QRegion(0, 0, 40, 40)), QPoint(300, 100), desktop)
    assert win.geometry() == QRect(300, 100, 40, 40)


def test_wholly_off_the_desktop_his_window_hides_rather_than_being_pulled_back():
    """Flying off the side (Hide) and back in: once the sprite's entirely off the
    desktop, a window there would be pushed back on screen by the window manager,
    so he'd flash up at the edge. It's hidden instead, and shown again on the way in."""
    from PySide6.QtCore import QRect

    pixmap = QPixmap(40, 40)
    sprite = Sprite(pixmap, QRegion(0, 0, 40, 40))
    win = PetWindow(drag_threshold=4)
    desktop = QRect(0, 0, 800, 600)
    win.show_sprite(sprite, QPoint(790, 100), desktop)
    assert win.isVisible() and win.geometry() == QRect(790, 100, 10, 40)
    win.show_sprite(sprite, QPoint(801, 100), desktop)
    assert not win.isVisible()
    win.show_sprite(sprite, QPoint(-60, 100), desktop)
    assert not win.isVisible()
    win.show_sprite(sprite, QPoint(-30, 100), desktop, show=False)
    assert not win.isVisible()  # not until the app says so
    win.show_sprite(sprite, QPoint(-30, 100), desktop)
    assert win.isVisible() and win.geometry() == QRect(0, 100, 10, 40)
    win.close()


def test_hiding_he_never_shows_off_the_desktop(make_pet):
    """The whole flight off the side and back: his window is either hidden or on
    the desktop, never pulled back to the edge."""
    from PySide6.QtGui import QGuiApplication

    pet = make_pet()
    brain, desktop = pet._brain, QGuiApplication.primaryScreen().virtualGeometry()
    assert brain.hide()

    def fly(seconds):
        for _ in range(round(seconds / 0.05)):
            brain.tick(0.05)
            pet._render()
            body = brain.ctx.body
            if pet._window.isVisible():
                assert pet._window.geometry().intersects(desktop)
                # Drawn where he is, not pushed back: his anchor is within the window.
                assert (
                    pet._window.geometry()
                    .adjusted(-2, 0, 2, 0)
                    .contains(
                        round(min(max(body.x, desktop.left()), desktop.right())),
                        pet._window.geometry().center().y(),
                    )
                )

    fly(8)
    assert brain.away and not pet._window.isVisible()
    brain.show()
    fly(8)
    assert not brain.away and pet._window.isVisible()


def test_the_speech_cloud_stays_over_him_whatever_he_is_doing():
    """Turning round, switching between side and front views or being swung about
    mustn't throw the cloud around: its tail stays over him."""
    import random

    from bee.app import Pet
    from bee.behavior.body import Facing
    from bee.behavior.states import FrontIdle, Idle
    from bee.config import Config
    from bee.sprites.frames import build_frames

    pet = Pet(Config(), build_frames(), random.Random(1))
    pet.start()
    brain, ctx = pet._brain, pet._brain.ctx
    ctx.body.x = 600

    def tail_x():
        return pet._bubble.x() + pet._bubble._tail_x

    def settle(frames=30):
        for _ in range(frames):
            brain.tick(1 / 30)
            ctx.body.x = 600
            pet._render()

    ctx.say("hello!", 60)
    settle()
    where = tail_x()
    for change in (
        lambda: setattr(ctx.body, "facing", Facing.LEFT),
        lambda: brain.transition(FrontIdle()),
        lambda: setattr(ctx.body, "facing", Facing.RIGHT),
        lambda: brain.transition(Idle()),
    ):
        change()
        brain.tick(1 / 30)
        ctx.body.x = 600
        pet._render()
        assert abs(tail_x() - where) <= 1  # no jump on the change itself
        settle()
        assert abs(tail_x() - where) <= 1
    pet._bubble.close()
    pet._window.close()
