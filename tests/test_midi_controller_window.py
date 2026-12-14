#!/usr/bin/env python3
"""The MIDI controller in the real main window: the part it plays follows Part
Select, the keys it plays light, its assigned knobs move the panel and editor
controls, the right-click menu finds the controls."""

import os
import sys

sys.path.insert(0, os.path.abspath("."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mido
import pytest
from PySide6.QtWidgets import QApplication

_APP = QApplication.instance() or QApplication([])

from jdxi_editor.core.synth.type import JDXiSynth
from jdxi_editor.midi.io.controller_assignments import CC


@pytest.fixture(scope="module")
def window():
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
    w.controller.assignments.clear()
    yield w
    w.controller.assignments.clear()
    w.close()
    own.device.requests.clear()
    from PySide6.QtCore import QCoreApplication, QEvent

    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture
def sent(window):
    out = []
    controller_input = window.controller.input
    original = controller_input._send
    controller_input._send = lambda m: out.append(list(m)) or True
    yield out
    controller_input._send = original


def test_the_controller_plays_the_part_selected(window, sent):
    window._select_synth(JDXiSynth.ANALOG_SYNTH)
    window.controller.input.handle([0x90, 60, 100])
    window._select_synth(JDXiSynth.DIGITAL_SYNTH_2)
    window.controller.input.handle([0x80, 60, 0])
    window.controller.input.handle([0x90, 62, 100])
    window.controller.input.handle([0x80, 62, 0])
    assert sent == [[0x92, 60, 100], [0x82, 60, 0], [0x91, 62, 100], [0x81, 62, 0]]


def test_a_fixed_part_ignores_part_select(window, sent):
    window.controller.part = JDXiSynth.DRUM_KIT
    window.controller.update_target()
    try:
        window._select_synth(JDXiSynth.DIGITAL_SYNTH_1)
        window.controller.input.handle([0x90, 36, 100])
        assert sent[-1] == [0x99, 36, 100]
    finally:
        window.controller.part = "selected"
        window.controller.update_target()


def test_the_key_played_lights_on_the_window(window, sent):
    window._select_synth(JDXiSynth.DIGITAL_SYNTH_1)
    window.controller.input.handle([0x90, 60, 100])
    window.controller.input._drain()
    key = window.piano_keyboard._keys_by_note[60]
    assert key.is_pressed
    window.controller.input.handle([0x80, 60, 0])
    window.controller.input._drain()
    assert not key.is_pressed


def test_an_assigned_knob_moves_a_panel_slider(window, sent):
    name = next(iter(window.panel_sliders))
    slider = window.panel_sliders[name]
    window.controller.assignments.assign(CC, 0, 21, f"panel:{name}")
    window.controller.input.handle([0xB0, 21, 127])
    window.controller.input._drain()
    assert slider.slider.value() == slider.slider.maximum()
    assert sent == []  # the slider sends its own CC; the controller's is not passed on
    window.controller.assignments.clear()


def test_right_click_finds_panel_sliders_editor_knobs_and_buttons(window):
    learn = window.controller.learn
    name, slider = next(iter(window.panel_sliders.items()))
    assert learn.target_at(slider.slider).key == f"panel:{name}"
    assert learn.target_at(window.part_buttons["analog"]).key == "button:part_analog"
    from jdxi_editor.ui.v2.widgets import Knob

    knobs = [k for editor in window.editors for k in editor.findChildren(Knob)]
    assert knobs, "no editor knob to try"
    target = learn.target_at(knobs[0].dial)
    assert target is not None and target.key.startswith("param:")
    # the key finds the same parameter again
    resolved = learn.resolve(target.key)
    assert resolved is not None
    resolved.apply(127, False)
    assert knobs[0].pv.value() == knobs[0].pv.maximum


def test_midi_configuration_shows_the_controller_section(window):
    from jdxi_editor.ui.windows.midi.config_dialog import MIDIConfigDialog

    dialog = MIDIConfigDialog(window.midi_helper, parent=window, controller=window.controller)
    assert dialog.controller_combo.itemData(0) == ""  # None
    assert dialog.controller_part.currentData() == "selected"
    dialog.reject()
