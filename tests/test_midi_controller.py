#!/usr/bin/env python3
"""A MIDI controller connected to the computer: what it plays goes to the
JD-Xi on the part's channel; MIDI Learn ties its knobs and buttons to the
app's controls."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mido
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from jdxi_editor.midi.io.controller_assignments import CC, NOTE, Assignments
from jdxi_editor.midi.io.controller_input import ControllerInput
from jdxi_editor.ui.windows.jdxi.controller_learn import ControllerLearn, scale

_APP = QApplication.instance() or QApplication([])


@pytest.fixture
def settings(tmp_path):
    s = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    yield s
    s.sync()


def make_input(assignments=None):
    sent = []
    controller = ControllerInput(send=lambda m: sent.append(list(m)) or True,
                                 is_assigned=assignments.is_assigned if assignments else None)
    return controller, sent


# ------------------------------------------------------------- playing
def test_notes_go_to_the_parts_channel_whatever_the_controller_sends_on():
    controller, sent = make_input()
    controller.target_channel = 2  # Analog
    assert controller.handle([0x9F, 60, 100]) == 2  # sent on channel 16
    assert sent == [[0x92, 60, 100]]


def test_bend_aftertouch_modulation_and_sustain_go_too():
    controller, sent = make_input()
    controller.target_channel = 1
    for message in ([0xE0, 0, 80], [0xD0, 40], [0xB0, 1, 64], [0xB0, 64, 127], [0xB0, 74, 30]):
        controller.handle(message)
    assert [m[0] for m in sent] == [0xE1, 0xD1, 0xB1, 0xB1, 0xB1]


def test_a_note_off_follows_its_note_on_after_a_part_change():
    controller, sent = make_input()
    controller.target_channel = 0
    controller.handle([0x90, 64, 90])
    controller.target_channel = 9  # Drums selected while the key is held
    controller.handle([0x80, 64, 0])
    controller.handle([0x90, 36, 90])
    assert sent == [[0x90, 64, 90], [0x80, 64, 0], [0x99, 36, 90]]


def test_closing_releases_the_keys_held():
    controller, sent = make_input()
    controller.handle([0x90, 60, 100])
    controller.handle([0x90, 67, 100])
    sent.clear()
    controller.release_all()
    assert sorted(sent) == [[0x80, 60, 0], [0x80, 67, 0]]


def test_nothing_goes_to_the_jdxi_while_learning_or_when_assigned(settings):
    assignments = Assignments(settings)
    assignments.assign(CC, 0, 21, "panel:Cutoff")
    controller, sent = make_input(assignments)
    assert controller.handle([0xB0, 21, 50]) is None  # assigned: the app handles it
    controller.learning = True
    assert controller.handle([0x90, 60, 100]) is None
    assert sent == []


def test_system_and_running_status_bytes_are_ignored():
    controller, sent = make_input()
    assert controller.handle([0xF8]) is None
    assert controller.handle([]) is None
    assert sent == []


def test_copies_reach_the_interface_as_mido_messages():
    controller, _sent = make_input()
    seen = []
    controller.message_received.connect(lambda m, ch: seen.append((m, ch)))
    controller.target_channel = 1
    controller.handle([0x90, 60, 100])
    controller._drain()
    assert seen[0][0].type == "note_on" and seen[0][1] == 1


# --------------------------------------------------------- assignments
def test_assignments_are_kept_and_one_knob_drives_one_control(settings):
    a = Assignments(settings)
    a.assign(CC, 0, 21, "panel:Cutoff", "Panel: Cutoff")
    a.assign(CC, 0, 21, "panel:Resonance")  # the same knob, another control
    a.assign(NOTE, 9, 36, "button:player_play")
    again = Assignments(settings)
    assert [x.target for x in again.all()] == ["panel:Resonance", "button:player_play"]
    assert again.is_assigned(NOTE, 9, 36) and not again.is_assigned(CC, 1, 21)
    again.remove("panel:Resonance")
    assert not Assignments(settings).is_assigned(CC, 0, 21)


def test_a_damaged_setting_gives_no_assignments(settings):
    settings.setValue("controller/assignments", "not json")
    assert Assignments(settings).all() == ()


def test_scale():
    assert (scale(0, -63, 63), scale(127, -63, 63), scale(64, 0, 127)) == (-63, 63, 64)


# ---------------------------------------------------------- MIDI Learn
class _Slider(QWidget):
    def __init__(self):
        super().__init__()
        from PySide6.QtWidgets import QSlider

        self.slider = QSlider(self)
        self.slider.setRange(0, 127)

    def setValue(self, value):
        self.slider.setValue(value)


class _Window:
    def __init__(self):
        self.panel_sliders = {}
        self.editors = []


def test_learning_assigns_the_next_knob_and_then_it_moves_the_control(settings):
    window = _Window()
    window.panel_sliders["Cutoff"] = _Slider()
    assignments = Assignments(settings)
    controller, _sent = make_input(assignments)
    learn = ControllerLearn(window, controller, assignments)
    target = learn.resolve("panel:Cutoff")
    learn.start_learning(target)
    assert controller.learning
    learn.on_message(mido.Message("control_change", channel=3, control=21, value=10))
    assert not controller.learning
    assert assignments.find(CC, 3, 21).target == "panel:Cutoff"
    learn.on_message(mido.Message("control_change", channel=3, control=21, value=100))
    assert window.panel_sliders["Cutoff"].slider.value() == 100


def test_a_note_or_a_cc_over_64_presses_an_assigned_button(settings):
    window = _Window()
    button = QPushButton()
    presses = []
    button.clicked.connect(lambda: presses.append(1))
    assignments = Assignments(settings)
    controller, _sent = make_input(assignments)
    learn = ControllerLearn(window, controller, assignments)
    learn.register_button("player_play", lambda: button, "Play")
    assignments.assign(NOTE, 0, 36, "button:player_play")
    assignments.assign(CC, 0, 80, "button:player_play")
    learn.on_message(mido.Message("note_on", note=36, velocity=90))
    learn.on_message(mido.Message("note_off", note=36))
    learn.on_message(mido.Message("control_change", control=80, value=127))
    learn.on_message(mido.Message("control_change", control=80, value=120))  # still held
    assert len(presses) == 1  # the CC 80 replaced the note: one knob per control
    learn.on_message(mido.Message("control_change", control=80, value=0))
    learn.on_message(mido.Message("control_change", control=80, value=127))
    assert len(presses) == 2


def test_an_editor_parameter_follows_its_knob(settings):
    from jdxi_editor.ui.v2.params import ParamInfo, ParamValue

    class _Spec:
        name = "FILTER_CUTOFF"

    class _Block:
        key = "PARTIAL_1"

    class _Editor:
        SYNTH_TYPE = None

    spec = _Spec()
    pv = ParamValue(spec, ParamInfo(group="FILTER", label="Cutoff"), -63, 63)
    editor = _Editor()
    editor.values = {spec: pv}
    editor.block_of = {spec: _Block()}
    window = _Window()
    window.editors = [editor]
    assignments = Assignments(settings)
    controller, _sent = make_input(assignments)
    learn = ControllerLearn(window, controller, assignments)
    assignments.assign(CC, 0, 74, "param:_Editor:PARTIAL_1:FILTER_CUTOFF")
    learn.on_message(mido.Message("control_change", control=74, value=127))
    assert pv.value() == 63
