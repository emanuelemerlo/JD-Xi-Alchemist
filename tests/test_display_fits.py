#!/usr/bin/env python3
"""The panel display: the tone name never runs into «Oct», whatever face and
size the system gives (Consolas on Windows is wider than the faces here)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication

from jdxi_editor.ui.widgets.digital import display as display_module
from jdxi_editor.ui.widgets.digital.base import display_font
from jdxi_editor.ui.widgets.digital.display import GAP, MARGIN, DigitalDisplay

_APP = QApplication.instance() or QApplication([])


@pytest.mark.parametrize("pixels", [14, 16, 18, 20, 22])
@pytest.mark.parametrize("octave", [0, -2, 3])
def test_tone_and_oct_never_overlap(pixels, octave):
    d = DigitalDisplay()
    d.program_id, d.program_name = "A01", "Unleash Xi"
    d.active_synth, d.tone_name = "D1", "Unknown Tone"  # 12 characters, the JD-Xi's longest
    d.current_octave = octave
    font = display_font(pixels)
    width = 230
    program, tone, oct_text = d.display_lines(font, width)
    metrics = QFontMetrics(font)
    assert MARGIN + metrics.horizontalAdvance(tone) + GAP <= width - MARGIN - metrics.horizontalAdvance(oct_text)
    assert metrics.horizontalAdvance(program) <= width - 2 * MARGIN


def test_short_names_are_not_cut():
    d = DigitalDisplay()
    d.program_id, d.program_name, d.active_synth, d.tone_name = "A01", "Init", "D1", "Init Tone"
    program, tone, _ = d.display_lines(display_font(display_module.DISPLAY_FONT_PX), 230)
    assert (program, tone) == ("A01:Init", "D1:Init Tone")
