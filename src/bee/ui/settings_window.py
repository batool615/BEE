"""BEE's settings: a small dark window opened from his menu (or the tray).

Changes take effect at once. The window only reports them: the app applies
them, saves them and keeps the window showing what's in force.
"""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from bee.behavior.toys import TOYS
from bee.settings import APPETITE, BATH_EVERY, BRANCH_EVERY, MAX_SCALE, MIN_SCALE, Settings
from bee.ui.focus_tab import FocusTab

STYLE = """
QWidget { background: #1f1a14; color: #f6ecd6; font-size: 13px; }
QTabWidget::pane { border: 1px solid #3b3022; border-radius: 8px; top: -1px; }
QTabBar::tab { background: #2a2218; padding: 8px 18px; border: none;
    border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 2px; }
QTabBar::tab:selected { background: #f5b82e; color: #2a1d05; font-weight: bold; }
QTabBar::tab:hover:!selected { background: #3b3022; }
QComboBox, QPushButton, QLineEdit, QPlainTextEdit, QListWidget, QTableWidget {
    background: #2a2218; border: 1px solid #4a3c28; padding: 5px 10px; border-radius: 6px;
}
QPushButton:hover, QComboBox:hover { background: #3b3022; border-color: #f5b82e; }
QPushButton:disabled, QComboBox:disabled, QCheckBox:disabled, QSlider:disabled { color: #7a6c58; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px;
    border: 1px solid #6a5636; background: #2a2218; }
QCheckBox::indicator:checked { background: #f5b82e; border-color: #f5b82e; }
QSlider::groove:horizontal { height: 6px; background: #3b3022; border-radius: 3px; }
QSlider::sub-page:horizontal { background: #f5b82e; border-radius: 3px; }
QSlider::handle:horizontal { width: 16px; margin: -6px 0; border-radius: 8px; background: #ffd25a; }
QLabel#note { color: #b3a285; }
QHeaderView::section { background: #2a2218; color: #b3a285; border: none; padding: 4px; }
"""
"""Dark and honey-yellow, like her menu."""

BRANCH_WORDS = {"rarely": "Rarely", "sometimes": "Sometimes", "often": "Often"}
APPETITE_WORDS = {"slow": "Slow", "normal": "Normal", "fast": "Fast"}
BATH_WORDS = {"rarely": "Rarely", "sometimes": "Sometimes", "often": "Often"}
HALVES = {"north": "northern", "south": "southern"}


def _combo(words: dict[str, str]) -> QComboBox:
    combo = QComboBox()
    for key, word in words.items():
        combo.addItem(word, key)
    return combo


class GeneralTab(QWidget):
    """Size, sound, how often a branch grows, appetite, start at login, and the
    way to start over."""

    def __init__(self, scale_locked: bool) -> None:
        super().__init__()
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)

        self.size = QComboBox()
        for scale in range(MIN_SCALE, MAX_SCALE + 1):
            self.size.addItem(f"{scale}\u00d7", scale)
        size_row = QHBoxLayout()
        size_row.addWidget(self.size)
        if scale_locked:
            self.size.setEnabled(False)
            note = QLabel("set by --scale")
            note.setObjectName("note")
            size_row.addWidget(note)
        size_row.addStretch()
        form.addRow("Size", size_row)

        self.sound = QCheckBox("On")
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setFixedWidth(140)
        sound_row = QHBoxLayout()
        sound_row.addWidget(self.sound)
        sound_row.addSpacing(10)
        sound_row.addWidget(QLabel("Volume"))
        sound_row.addWidget(self.volume)
        sound_row.addStretch()
        form.addRow("Sound", sound_row)

        assert BRANCH_WORDS.keys() == BRANCH_EVERY.keys()
        assert APPETITE_WORDS.keys() == APPETITE.keys()
        self.branch = _combo(BRANCH_WORDS)
        form.addRow("A branch grows", self.branch)
        self.appetite = _combo(APPETITE_WORDS)
        form.addRow("Appetite", self.appetite)

        self.autostart = QCheckBox("Start BEE when I log in")
        form.addRow("", self.autostart)

        self.reset = QPushButton("Reset BEE…")
        reset_note = QLabel("Forget everything he remembers and start over.")
        reset_note.setObjectName("note")
        reset_row = QVBoxLayout()
        reset_row.addWidget(self.reset, alignment=Qt.AlignmentFlag.AlignLeft)
        reset_row.addWidget(reset_note)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addStretch()
        layout.addLayout(reset_row)

    def show_settings(self, settings: Settings, autostart: bool | None) -> None:
        self.size.setCurrentIndex(self.size.findData(settings.scale))
        self.sound.setChecked(settings.sound)
        self.volume.setValue(round(settings.volume * 100))
        self.volume.setEnabled(settings.sound)
        self.branch.setCurrentIndex(self.branch.findData(settings.branch))
        self.appetite.setCurrentIndex(self.appetite.findData(settings.appetite))
        self.autostart.setEnabled(autostart is not None)
        self.autostart.setChecked(bool(autostart))

    def read(self, settings: Settings) -> Settings:
        return replace(
            settings,
            scale=self.size.currentData() if self.size.isEnabled() else settings.scale,
            sound=self.sound.isChecked(),
            volume=self.volume.value() / 100,
            branch=self.branch.currentData(),
            appetite=self.appetite.currentData(),
        )


