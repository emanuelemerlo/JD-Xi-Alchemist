"""
The look of the instrument panel, as on the JD-Xi.

Only how the panel's controls are drawn changes here: each button stays the
QPushButton it was (same signals, size and place), and is painted by a
PanelLook instead of its style sheet, so the style sheets the window still
sets on them (part selected, sequencer light show) no longer show.

    rim    round button with a light rim (Part Select, Octave, Arpeggio, Favorite)
    plain  round black button, no rim (Vocoder, Effects: Effects On/Off on the JD-Xi)
    small  small black button with its sign (Program and Tone - +)
    pad    step button: light frame, dark inside

A button is lit while it is checked, held down, or has the property "lit"
(the sequencer's light show sets it): the rim turns red and glows, a pad
glows red inside, as the JD-Xi's lights.

SectionTitle is a section's name as printed on the panel: red capitals over
a red rule that turns down at both ends, across the section's controls.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

# The panel's print and lights
PRINT_RED = "#e8321f"  # text and rules printed on the panel
# The colour of every printed label. Added after a label's own style, whose font
# stays: a label's rank is told by its type (size, weight, capitals), not by its red
PRINT = f"color: {PRINT_RED}; background: transparent;"
DISPLAY_RED = "#ff5a3c"  # the display's text: red, light enough to read on black
LIGHT_RED = QColor(255, 48, 28)  # a lit button
LIGHT_CORE = QColor(255, 140, 110)
RIM_TOP = QColor(236, 236, 238)
RIM_BOTTOM = QColor(128, 129, 134)
CAP_TOP = QColor(46, 46, 50)
CAP_EDGE = QColor(6, 6, 7)

KINDS = ("rim", "plain", "small", "pad")


def is_lit(button: QAbstractButton) -> bool:
    """Checked, held down, or lit by the light show."""
    return bool(button.isChecked() or button.isDown() or button.property("lit"))


def set_lit(button: QAbstractButton, lit: bool) -> None:
    """Light a button without checking it (the sequencer's light show)."""
    if bool(button.property("lit")) != lit:
        button.setProperty("lit", lit)
        button.update()


class PanelLook(QObject):
    """Paints the buttons it is installed on, in one of KINDS."""

    def __init__(self, kind: str, parent: QObject | None = None):
        super().__init__(parent)
        if kind not in KINDS:
            raise ValueError(f"unknown panel look {kind!r}")
        self.kind = kind

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 (Qt)
        kind = event.type()
        if kind == QEvent.Type.Paint and isinstance(obj, QAbstractButton):
            painter = QPainter(obj)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            PAINTERS[self.kind](painter, obj)
            painter.end()
            return True
        if kind in (QEvent.Type.Enter, QEvent.Type.Leave):
            obj.update()
        return False


# every round button of the panel the same size (Part Select, Octave, Arpeggio,
# Program, Tone, Vocoder, Effects, Favorite): no small and large ones mixed;
# 30 crowded the panel's lower edge
ROUND_BUTTON = 26
ROUND_KINDS = ("rim", "plain", "small")


def apply_look(kind: str, *buttons: QAbstractButton) -> None:
    """Draw *buttons* as the JD-Xi's (see KINDS); one PanelLook per button,
    kept alive by it. Round ones take ROUND_BUTTON."""
    for button in buttons:
        if button is None:
            continue
        if kind in ROUND_KINDS:
            button.setFixedSize(ROUND_BUTTON, ROUND_BUTTON)
        look = PanelLook(kind, button)
        button.installEventFilter(look)
        button.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.update()


# --- painting -------------------------------------------------------------


def _round_frame(button: QAbstractButton) -> tuple[QPointF, float]:
    w, h = button.width(), button.height()
    return QPointF(w / 2, h / 2), min(w, h) / 2 - 0.5


def _paint_cap(painter: QPainter, centre: QPointF, radius: float, button: QAbstractButton,
               lit: bool) -> None:
    """The black cap, lit a little from the top left; pressed, a shade darker."""
    down = button.isDown()
    c = QPointF(centre.x(), centre.y() + (0.6 if down else 0))
    cap = QRadialGradient(QPointF(c.x() - radius * 0.35, c.y() - radius * 0.45), radius * 1.5)
    top = CAP_TOP.darker(130) if down else CAP_TOP
    if button.underMouse() and not down:
        top = top.lighter(135)
    cap.setColorAt(0.0, top)
    cap.setColorAt(0.75, QColor(14, 14, 16))
    cap.setColorAt(1.0, CAP_EDGE)
    painter.setPen(QPen(QColor(0, 0, 0, 200), 1))
    painter.setBrush(cap)
    painter.drawEllipse(c, radius, radius)
    if lit:
        # the light through the cap's edge
        glow = QRadialGradient(c, radius)
        glow.setColorAt(0.55, QColor(255, 40, 20, 0))
        glow.setColorAt(1.0, QColor(255, 40, 20, 90))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(c, radius, radius)
    # a soft shine on the top
    shine = QRectF(c.x() - radius * 0.55, c.y() - radius * 0.8, radius * 1.1, radius * 0.6)
    gloss = QLinearGradient(shine.topLeft(), shine.bottomLeft())
    gloss.setColorAt(0.0, QColor(255, 255, 255, 34 if not down else 18))
    gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gloss)
    painter.drawEllipse(shine)


