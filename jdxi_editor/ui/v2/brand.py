"""
JD-Xi Alchemist's mark: drawn in code, so it needs no image file.

A JD-Xi in miniature on a dark tile: black, white keys and red light only,
as the instrument's panel. The original JDXI-Editor logo stays with the original project.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

from jdxi_editor.i18n import tr
from jdxi_editor.project import __display_name__, __origin__

PART_COLOURS = ("#eb5757", "#f2994a", "#a78bfa", "#3fa7f5")


def draw_mark(size: int = 256) -> QPixmap:
    """The square mark (window icon, splash): a JD-Xi in miniature.

    Black panel, red light only, as the instrument: the red display, knobs
    with their red ring, the step LEDs and the mini keys. Below 48 px the
    details that would turn to mush are left out.
    """
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 256.0
    if size <= 32:  # title bars, taskbar: the name, stacked, is what stays readable
        _draw_name_mark(p, size)
        p.end()
        return pm
    small = size < 48  # fewer, bigger elements
    tiny = False
    red = QColor("#ff2a1a")
    tile = QPainterPath()
    tile.addRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 48 * s, 48 * s)
    grad = QLinearGradient(0, 0, 0, size)
    grad.setColorAt(0, QColor("#26272b"))
    grad.setColorAt(1, QColor("#0a0a0c"))
    p.fillPath(tile, grad)
    p.setPen(QPen(QColor("#3a3c41"), max(1.0, 3 * s)))
    p.drawPath(tile)
    # the red display, with a glow
    if tiny:
        display = QRectF(40 * s, 44 * s, 176 * s, 44 * s)
    elif small:
        display = QRectF(40 * s, 40 * s, 176 * s, 32 * s)
    else:
        display = QRectF(36 * s, 36 * s, 104 * s, 26 * s)
    glow = QColor(red)
    glow.setAlpha(70)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glow)
    p.drawRoundedRect(display.adjusted(-4 * s, -4 * s, 4 * s, 4 * s), 8 * s, 8 * s)
    p.setBrush(QColor("#050505"))
    p.drawRoundedRect(display, 5 * s, 5 * s)
    p.setBrush(red)
    _display_text(p, display, red, s)
    # the big category dial: an endless knob, no pointer; the category LED lit
    # on the white circle around it shows where it is (Bass, as in the manual)
    if not small:
        c, r = QPointF(194 * s, 52 * s), 18 * s
        ring = r * 1.42
        p.setPen(QPen(QColor("#d9d9d9"), max(1.0, 1.6 * s)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, ring, ring)
        p.setPen(QPen(QColor("#3a3c41"), max(1.0, 1.5 * s)))
        p.setBrush(QColor("#111214"))
        p.drawEllipse(c, r, r)
        led = max(1.2, 3.2 * s)
        for i in range(8):
            a = math.radians(i * 45 - 90)
            dot = QPointF(c.x() + math.cos(a) * ring, c.y() + math.sin(a) * ring)
            lit = i == 5  # Bass
            if lit:
                halo = QColor(red)
                halo.setAlpha(90)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(halo)
                p.drawEllipse(dot, led * 2.2, led * 2.2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(red if lit else QColor("#4a0f0a"))
            p.drawEllipse(dot, led, led)
    # the other knobs, with their red ring and pointer
    if not tiny:
        knobs = [QPointF(x * s, 116 * s) for x in ((62, 128, 194) if not small else (84, 172))]
        for c in knobs:
            r = (18 if not small else 22) * s
            p.setPen(QPen(red, max(1.2, (4 if not small else 6) * s)))
            p.setBrush(QColor("#111214"))
            p.drawEllipse(c, r, r)
            if not small:
                p.setPen(QPen(QColor("#f2f2f2"), 3.2 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(c, QPointF(c.x() + r * 0.45, c.y() - r * 0.55))
    # the step LEDs
    if not small:
        steps = 8
        step_w = 184 * s / steps
        for i in range(steps):
            r = QRectF(36 * s + i * step_w + 3 * s, 148 * s, step_w - 8 * s, 11 * s)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(red if i % 4 == 0 else QColor("#5a140d"))
            p.drawRoundedRect(r, 3 * s, 3 * s)
    # the mini keys
    if tiny:
        key_top, key_h = 116 * s, 112 * s
    elif small:
        key_top, key_h = 160 * s, 68 * s
    else:
        key_top, key_h = 172 * s, 56 * s
    whites = 7 if not small else 3
    left = 36 * s if not small else 40 * s
    kw = (184 if not small else 176) * s / whites
    for i in range(whites):
        r = QRectF(left + i * kw + 2 * s, key_top, kw - 4 * s, key_h)
        path = QPainterPath()
        path.addRoundedRect(r, 4 * s, 4 * s)
        p.fillPath(path, QColor("#f4f4f4"))
    if not small:
        for i in (0, 1, 3, 4, 5):
            r = QRectF(left + (i + 1) * kw - kw * 0.3, key_top, kw * 0.6, key_h * 0.6)
            path = QPainterPath()
            path.addRoundedRect(r, 3 * s, 3 * s)
            p.fillPath(path, QColor("#0e0f11"))
    p.end()
    return pm


def _display_text(p, display, colour, s) -> None:
    """«JD-Xi» on the display, in a monospaced (LCD-like) bold face, fitted to it."""
    from PySide6.QtGui import QPainterPath

    font = QFont()
    font.setFamilies(["DejaVu Sans Mono", "Consolas", "Menlo", "Courier New", "monospace"])
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setPixelSize(100)
    font.setWeight(QFont.Weight.Bold)
    path = QPainterPath()
    path.addText(0, 0, font, "JD-Xi")
    box = path.boundingRect()
    inset_x, inset_y = 7 * s, 6 * s
    scale = min((display.width() - 2 * inset_x) / box.width(), (display.height() - 2 * inset_y) / box.height())
    p.save()
    p.translate(display.center().x() - box.center().x() * scale, display.center().y() - box.center().y() * scale)
    p.scale(scale, scale)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(colour)
    p.drawPath(path)
    p.restore()


def _draw_name_mark(p: QPainter, size: int) -> None:
    """The small icon: the dark tile with «JD» over «Xi» (white and the panel's
    red, the lettering of the logo), drawn as outlines filling the tile so it
    stays sharp down to 16 px."""
    from PySide6.QtGui import QFont

    s = size / 256.0
    tile = QPainterPath()
    tile.addRoundedRect(QRectF(4 * s, 4 * s, 248 * s, 248 * s), 52 * s, 52 * s)
    grad = QLinearGradient(0, 0, 0, size)
    grad.setColorAt(0, QColor("#26272b"))
    grad.setColorAt(1, QColor("#0a0a0c"))
    p.fillPath(tile, grad)
    font = QFont()
    font.setFamilies(["Segoe UI", "Helvetica Neue", "DejaVu Sans", "Arial"])
    font.setPixelSize(100)
    font.setWeight(QFont.Weight.Black)
    rows = []
    for text in ("JD", "Xi"):
        path = QPainterPath()
        path.addText(0, 0, font, text)
        rows.append(path)
    box_w, box_h, gap = 200 * s, 94 * s, 14 * s  # each row's room in the tile
    # one scale for both rows: the letters of «JD» and «Xi» equally tall
    cap = max(r.boundingRect().height() for r in rows)
    scale = min(min(box_w / r.boundingRect().width() for r in rows), box_h / cap)
    top = (size - 2 * box_h - gap) / 2
    for i, (path, colour) in enumerate(zip(rows, (QColor("#f4f4f4"), QColor("#ff2a1a")))):
        r = path.boundingRect()
        w = r.width() * scale
        x = (size - w) / 2
        y = top + i * (box_h + gap) + (box_h - cap * scale) / 2
        p.save()
        p.translate(x - r.left() * scale, y - r.top() * scale)
        p.scale(scale, scale)
        p.fillPath(path, colour)
        if size <= 24:  # a touch bolder where a pixel is a lot
            p.setPen(QPen(colour, 0.45 / scale))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        p.restore()


# --- the alchemist's flask, beside the name on the splash screen -----------------
# A round flask leaning towards the name, its liquid the panel's red; bubbles
# rise out of it. Drawn on a 100 x 124 grid; t in [0, 1) is the moment of
# its loop (the splash animates it).
FLASK_TILT = -12  # degrees: leaning left, towards the name
FLASK_ASPECT = 100 / 124
# the bubbles rising out of the neck: (start in the loop, radius, sideways drift)
_RISING = ((0.0, 3.4, -10), (0.15, 2.2, 16), (0.31, 2.8, -4), (0.46, 1.8, 20),
           (0.6, 3.0, 8), (0.75, 2.0, -16), (0.89, 2.6, 12))


def paint_flask(p: QPainter, height: float, t: float = 0.3) -> None:
    """The flask *height* tall at the painter's origin (width height x FLASK_ASPECT),
    at moment *t*. The liquid stays level in the leaning flask; the bubbles go up."""
    from PySide6.QtGui import QRadialGradient, QTransform

    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    u = height / 124
    cx, cy, r = 50 * u, 92 * u, 30 * u
    neck_l, neck_r, top, level = 42 * u, 58 * u, 38 * u, 88 * u
    shape = QPainterPath()
    a = math.degrees(math.asin((neck_r - cx) / r))
    shape.moveTo(neck_l, top)
    shape.lineTo(neck_l, cy - r * math.cos(math.radians(a)))
    shape.arcTo(QRectF(cx - r, cy - r, 2 * r, 2 * r), 90 + a, 360 - 2 * a)
    shape.lineTo(neck_r, top)
    lean = QTransform().translate(cx, 120 * u).rotate(FLASK_TILT).translate(-cx, -120 * u)
    flask = lean.map(shape)

    # the liquid, with a slow wave, and its glow
    wave = QPainterPath()
    wave.moveTo(-10 * u, level)
    for i in range(-10, 111, 4):
        wave.lineTo(i * u, level + math.sin(i / 100 * 3 * math.pi + t * 2 * math.pi) * 1.6 * u)
    wave.lineTo(110 * u, 140 * u)
    wave.lineTo(-10 * u, 140 * u)
    wave.closeSubpath()
    liquid = wave.intersected(flask)
    fill = QLinearGradient(0, level, 0, 122 * u)
    fill.setColorAt(0, QColor(255, 92, 70))
    fill.setColorAt(1, QColor(170, 20, 12))
    p.fillPath(liquid, fill)
    box = liquid.boundingRect()
    centre, reach = QPointF(box.center().x(), level + 12 * u), 30 * u  # inside the picture
    glow = QRadialGradient(centre, reach)
    glow.setColorAt(0, QColor(255, 60, 40, 60))
    glow.setColorAt(1, QColor(255, 60, 40, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glow)
    p.drawEllipse(centre, reach, reach)
    p.setPen(Qt.PenStyle.NoPen)
    for k, (fx, radius, speed) in enumerate(((0.3, 3.2, 1.0), (0.55, 2.2, 1.6), (0.7, 2.8, 1.25), (0.45, 1.8, 2.0))):
        ph = (t * speed + k * 0.29) % 1
        bottom = box.bottom() - 4 * u
        y = bottom - ph * (bottom - level - 3 * u)
        x = box.left() + fx * box.width() + math.sin(ph * 6 + k) * 1.5 * u
        p.setBrush(QColor(255, 210, 200, int(200 * (1 - ph * 0.6))))
        p.drawEllipse(QPointF(x, y), radius * u, radius * u)

    # the glass, leaning, with its lip and a highlight
    p.save()
    p.setTransform(lean, True)
    pen = QPen(QColor("#d4d6dc"), 3.4 * u)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(shape)
    p.drawLine(QPointF(cx - 13 * u, top), QPointF(cx + 13 * u, top))
    shine = QPen(QColor(255, 255, 255, 90), 2.2 * u)
    shine.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(shine)
    p.drawArc(QRectF(cx - 23 * u, cy - 23 * u, 46 * u, 46 * u), 120 * 16, 50 * 16)
    p.restore()

    # bubbles rising out of the neck, drifting and fading
    mouth = lean.map(QPointF(cx, top))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for offset, radius, drift in _RISING:
        ph = (t + offset) % 1
        alpha = int(230 * min(1, ph * 5) * min(1, (1 - ph) * 2.2))
        if alpha <= 0:
            continue
        x = mouth.x() + math.sin(ph * math.pi) * drift * u - ph * 6 * u
        y = mouth.y() - 3 * u - ph * 34 * u  # (up to the top of the picture)
        p.setPen(QPen(QColor(255, 190, 180, alpha), 1.5 * u))
        p.drawEllipse(QPointF(x, y), radius * u * (0.7 + 0.5 * ph), radius * u * (0.7 + 0.5 * ph))


def draw_flask(height: int, t: float = 0.3, ratio: float = 2.0) -> QPixmap:
    """The flask as a picture (one moment of it); *height* in logical pixels."""
    pm = QPixmap(int(math.ceil(height * FLASK_ASPECT * ratio)), int(math.ceil(height * ratio)))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    paint_flask(p, height, t)
    p.end()
    return pm


def flask_widget(height: int, animated: bool = True):
    """The flask as a widget; animated, it loops every 3 seconds while shown."""
    from PySide6.QtCore import QElapsedTimer, QSize, QTimer
    from PySide6.QtWidgets import QWidget

    class AlchemistFlask(QWidget):
        PERIOD_MS = 3000

        def __init__(self):
            super().__init__()
            self.setObjectName("alchemistFlask")
            self.setFixedSize(QSize(math.ceil(height * FLASK_ASPECT), height))
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setToolTip(__display_name__)
            self.t = 0.3
            self._clock = QElapsedTimer()
            self._timer = QTimer(self)
            self._timer.setInterval(40)
            self._timer.timeout.connect(self._tick)
            if animated:
                self._clock.start()
                self._timer.start()

        def _tick(self):
            if self.isVisible():
                self.t = (self._clock.elapsed() % self.PERIOD_MS) / self.PERIOD_MS
                self.update()

        def hideEvent(self, event):  # noqa: N802 (Qt)
            self._timer.stop()
            super().hideEvent(event)

        def showEvent(self, event):  # noqa: N802 (Qt)
            if animated and self._clock.isValid():
                self._timer.start()
            super().showEvent(event)

        def paintEvent(self, event):  # noqa: N802 (Qt)
            p = QPainter(self)
            paint_flask(p, self.height(), self.t)
            p.end()

    return AlchemistFlask()


def with_flask(name_label, height: int, gap: int = 0, animated: bool = True):
    """*name_label* with the flask beside it, centred on the text: a QWidget."""
    from PySide6.QtWidgets import QHBoxLayout, QWidget

    box = QWidget()
    box.setObjectName("nameWithFlask")
    box.setStyleSheet("QWidget#nameWithFlask { background: transparent; }")
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(gap or max(3, round(height * 0.12)))
    row.addWidget(name_label, 0, Qt.AlignmentFlag.AlignBottom)
    box.flask = flask_widget(height, animated)
    row.addWidget(box.flask, 0, Qt.AlignmentFlag.AlignBottom)
    row.addStretch()
    return box


def icon() -> QIcon:
    out = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        out.addPixmap(draw_mark(size))
    return out


def origin_line() -> str:
    """'based on JDXI-Editor by Mark Brooks', translated."""
    project, _, author = __origin__.partition(" by ")
    return tr("based on {project} by {author}").format(project=project, author=author)


def title_font(size: int) -> QFont:
    font = QFont()
    font.setFamilies(["Myriad Pro", "Segoe UI", "Helvetica Neue", "Arial"])
    font.setPixelSize(size)
    font.setWeight(QFont.Weight.Bold)
    return font


__all__ = ["draw_flask", "draw_mark", "icon", "with_flask", "origin_line", "title_font", "__display_name__"]
