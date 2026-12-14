#!/usr/bin/env python3
"""The wheels: the notch is where the mouse put it, and the modulation wheel
goes back down to 0 (it could only be turned up from the middle)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from jdxi_editor.ui.widgets.wheel.wheel import WheelWidget

_APP = QApplication.instance() or QApplication([])


def _wheel(bidirectional):
    w = WheelWidget(bidirectional=bidirectional)
    w.resize(30, 140)
    return w


def test_the_mod_wheel_rests_at_the_bottom_and_turns_back_down():
    w = _wheel(False)
    top, bottom = w._travel()
    assert w._notch_centre(0.0) == bottom and w._notch_centre(1.0) == top
    w._update_value_from_mouse(int(top))
    assert w.get_value() == pytest.approx(1.0)
    w._update_value_from_mouse(int((top + bottom) / 2))
    assert w.get_value() == pytest.approx(0.5)
    w._update_value_from_mouse(int(bottom) + 10)
    assert w.get_value() == 0.0


@pytest.mark.parametrize("bidirectional", [False, True])
@pytest.mark.parametrize("y", [25, 50, 70, 95, 115])
def test_the_notch_follows_the_mouse(bidirectional, y):
    w = _wheel(bidirectional)
    w._update_value_from_mouse(y)
    assert w._notch_centre(w.get_value()) == pytest.approx(y)


def test_the_pitch_wheel_rests_in_the_middle():
    w = _wheel(True)
    top, bottom = w._travel()
    assert w._notch_centre(0.0) == (top + bottom) / 2