def _paint_lit_ring(painter: QPainter, centre: QPointF, radius: float, width: float) -> None:
    """A red light ring with its halo."""
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for spread, alpha in ((width + 3.0, 45), (width + 1.5, 90)):
        halo = QColor(LIGHT_RED)
        halo.setAlpha(alpha)
        painter.setPen(QPen(halo, spread))
        painter.drawEllipse(centre, radius, radius)
    ring = QLinearGradient(centre.x(), centre.y() - radius, centre.x(), centre.y() + radius)
    ring.setColorAt(0.0, LIGHT_CORE)
    ring.setColorAt(0.5, LIGHT_RED)
    ring.setColorAt(1.0, LIGHT_RED.darker(125))
    painter.setPen(QPen(ring, width))
    painter.drawEllipse(centre, radius, radius)


def paint_rim(painter: QPainter, button: QAbstractButton) -> None:
    """Round button with a light rim; lit, the rim glows red."""
    centre, r = _round_frame(button)
    lit = is_lit(button)
    if not button.isEnabled():
        painter.setOpacity(0.45)
    # the hole in the panel the button sits in
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0))
    painter.drawEllipse(centre, r, r)
    ring_r = r - 2.4
    ring_w = max(2.0, r * 0.17)
    if lit:
        _paint_lit_ring(painter, centre, ring_r, ring_w)
    else:
        rim = QLinearGradient(centre.x(), centre.y() - ring_r, centre.x(), centre.y() + ring_r)
        top = RIM_TOP.lighter(108) if button.underMouse() else RIM_TOP
        rim.setColorAt(0.0, top)
        rim.setColorAt(0.55, QColor(176, 177, 181))
        rim.setColorAt(1.0, RIM_BOTTOM)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(rim, ring_w))
        painter.drawEllipse(centre, ring_r, ring_r)
    _paint_cap(painter, centre, ring_r - ring_w / 2 - 0.6, button, lit)


def paint_plain(painter: QPainter, button: QAbstractButton) -> None:
    """Round black button without a rim; lit, a red ring shows around it."""
    centre, r = _round_frame(button)
    lit = is_lit(button)
    if not button.isEnabled():
        painter.setOpacity(0.45)
    if lit:
        _paint_lit_ring(painter, centre, r - 2.2, 1.8)
    else:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        edge = QColor(70, 70, 76) if button.underMouse() else QColor(44, 44, 48)
        painter.setPen(QPen(edge, 1.4))
        painter.drawEllipse(centre, r - 1.2, r - 1.2)
    _paint_cap(painter, centre, r - 3.4, button, lit)


def paint_small(painter: QPainter, button: QAbstractButton) -> None:
    """Small black button with its sign (- or +) in grey."""
    centre, r = _round_frame(button)
    lit = is_lit(button)
    if not button.isEnabled():
        painter.setOpacity(0.45)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(LIGHT_RED) if lit else QColor(58, 58, 63), 1.2))
    painter.drawEllipse(centre, r - 0.8, r - 0.8)
    _paint_cap(painter, centre, r - 2.2, button, lit)
    text = button.text().strip()
    if text:
        font = QFont(button.font())
        font.setPixelSize(max(9, int(r * 0.95)))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(LIGHT_RED) if lit else QColor(190, 190, 196))
        sign = "−" if text == "-" else text
        painter.drawText(QRectF(0, 0, button.width(), button.height()),
                         int(Qt.AlignmentFlag.AlignCenter), sign)