def _note(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("note")
    label.setWordWrap(True)
    return label


class LifeTab(QWidget):
    """The things round him: his toys, his bath, and the seasons."""

    def __init__(self, hemisphere_found: str) -> None:
        super().__init__()
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)

        self.toys: dict[str, QCheckBox] = {}
        toys_column = QVBoxLayout()
        for toy, what in TOYS.items():
            box = QCheckBox(what.capitalize())
            self.toys[toy] = box
            toys_column.addWidget(box)
        toys_column.addWidget(_note("Ticked, it's out for him; untick to put it away."))
        form.addRow("Toys", toys_column)

        assert BATH_WORDS.keys() == BATH_EVERY.keys()
        self.baths = _combo(BATH_WORDS)
        form.addRow("His bath comes", self.baths)

        self.seasons = QCheckBox("Show the seasons")
        seasons_column = QVBoxLayout()
        seasons_column.addWidget(self.seasons)
        seasons_column.addWidget(
            _note(
                "A scarf and snow in winter, song in spring, panting on hot "
                "afternoons, falling leaves in autumn, and a dimmer look late in "
                "the evening. From your computer's date only: nothing is looked up."
            )
        )
        form.addRow("Seasons", seasons_column)

        self.hemisphere = QComboBox()
        found = HALVES.get(hemisphere_found, "northern")
        self.hemisphere.addItem(f"From my time zone ({found})", "auto")
        self.hemisphere.addItem("Northern", "north")
        self.hemisphere.addItem("Southern", "south")
        form.addRow("Hemisphere", self.hemisphere)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addStretch()

    def show_settings(self, settings: Settings) -> None:
        for toy, box in self.toys.items():
            box.setChecked(toy in settings.toys)
        self.baths.setCurrentIndex(self.baths.findData(settings.baths))
        self.seasons.setChecked(settings.seasons)
        self.hemisphere.setCurrentIndex(self.hemisphere.findData(settings.hemisphere))
        self.hemisphere.setEnabled(settings.seasons)

    def read(self, settings: Settings) -> Settings:
        return replace(
            settings,
            toys=tuple(toy for toy, box in self.toys.items() if box.isChecked()),
            baths=self.baths.currentData(),
            seasons=self.seasons.isChecked(),
            hemisphere=self.hemisphere.currentData(),
        )


class GardenTab(QWidget):
    """Flowers, following the mouse, and landing on windows."""

    def __init__(self) -> None:
        super().__init__()
        self.flowers = QCheckBox("Grow flowers on my desktop")
        self.follow = QCheckBox("Follow my mouse")
        self.windows = QCheckBox("Land on my windows")
        layout = QVBoxLayout(self)
        for box, note in (
            (
                self.flowers,
                "Flowers sprout now and then. BEE sips their nectar and makes honey.",
            ),
            (
                self.follow,
                "BEE flies after the pointer and hovers by it. Also in her menu.",
            ),
            (self.windows, "BEE perches on the top edges of your open windows."),
        ):
            layout.addWidget(box)
            layout.addWidget(_note(note))
        layout.addStretch()

    def show_settings(self, settings: Settings) -> None:
        self.flowers.setChecked(settings.flowers)
        self.follow.setChecked(settings.follow_mouse)
        self.windows.setChecked(settings.land_on_windows)

    def read(self, settings: Settings) -> Settings:
        return replace(
            settings,
            flowers=self.flowers.isChecked(),
            follow_mouse=self.follow.isChecked(),
            land_on_windows=self.windows.isChecked(),
        )


