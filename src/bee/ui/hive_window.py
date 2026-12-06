"""The hive's window, and the window for the chain or shelf it hangs from."""

from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QPointF, QRect, Qt, Signal
from PySide6.QtGui import (
    QContextMenuEvent,
    QGuiApplication,
    QImage,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPixmap,
    QRegion,
)
from PySide6.QtWidgets import QWidget

from bee.behavior.hive import BELOW_FLOOR, Hive
from bee.config import Config
from bee.sprites.hive import (
    CENTRE,
    CHAIN_CENTRE,
    FLOOR,
    build_chain_link,
    build_hive,
    build_shelf,
)
from bee.ui.layering import bypass_window_manager
from bee.ui.sprites import clip_to, frame_to_image, mirror

_FLAGS = (
    Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.Tool
    | Qt.WindowType.WindowDoesNotAcceptFocus
)


def _silhouette(image: QImage) -> QRegion:
    """Each row filled from its first opaque pixel to its last: the hive's whole
    outline, between the bars too, so a click anywhere on it lands on the hive."""
    region = QRegion()
    for y in range(image.height()):
        xs = [x for x in range(image.width()) if image.pixelColor(x, y).alpha()]
        if xs:
            region += QRect(xs[0], y, xs[-1] - xs[0] + 1, 1)
    return region


class HiveWindow(QWidget):
    """The hive, behind BEE as she rests on its board. Drag it with the left
    button; right-click for the menu."""

    grabbed = Signal(float, float)
    dragged = Signal(float, float)
    released = Signal()
    menu_requested = Signal(QPoint)

    def __init__(
        self, config: Config, drag_threshold: int, in_front_of: QWidget | None = None
    ) -> None:
        super().__init__(in_front_of, _FLAGS)
        if in_front_of is not None:
            bypass_window_manager(self)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("BEE's hive")
        self._config = config
        self._threshold = drag_threshold
        image = frame_to_image(build_hive(), config.scale)
        self._pixmap = QPixmap.fromImage(image)
        self._mask = _silhouette(image)
        self._offset = QPoint()
        self._press: QPointF | None = None
        self._dragging = False
        self.resize(self._pixmap.size())
        self.setMask(self._mask)

    def show_hive(self, hive: Hive | None, bounds: QRect | None = None) -> None:
        """Show ``hive``, trimmed to ``bounds`` (the desktop) so no window manager moves
        it off from round BEE."""
        if hive is None:
            self.hide()
            return
        px = self._config.px
        left = round(hive.shown_x - px(CENTRE + 1 + 0.5))
        top = round(hive.y - px(FLOOR + 1))
        shown, offset = clip_to(QRect(QPoint(left, top), self._pixmap.size()), bounds)
        if self.geometry() != shown:
            self.setGeometry(shown)
        if offset != self._offset:
            self._offset = offset
            self.setMask(self._mask.translated(offset))
            self.update()
        if not self.isVisible():
            self.show()
            self.raise_()

    def paintEvent(self, event: QPaintEvent) -> None:
        QPainter(self).drawPixmap(self._offset, self._pixmap)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press, self._dragging = event.globalPosition(), False

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._press is None:
            return
        position = event.globalPosition()
        if not self._dragging:
            if (position - self._press).manhattanLength() < self._threshold:
                return
            self._dragging = True
            self.grabbed.emit(self._press.x(), self._press.y())
        self.dragged.emit(position.x(), position.y())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self.released.emit()
        self._press, self._dragging = None, False

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        self.menu_requested.emit(event.globalPos())


class MountWindow(QWidget):
    """The chain a hung hive hangs from, or the shelf it stands on. Clicks pass through."""

    def __init__(self, config: Config) -> None:
        super().__init__(None, _FLAGS | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("BEE's hive mount")
        self._config = config
        self._link = QPixmap.fromImage(frame_to_image(build_chain_link(), config.scale))
        shelf = frame_to_image(build_shelf(), config.scale)
        self._shelves = {
            -1: QPixmap.fromImage(shelf),
            1: QPixmap.fromImage(mirror(shelf)),
        }
        self._draw: tuple = ()

    def show_mount(self, hive: Hive | None) -> None:
        if hive is None or hive.mount not in ("chain", "shelf"):
            self.hide()
            return
        px = self._config.px
        if hive.mount == "chain":
            assert hive.pivot is not None
            top = QPointF(*hive.pivot)
            hook = QPointF(hive.shown_x, hive.y - px(FLOOR))
            pad = self._link.width()
            box = QRect(
                round(min(top.x(), hook.x()) - pad),
                round(top.y()),
                round(abs(hook.x() - top.x()) + 2 * pad),
                max(1, round(hook.y() - top.y()) + px(2)),
            )
            self._draw = ("chain", top - QPointF(box.topLeft()), hook - QPointF(box.topLeft()))
        else:
            shelf = self._shelves[hive.side]
            screen = QGuiApplication.screenAt(QPoint(round(hive.x), round(hive.y)))
            area = (screen or QGuiApplication.primaryScreen()).availableGeometry()
            left = area.left() if hive.side < 0 else area.right() + 1 - shelf.width()
            top = round(hive.y + px(BELOW_FLOOR)) - px(1)  # the tray's underside on the plank
            box = QRect(left, top, shelf.width(), shelf.height())
            self._draw = ("shelf", hive.side)
        if self.geometry() != box:
            self.setGeometry(box)
        self.update()
        if not self.isVisible():
            self.show()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        if not self._draw:
            return
        if self._draw[0] == "shelf":
            painter.drawPixmap(0, 0, self._shelves[self._draw[1]])
            return
        _, top, hook = self._draw
        link_h = self._link.height()
        length = math.dist((top.x(), top.y()), (hook.x(), hook.y()))
        count = max(1, math.ceil(length / link_h))
        offset = self._config.px(CHAIN_CENTRE + 1 + 0.5)
        for i in range(count):
            t = (i * link_h) / max(length, 1)
            x = top.x() + (hook.x() - top.x()) * t
            y = top.y() + (hook.y() - top.y()) * t
            painter.drawPixmap(round(x - offset), round(y), self._link)
