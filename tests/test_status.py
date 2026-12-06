"""The needs read-out shown in his menu."""

import pytest

from bee.behavior.machine import Brain
from bee.behavior.states import Idle
from bee.ui.status_panel import StatusPanel, clock, rows


def by_title(status):
    return {row.title: row for row in rows(status)}


def test_one_card_each_for_friendship_fullness_energy_happiness_and_honey(ctx):
    status = Brain(ctx, Idle()).status()
    assert [row.title for row in rows(status)] == [
        "Friendship",
        "Fullness",
        "Energy",
        "Happiness",
        "Honey",
    ]


def test_the_bond_bar_shows_how_close_he_feels(ctx):
    brain = Brain(ctx, Idle())
    ctx.bond.level = 0.85
    row = by_title(brain.status())["Friendship"]
    assert row.share == pytest.approx(0.85) and row.value == "85% · devoted"
    ctx.bond.level = 0.2
    assert by_title(brain.status())["Friendship"].value == "20% · grumpy"


def test_the_hunger_bar_is_his_fullness_with_his_odds_beside_it(ctx):
    brain = Brain(ctx, Idle())
    ctx.hunger.fullness = 0.9
    row = by_title(brain.status())["Fullness"]
    assert row.share == pytest.approx(0.9) and row.value == "90% · not peckish"
    ctx.hunger.fullness = 0.2
    status = brain.status()
    row = by_title(status)["Fullness"]
    assert 0 < status.hunger_chance < 1
    assert row.value.startswith("20% · ") and f"{status.hunger_chance:.0%} hungry in" in row.value
    ctx.hunger.hungry = True
    assert by_title(brain.status())["Fullness"].value == "20% · hungry now!"


def test_the_emptier_he_is_the_higher_his_odds(ctx):
    brain = Brain(ctx, Idle())
    ctx.hunger.fullness = 0.5
    half = brain.status().hunger_chance
    ctx.hunger.fullness = 0.2
    assert 0 < half < brain.status().hunger_chance


def test_the_panel_draws(ctx):
    panel = StatusPanel(Brain(ctx, Idle()).status)
    panel.resize(panel.sizeHint())
    assert not panel.grab().isNull()


def test_hovering_a_chip_names_it_and_tells_the_rest(ctx):
    panel = StatusPanel(Brain(ctx, Idle()).status)
    panel.resize(panel.sizeHint())
    panel.grab()  # lays the chips out
    assert panel.row_at(0).title == "Friendship"
    assert panel.row_at(panel.width()).title == "Honey"
    middles = [panel.row_at(chip.center().x()) for chip in panel._chips]
    assert [row.title for row in middles] == [
        "Friendship",
        "Fullness",
        "Energy",
        "Happiness",
        "Honey",
    ]
    assert middles[1].value == "80% · not peckish"  # what the tooltip says


def test_clock():
    assert clock(0) == "0:00" and clock(65.4) == "1:05" and clock(-3) == "0:00"


def test_hovering_the_strip_shows_a_tooltip(ctx):
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QToolTip

    panel = StatusPanel(Brain(ctx, Idle()).status)
    panel.resize(panel.sizeHint())
    panel.show()
    panel.grab()
    at = QPoint(round(panel._chips[1].center().x()), 5)
    assert panel.event(QHelpEvent(QEvent.Type.ToolTip, at, panel.mapToGlobal(at)))
    assert QToolTip.text() == "Fullness: 80% · not peckish"
    panel.hide()
