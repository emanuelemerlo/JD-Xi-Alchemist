"""
Instrument window proportions follow the JD-Xi (562 x 236 mm, 2.38 : 1).

- the panel is drawn exactly PANEL_HEIGHT tall (no stretching or cropping)
- the step row and the round buttons sit along the bottom edge of the panel
- panel and keyboard split the depth about 56 / 44 %, as in Roland's top view
"""

import os
import sys

sys.path.insert(0, os.path.abspath("."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

_APP = QApplication.instance() or QApplication([])

from jdxi_editor.core.jdxi import JDXi
from jdxi_editor.ui.image.instrument import draw_instrument_pixmap


@pytest.fixture(scope="module")
def window():
    """
    The Instrument window on its own MidiIOHelper (the class is a singleton):
    the window connects lambdas to the helper's signals, which outlive it and
    would send read requests whenever later tests use the shared helper.
    """
    from jdxi_editor.midi.io.helper import MidiIOHelper
    from jdxi_editor.ui.windows.jdxi.instrument import JDXiInstrument

    shared = MidiIOHelper._instance
    MidiIOHelper._instance = None
    try:
        w = JDXiInstrument()
    finally:
        own = MidiIOHelper._instance
        MidiIOHelper._instance = shared
    w.show()
    for _ in range(10):
        _APP.processEvents()
    yield w
    w.close()
    own.device.requests.clear()
    from PySide6.QtCore import QCoreApplication, QEvent

    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_panel_image_is_the_panel():
    pixmap = draw_instrument_pixmap()
    assert pixmap.height() == JDXi.UI.Dimensions.INSTRUMENT.PANEL_HEIGHT


def test_proportions_match_the_jdxi(window):
    panel = window.panel_container.height()
    keys = window.keys_area.height()
    assert panel == JDXi.UI.Dimensions.INSTRUMENT.PANEL_HEIGHT
    ratio = window.width() / (panel + keys)
    assert 2.30 <= ratio <= 2.50  # JD-Xi 2.38
    assert 0.52 <= panel / (panel + keys) <= 0.60


def test_bottom_row_sits_on_the_panel_edge(window):
    panel = window.panel_container

    def bottom(widget):
        return widget.mapTo(panel, widget.rect().bottomLeft()).y()

    edge = panel.height()
    for widget in [*window.sequencer_buttons, window.octave_down, window.key_hold_button, window.favorite_button]:
        assert edge - 20 <= bottom(widget) <= edge, widget


def test_finish_matte_body_and_glossy_panel():
    from PySide6.QtGui import QColor

    from jdxi_editor.ui.image.instrument import PANEL_INSET
    from jdxi_editor.ui.style.editor_style import BODY_PROPERTY, AppEditorStyle

    image = draw_instrument_pixmap().toImage()
    body = QColor(image.pixel(2, 2))  # outside the panel inset
    panel = QColor(image.pixel(PANEL_INSET + 40, image.height() - PANEL_INSET - 10))
    assert 18 <= body.red() <= 40  # the chassis: matte black, all black as the JD-Xi
    assert panel.red() <= body.red() - 8  # the panel on it: glossy, a deeper black
    sheet = AppEditorStyle.editor_stylesheet()
    assert f'QWidget[{BODY_PROPERTY}="true"]' in sheet and "background-image" in sheet
    # Groups are JD-Xi sections (centred title over one accent rule); the
    # glossy black is on the editors' outer panels (the sheen rule)
    group = sheet.split("QGroupBox {")[1].split("}")[0]
    assert "background: transparent" in group and f"border-top: 1px solid {AppEditorStyle.ACCENT}" in group
    assert "subcontrol-position: top center" in sheet.split("QGroupBox::title {")[1].split("}")[0]
    assert "border-image" in sheet.split('QTabWidget[jdxiSheen="true"]::pane {')[1].split("}")[0]


def test_a_bigger_window_keeps_the_instrument_as_it_is(window):
    """Maximised: the body grows around the instrument, which keeps its size and layout."""
    stage = window.instrument_stage
    before = {w: w.mapTo(stage, w.rect().topLeft()) for w in (window.parts_container, window.octave_down,
                                                              window.piano_keyboard, window.sequencer_buttons[0])}
    size = stage.size()
    window.resize(window.width() + 600, window.height() + 300)
    for _ in range(10):
        _APP.processEvents()
    assert stage.size() == size
    for widget, pos in before.items():
        assert widget.mapTo(stage, widget.rect().topLeft()) == pos, widget
    centre = stage.mapTo(window, stage.rect().center()).x()
    assert abs(centre - window.width() // 2) <= 2
    assert window.parts_container.parentWidget() is window.panel_container
    # with room around it, the instrument is drawn as a body with an edge
    body = window.centralWidget().body_rect()
    assert body is not None and body.contains(stage.geometry().toRectF())


def test_at_its_own_size_the_window_is_the_instrument(window):
    window.fit_to_instrument()
    for _ in range(5):
        _APP.processEvents()
    assert window.centralWidget().body_rect() is None


def test_starts_and_comes_back_at_its_own_size(window):
    """A saved maximised state could not be brought back on Windows: always the instrument's size."""
    window.showMaximized()
    window.fit_to_instrument()
    for _ in range(5):
        _APP.processEvents()
    assert not window.isMaximized()
    assert window.size() == window.minimumSizeHint().expandedTo(window.minimumSize())


def test_editor_buttons_do_not_stay_lit(window):
    for button in (window.vocal_effects_button, window.effects_button):
        assert not button.isCheckable()


def test_displays_on_solid_black():
    from jdxi_editor.ui.style.editor_style import AppEditorStyle

    assert AppEditorStyle.LCD_BG_EDGE == AppEditorStyle.LCD_BG_MID == AppEditorStyle.LCD_BG_GLOW == "#000000"


def test_panel_labels_are_printed_in_one_red(window):
    """They were in three reds, the darkest hard to read on the black panel."""
    from PySide6.QtWidgets import QLabel

    from jdxi_editor.ui.windows.jdxi.panel_look import PRINT_RED

    printed = {
        "Part Select", "Digital Synth 1", "Digital Synth 2", "Drums", "Analog Synth",
        "Arpeggiator", "Program", "Tone", "Down", "Up", "On", "Key Hold", "Vocoder",
        "Effects", "Cutoff", "Fav.", "MIDI IN:", "MIDI OUT:",
    }
    colours = {
        label.text(): label.palette().windowText().color().name()
        for label in window.findChildren(QLabel)
        if label.text() in printed and label.isVisible()  # not the hidden editors' labels
    }
    assert colours == dict.fromkeys(printed, PRINT_RED)


def test_the_maximised_body_has_square_corners(window):
    """As the instrument's: the body's own pixels reach its corners (they were rounded off)."""
    from jdxi_editor.ui.windows.jdxi.body_area import SURFACE

    window.resize(window.width() + 600, window.height() + 300)
    for _ in range(10):
        _APP.processEvents()
    area = window.centralWidget()
    body = area.body_rect().toRect()
    image = area.grab().toImage()
    ratio = image.devicePixelRatio()
    for x, y in ((body.left() + 3, body.top() + 3), (body.right() - 3, body.top() + 3),
                 (body.left() + 3, body.bottom() - 3), (body.right() - 3, body.bottom() - 3)):
        colour = image.pixelColor(round(x * ratio), round(y * ratio))
        assert colour.red() > 2 * colour.blue() and colour.name() != SURFACE  # the red sides, up to the corner
    window.fit_to_instrument()
