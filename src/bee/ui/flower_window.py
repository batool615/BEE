"""A flower on the desktop. Clicks pass through it."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import QWidget

from bee.behavior.garden import Flower
from bee.config import Config
from bee.sprites.flowers import CENTRE, HEIGHT, STAGES, build_flowers
from bee.ui.sprites import frame_to_image


class FlowerWindow(QWidget):
    def __init__(self, config: Config) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("BEE's flower")
        self._config = config
        self._pictures = {
            key: QPixmap.fromImage(frame_to_image(frame, config.scale))
            for key, frame in build_flowers().items()
        }
        self._key: tuple[int, int] | None = None
        self.resize(self._pictures[0, 0].size())

    def show_flower(self, flower: Flower | None) -> None:
        if flower is None:
            self.hide()
            return
        key = (flower.kind, max(0, min(STAGES - 1, int(flower.grown * (STAGES - 1) + 0.001))))
        px = self._config.px
        at = QPoint(round(flower.x - px(CENTRE + 1.5)), round(flower.y - px(HEIGHT + 1)))
        if key != self._key:
            self._key = key
            self.update()
        if self.pos() != at:
            self.move(at)
        if not self.isVisible():
            self.show()

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._key is not None:
            QPainter(self).drawPixmap(0, 0, self._pictures[self._key])