def paint_pad(painter: QPainter, button: QAbstractButton) -> None:
    """Step button: a light frame round a dark inside; lit, the inside glows red."""
    lit = is_lit(button)
    if not button.isEnabled():
        painter.setOpacity(0.45)
    outer = QRectF(0.5, 0.5, button.width() - 1, button.height() - 1)
    radius = max(2.0, outer.width() * 0.12)
    # the frame: silvery, lit from the top
    frame = QLinearGradient(outer.topLeft(), outer.bottomLeft())
    top = RIM_TOP.lighter(108) if button.underMouse() else RIM_TOP
    frame.setColorAt(0.0, top)
    frame.setColorAt(0.6, QColor(178, 179, 183))
    frame.setColorAt(1.0, RIM_BOTTOM)
    path = QPainterPath()
    path.addRoundedRect(outer, radius, radius)
    painter.setPen(QPen(QColor(0, 0, 0), 1))
    painter.fillPath(path, frame)
    painter.drawPath(path)
    border = max(2.5, outer.width() * 0.13)
    inner = outer.adjusted(border, border, -border, -border)
    if button.isDown():
        inner.translate(0, 0.5)
    inner_path = QPainterPath()
    inner_path.addRoundedRect(inner, radius * 0.5, radius * 0.5)
    if lit:
        glow = QRadialGradient(inner.center(), inner.width() * 0.75)
        glow.setColorAt(0.0, LIGHT_CORE)
        glow.setColorAt(0.45, LIGHT_RED)
        glow.setColorAt(1.0, QColor(150, 18, 8))
        painter.fillPath(inner_path, glow)
        # the light spills on the frame
        spill = QColor(LIGHT_RED)
        spill.setAlpha(110)
        painter.setPen(QPen(spill, 1.6))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(inner.adjusted(-1, -1, 1, 1), radius * 0.6, radius * 0.6)
    else:
        dark = QLinearGradient(inner.topLeft(), inner.bottomLeft())
        dark.setColorAt(0.0, QColor(4, 4, 5))
        dark.setColorAt(1.0, QColor(30, 30, 33))
        painter.fillPath(inner_path, dark)
        painter.setPen(QPen(QColor(0, 0, 0, 180), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(inner_path)


PAINTERS = {"rim": paint_rim, "plain": paint_plain, "small": paint_small, "pad": paint_pad}


# --- section titles -------------------------------------------------------


class SectionTitle(QWidget):
    """A section's name over a red rule, as printed on the JD-Xi:

        FILTER
        ┌────────────┐
    """

    def __init__(self, text: str, parent: QWidget | None = None, size: int = 13,
                 rule: bool = True):
        super().__init__(parent)
        self._text = text.upper()
        self._size = size
        self._rule = rule
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(size + (11 if rule else 4))

    def text(self) -> str:
        return self._text

    def _font(self) -> QFont:
        """Bold capitals at the title's size, smaller if the section is narrower."""
        from PySide6.QtGui import QFontMetricsF

        font = QFont(self.font())
        font.setBold(True)
        size = self._size
        while True:
            font.setPixelSize(size)
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.6 if size > 10 else 0)
            if size <= 9 or QFontMetricsF(font).horizontalAdvance(self._text) <= self.width() - 6:
                return font
            size -= 1

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self._font())
        painter.setPen(QColor(PRINT_RED))
        text_rect = QRectF(0, 0, self.width(), self._size + 3)
        painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignCenter), self._text)
        if self._rule:
            y = self.height() - 5.5
            pen = QPen(QColor(PRINT_RED), 1.6)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            left, right = 3.0, self.width() - 3.0
            painter.drawLine(QPointF(left, y), QPointF(right, y))
            painter.drawLine(QPointF(left, y), QPointF(left, y + 4))
            painter.drawLine(QPointF(right, y), QPointF(right, y + 4))
        painter.end()


# --- sliders ---------------------------------------------------------------

# The panel's sliders: a black cap in a red ring on a dark slot, as the JD-Xi's
# knobs (red-ringed, black). Set on each QSlider itself: the slider widgets
# reset their own style sheet as their value changes, and a style set on the
# QSlider is the one that applies to it.
PANEL_SLIDER = f"""
    QSlider {{ background: transparent; }}
    QSlider::groove:vertical {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #000000, stop:0.5 #1b1b1e, stop:1 #000000);
        border: 1px solid #2c2c30;
        width: 5px;
        border-radius: 2px;
        margin: 2px 0;
    }}
    QSlider::sub-page:vertical, QSlider::add-page:vertical {{
        background: transparent;
    }}
    QSlider::handle:vertical {{
        background: qradialgradient(cx:0.4, cy:0.3, radius:0.8, fx:0.4, fy:0.3,
            stop:0 #3a3a3f, stop:0.7 #121214, stop:1 #050506);
        border: 2px solid {PRINT_RED};
        height: 11px;  /* 15 px with the ring, as wide as it is tall */
        margin: 0 -5px;  /* 5 px either side of the 5 px groove; within it at both ends */
        border-radius: 7px;  /* at most half the drawn cap, or Qt draws a square */
    }}
    QSlider::handle:vertical:hover {{
        border: 2px solid #ff6a50;
    }}
    QSlider::handle:vertical:pressed {{
        border: 2px solid #ff8a70;
        background: qradialgradient(cx:0.5, cy:0.5, radius:0.8, fx:0.5, fy:0.5,
            stop:0 #5a1a12, stop:0.7 #121214, stop:1 #050506);
    }}
    QSlider::handle:vertical:disabled {{
        border: 2px solid #4a1a16;
    }}
"""

SLIDER_NAME = f"""
    color: {PRINT_RED};
    background: transparent;
    font-weight: normal;
"""