class SettingsWindow(QWidget):
    """Reports each change as it's made:

    - ``changed``: new settings to apply and keep;
    - ``previewed``: new settings to apply but not keep yet (the volume while its
      slider is being dragged; ``changed`` follows when it's let go);
    - ``autostart_changed``: the start-at-login box was ticked or unticked;
    - ``reset_confirmed``: you asked to reset him and said yes when asked again.
    """

    changed = Signal(object)
    previewed = Signal(object)
    focus_start = Signal()
    focus_pause = Signal()
    focus_stop = Signal()
    autostart_changed = Signal(bool)
    reset_confirmed = Signal()

    def __init__(
        self, settings: Settings, *, scale_locked: bool = False, hemisphere_found: str = "north"
    ) -> None:
        super().__init__(None, Qt.WindowType.Window)
        self.setWindowTitle("BEE settings")
        self.setStyleSheet(STYLE)
        self._settings = settings
        self._autostart: bool | None = None
        self._showing = False
        self.tabs = QTabWidget()
        self.general = GeneralTab(scale_locked)
        self.tabs.addTab(self.general, "General")
        self.life = LifeTab(hemisphere_found)
        self.tabs.addTab(self.life, "Life")
        self.garden = GardenTab()
        self.tabs.addTab(self.garden, "Garden")
        self.focus = FocusTab()
        self.tabs.addTab(self.focus, "Focus")
        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)
        hint = self.sizeHint()
        self.resize(max(440, hint.width()), max(400, hint.height()))
        self.show_settings(settings)

        g = self.general
        for combo in (g.size, g.branch, g.appetite):
            combo.currentIndexChanged.connect(self._edited)
        g.sound.toggled.connect(self._edited)
        g.volume.valueChanged.connect(self._volume_moved)
        g.volume.sliderReleased.connect(self._volume_let_go)
        g.autostart.toggled.connect(self._autostart_toggled)
        g.reset.clicked.connect(self._ask_reset)
        life = self.life
        for box in (*life.toys.values(), life.seasons):
            box.toggled.connect(self._edited)
        for combo in (life.baths, life.hemisphere):
            combo.currentIndexChanged.connect(self._edited)
        for box in (self.garden.flowers, self.garden.follow, self.garden.windows):
            box.toggled.connect(self._edited)
        self.focus.edited.connect(self._edited)
        self.focus.start.connect(self.focus_start.emit)
        self.focus.pause.connect(self.focus_pause.emit)
        self.focus.stop.connect(self.focus_stop.emit)

    def add_tab(self, tab: QWidget, title: str) -> None:
        self.tabs.addTab(tab, title)

    def closeEvent(self, event: QCloseEvent) -> None:
        for i in range(self.tabs.count()):
            flush = getattr(self.tabs.widget(i), "flush", None)
            if flush is not None:
                flush()  # an edit still waiting for the pause in typing
        super().closeEvent(event)

    def show_settings(self, settings: Settings, autostart: bool | None = None) -> None:
        """Show what's in force (changed elsewhere too: the menu's Sounds toggle).
        ``autostart`` is ``None`` where starting at login isn't supported."""
        self._settings, self._autostart = settings, autostart
        self._showing = True
        try:
            self.general.show_settings(settings, autostart)
            self.life.show_settings(settings)
            self.garden.show_settings(settings)
            self.focus.show_settings(settings)
        finally:
            self._showing = False

    def _edited(self, *_: object) -> None:
        if self._showing:
            return
        settings = self._read()
        self.general.volume.setEnabled(settings.sound)
        self.life.hemisphere.setEnabled(settings.seasons)
        if settings != self._settings:
            self._settings = settings
            self.changed.emit(settings)

    def _volume_moved(self, value: int) -> None:
        if self._showing:
            return
        if self.general.volume.isSliderDown():
            self.previewed.emit(replace(self._settings, volume=value / 100))
        else:
            self._edited()  # keyboard or a click on the track: keep it at once

    def _volume_let_go(self) -> None:
        """Let go of the volume: keep where it ended up, even though it's already
        been heard there while dragging."""
        if self._showing:
            return
        self._settings = self._read()
        self.changed.emit(self._settings)

    def _read(self) -> Settings:
        return self.focus.read(self.garden.read(self.life.read(self.general.read(self._settings))))

    def show_tab(self, title: str) -> None:
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i) == title:
                self.tabs.setCurrentIndex(i)

    def _autostart_toggled(self, on: bool) -> None:
        if not self._showing and on != self._autostart:
            self._autostart = on
            self.autostart_changed.emit(on)

    def _ask_reset(self) -> None:
        answer = QMessageBox.question(
            self,
            "Reset BEE?",
            "BEE will forget everything she remembers: her bond with you, her "
            "energy and mood, her flowers, honey and hive, and the words "
            "she's learned or is learning. Dropped pollen and her bath go too.\n\n"
            "Your settings, her phrase and sound files, and your recordings are kept.",
            QMessageBox.StandardButton.Reset | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Reset:
            self.reset_confirmed.emit()
