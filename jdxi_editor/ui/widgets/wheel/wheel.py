"""

WheelWidget
(c) 2025 JDXI Editor

"""

from PySide6.QtCore import Property, QPropertyAnimation, QRectF, Signal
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
        paintEvent

        :param event: QMouseEvent
        :return: None
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Background and border
        # Set pen for the border
        painter.setPen(QPen(QColor("#000000"), 2))

        # Create a vertical gradient from top to bottom
        gradient = QLinearGradient(self.rect().topLeft(), self.rect().bottomLeft())
        gradient.setColorAt(0.0, QColor("#111111"))
        gradient.setColorAt(0.5, QColor("#333333"))
        gradient.setColorAt(1.0, QColor("#000000"))

        # Set the gradient as the brush for filling
        painter.setBrush(gradient)

        # Draw the rectangle with the gradient fill and border
        painter.drawRect(self.rect())

        # Draw wheel position
        notch_height = 25
        wheel_y = self._notch_centre(self._value) - notch_height / 2
        wheel_rect = QRectF(0, wheel_y, self.width(), int(notch_height))
        # Create a vertical gradient for the wheel
        gradient = QLinearGradient(wheel_rect.topLeft(), wheel_rect.bottomLeft())
        gradient.setColorAt(0.0, QColor("black"))
        gradient.setColorAt(0.5, QColor("#222222"))
        gradient.setColorAt(1.0, QColor("black"))

        painter.setBrush(gradient)
        painter.setPen(QPen(QColor("black"), 2))
        painter.drawRect(wheel_rect)

        # Draw label above the wheel
        painter.save()

        painter.restore()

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
        top, bottom = self._travel()
        if self.bidirectional:
            centre = (top + bottom) / 2
            new_val = (centre - y) / ((bottom - top) / 2)
        else:
            # the modulation wheel rests at the bottom and turns up from there
            new_val = (bottom - y) / (bottom - top)
        self.set_value(new_val)

    # the notch moves between these: drawing and mouse use the same travel
    NOTCH_MARGIN = 20

    def _travel(self) -> tuple[float, float]:
        """The notch's centre at the top (value 1) and at the bottom (0, or -1
        for the pitch wheel)."""
        return float(self.NOTCH_MARGIN), float(self.height() - self.NOTCH_MARGIN)

    def _notch_centre(self, value: float) -> float:
        """Where the notch's centre is drawn for *value*. The pitch wheel rests in
        the middle; the modulation wheel at the bottom (it was drawn from the middle
        up, so it could not be turned back down below the middle)."""
        top, bottom = self._travel()
        if self.bidirectional:
            return (top + bottom) / 2 - value * (bottom - top) / 2
        return bottom - value * (bottom - top)
