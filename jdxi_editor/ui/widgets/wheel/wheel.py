"""

WheelWidget
(c) 2025 JDXI Editor

"""

from PySide6.QtCore import Property, QPointF, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget


class WheelWidget(QWidget):
    """
    Wheel Widget for Pitch and Mod Wheels
    """

    valueChanged = Signal(float)

    def __init__(
        self,
        parent: object | None = None,
        bidirectional: bool = False,
        label: str = "Wheel",
    ) -> None:
        super().__init__(parent)
        self._value = 0.0
        self.label = label
        self.bidirectional = bidirectional
        self.setMinimumSize(40, 100)
        self.setMouseTracking(True)
        self._drag_active = False
        self._showing = False  # moved by show_value: nothing is sent

        # Smooth snap-back animation
        self.snap_animation = QPropertyAnimation(self, b"value")
        self.snap_animation.setDuration(300)
        # self.snap_animation.setEasingCurve(Qt.EaseOutCubic)

    def get_value(self) -> float:
        return self._value

    def set_value(self, value: float) -> None:
        """
        Move the wheel (mouse, snap-back animation): valueChanged is emitted and
        the subclasses send it to the JD-Xi.

        :param value: float
        :return: None
        """
        clamped = max(-1.0 if self.bidirectional else 0.0, min(1.0, value))
        if clamped != self._value:
            self._value = clamped
            self.update()
            if not self._showing:
                self.valueChanged.emit(self._value)

    def show_value(self, value: float) -> None:
        """Show where the JD-Xi's own wheel is, without sending anything back;
        ignored while the wheel is held with the mouse."""
        if self._drag_active:
            return
        if self.snap_animation.state() == QPropertyAnimation.State.Running:
            self.snap_animation.stop()
        self._showing = True
        try:
            WheelWidget.set_value(self, value)
        finally:
            self._showing = False

    value = Property(float, get_value, set_value)

    def paintEvent(self, event: QMouseEvent) -> None:
        """
        The wheel as on the JD-Xi, seen from above: a black ridged wheel in a
        recessed slot, rounded (lit in the middle, dark at the sides); its
        ridges roll with the value, and its grip, a raised band, shows where it
        is (in the middle for Pitch, at the bottom for Mod at rest).

        :param event: QMouseEvent
        :return: None
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        # --- the slot in the panel
        slot = QRectF(0.5, 0.5, w - 1, h - 1)
        painter.setPen(QPen(QColor("#000000"), 1.5))
        painter.setBrush(QColor("#050506"))
        painter.drawRoundedRect(slot, 3, 3)

        # --- the wheel: a cylinder across its width
        body = slot.adjusted(3, 4, -3, -4)
        cylinder = QLinearGradient(body.topLeft(), body.topRight())
        cylinder.setColorAt(0.0, QColor("#060607"))
        cylinder.setColorAt(0.45, QColor("#2b2b2f"))
        cylinder.setColorAt(0.55, QColor("#2b2b2f"))
        cylinder.setColorAt(1.0, QColor("#060607"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(cylinder)
        painter.drawRoundedRect(body, 2, 2)

        # its ridges, rolling with the value; darker towards the ends, where
        # the wheel turns away
        painter.save()
        painter.setClipRect(body)
        pitch = 6.0
        roll = (self._value * 40.0) % pitch
        y = body.top() - pitch + roll
        while y < body.bottom() + pitch:
            depth = abs((y - body.center().y()) / (body.height() / 2))
            alpha = max(0, int(150 * (1.0 - depth * 0.8)))
            painter.setPen(QPen(QColor(0, 0, 0, alpha), 1.4))
            painter.drawLine(QPointF(body.left() + 1, y), QPointF(body.right() - 1, y))
            painter.setPen(QPen(QColor(255, 255, 255, alpha // 6), 1))
            painter.drawLine(QPointF(body.left() + 1, y + 1.2), QPointF(body.right() - 1, y + 1.2))
            y += pitch
        # the ends turn away into the dark
        shade = QLinearGradient(body.topLeft(), body.bottomLeft())
        shade.setColorAt(0.0, QColor(0, 0, 0, 220))
        shade.setColorAt(0.22, QColor(0, 0, 0, 0))
        shade.setColorAt(0.78, QColor(0, 0, 0, 0))
        shade.setColorAt(1.0, QColor(0, 0, 0, 220))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shade)
        painter.drawRect(body)
        painter.restore()

        # --- the grip where the wheel is (the same travel as before)
        notch_height = 25
        usable_height = self.height() - 40
        center_y = self.height() / 2
        offset = -self._value * (
            usable_height / 2 if self.bidirectional else usable_height
        )
        wheel_y = center_y + offset - notch_height / 2
        grip = QRectF(body.left() - 1, wheel_y, body.width() + 2, notch_height)
        raised = QLinearGradient(grip.topLeft(), grip.bottomLeft())
        raised.setColorAt(0.0, QColor("#4a4a50"))
        raised.setColorAt(0.25, QColor("#26262a"))
        raised.setColorAt(0.8, QColor("#111113"))
        raised.setColorAt(1.0, QColor("#000000"))
        painter.setBrush(raised)
        painter.setPen(QPen(QColor("#000000"), 1))
        painter.drawRoundedRect(grip, 3, 3)
        # its ribs, across
        painter.setPen(QPen(QColor(0, 0, 0, 170), 1.2))
        for i in range(1, 4):
            ry = grip.top() + grip.height() * i / 4
            painter.drawLine(QPointF(grip.left() + 3, ry), QPointF(grip.right() - 3, ry))
        painter.setPen(QPen(QColor(255, 255, 255, 40), 1))
        painter.drawLine(QPointF(grip.left() + 2, grip.top() + 1), QPointF(grip.right() - 2, grip.top() + 1))
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        mousePressEvent

        :param event: QMouseEvent
        :return: None
        """
        self._drag_active = True
        self.snap_animation.stop()
        self._update_value_from_mouse(event.pos().y())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        mouseMoveEvent

        :param event: QMouseEvent
        :return: None
        """
        if self._drag_active:
            self._update_value_from_mouse(event.pos().y())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """
        mouseReleaseEvent

        :param event: QMouseEvent
        :return: None
        """
        self._drag_active = False
        if self.bidirectional:
            self.snap_animation.stop()
            self.snap_animation.setStartValue(self._value)
            self.snap_animation.setEndValue(0.0)
            self.snap_animation.start()

    def _update_value_from_mouse(self, y: int) -> None:
        """
        _update_value_from_mouse

        :param y: int
        :return: None
        """
        h = self.height()
        if self.bidirectional:
            center = h / 2
            new_val = max(-1.0, min(1.0, (center - y) / (h / 2)))
        else:
            new_val = max(0.0, min(1.0, 1.0 - y / h))
        self.set_value(new_val)
