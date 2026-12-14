"""
The MIDI controller in the main window: its port and part from the settings,
the part it plays kept up to date, what it plays shown on the window (keys,
wheels, panel sliders), and MIDI Learn.

Settings:
- ``controller/port``: the controller's MIDI input ("" none);
- ``controller/part``: ``selected`` (the part selected in the app, the default)
  or a part (``DIGITAL_SYNTH_1``, ``DIGITAL_SYNTH_2``, ``ANALOG_SYNTH``,
  ``DRUM_KIT``).
"""

from __future__ import annotations

import time
from typing import Optional

from PySide6.QtCore import QObject, QTimer

from jdxi_editor.core.synth.type import JDXiSynth
from jdxi_editor.i18n import tr
from jdxi_editor.midi.io.controller_assignments import Assignments
from jdxi_editor.midi.io.controller_input import ControllerInput
from jdxi_editor.ui.windows.jdxi.controller_learn import ControllerLearn

PORT_SETTING = "controller/port"
PART_SETTING = "controller/part"
FOLLOW_SELECTED = "selected"
OPEN_DELAY_MS = 1500  # after the JD-Xi's ports

# the parts a controller can play: 0-based MIDI channel
PART_CHANNELS = {
    JDXiSynth.DIGITAL_SYNTH_1: 0,
    JDXiSynth.DIGITAL_SYNTH_2: 1,
    JDXiSynth.ANALOG_SYNTH: 2,
    JDXiSynth.DRUM_KIT: 9,
}


def part_names() -> dict[str, str]:
    """The choices for the part played, as the user reads them."""
    return {
        FOLLOW_SELECTED: tr("The part selected in the app"),
        JDXiSynth.DIGITAL_SYNTH_1: tr("Digital Synth 1"),
        JDXiSynth.DIGITAL_SYNTH_2: tr("Digital Synth 2"),
        JDXiSynth.ANALOG_SYNTH: tr("Analog Synth"),
        JDXiSynth.DRUM_KIT: tr("Drums"),
    }


class ControllerHookup(QObject):
    """Created by the main window once its MIDI helper and follower exist."""

    def __init__(self, window, settings, parent: Optional[QObject] = None):
        super().__init__(parent or window)
        self.window = window
        self.settings = settings
        self.assignments = Assignments(settings)
        helper = window.midi_helper
        self.input = ControllerInput(
            send=getattr(helper, "send_from_controller", lambda _m: False),
            is_assigned=self.assignments.is_assigned,
            parent=self,
        )
        self.learn = ControllerLearn(window, self.input, self.assignments, self)
        self.input.message_received.connect(self.on_message)
        self.part = str(self.settings.value(PART_SETTING, FOLLOW_SELECTED) or FOLLOW_SELECTED)
        self._register_buttons()
        self.update_target()
        QTimer.singleShot(OPEN_DELAY_MS, self, self.restore_port)

    # ------------------------------------------------------------ settings
    def restore_port(self) -> None:
        port = str(self.settings.value(PORT_SETTING, "") or "")
        if port:
            self.input.choose(port)

    def configure(self, port: str, part: str) -> bool:
        """Use *port* and *part* (from MIDI Configuration); saved; True if open."""
        self.settings.setValue(PORT_SETTING, port or "")
        self.part = part or FOLLOW_SELECTED
        self.settings.setValue(PART_SETTING, self.part)
        self.update_target()
        return self.input.choose(port or "")

    @property
    def port(self) -> str:
        return self.input.port_name

    # ---------------------------------------------------------- the part
    def target_part(self):
        if self.part != FOLLOW_SELECTED and self.part in PART_CHANNELS:
            return self.part
        current = getattr(self.window, "current_synth_type", None)
        return current if current in PART_CHANNELS else None

    def update_target(self) -> None:
        """The part selected changed (or the setting): the controller plays it."""
        part = self.target_part()
        if part is not None:
            self.input.target_channel = PART_CHANNELS[part]
        # Vocal FX, Program...: it keeps playing the part it played

    # ---------------------------------------------------------- buttons
    def _register_buttons(self) -> None:
        w = self.window
        names = {
            "digital1": tr("Part Select: Digital Synth 1"),
            "digital2": tr("Part Select: Digital Synth 2"),
            "drums": tr("Part Select: Drums"),
            "analog": tr("Part Select: Analog Synth"),
        }
        for key, name in names.items():
            self.learn.register_button(
                f"part_{key}", lambda key=key: (getattr(w, "part_buttons", None) or {}).get(key), name)
        for attr, name in (
            ("octave_down", tr("Octave Down")),
            ("octave_up", tr("Octave Up")),
            ("arpeggiator_button", tr("Arpeggio On")),
            ("key_hold_button", tr("Arpeggio Key Hold")),
            ("program_down_button", tr("Program −")),
            ("program_up_button", tr("Program +")),
            ("tone_down_button", tr("Tone −")),
            ("tone_up_button", tr("Tone +")),
            ("vocal_effects_button", tr("Vocoder")),
            ("effects_button", tr("Effects")),
        ):
            self.learn.register_button(attr, lambda attr=attr: getattr(w, attr, None), name)
        for action, name in (("play", tr("MIDI Player: Play")), ("stop", tr("MIDI Player: Stop")),
                             ("pause", tr("MIDI Player: Pause"))):
            self.learn.register_button(
                f"player_{action}",
                lambda action=action: getattr(self._player_transport(), f"{action}_button", None),
                name)

    def _player_transport(self):
        for editor in list(getattr(self.window, "editors", []) or []):
            transport = getattr(editor, "transport", None)
            if transport is not None and hasattr(transport, "play_button") and hasattr(
                    editor, "midi_playback_start"):
                return transport
        return None

    # ---------------------------------------------------------- messages
    def on_message(self, message, sent_on) -> None:
        """A message from the controller, on the GUI thread."""
        self.learn.on_message(message, sent_on)
        if sent_on is None:
            return
        follower = getattr(self.window, "follower", None)
        if follower is None:
            return
        # played in the app's name: the follower waits before reading the JD-Xi
        follower._last_input = time.monotonic()
        kind = message.type
        if kind in ("note_on", "note_off"):
            on = kind == "note_on" and message.velocity > 0
            # the key of the note played (light_key takes off the part's octave,
            # which applies to the JD-Xi's own keys, not to the controller's)
            follower.light_key(message.note + 12 * follower.part_octave(sent_on), on, sent_on)
        elif kind in ("pitchwheel", "control_change"):
            follower.on_incoming(message.copy(channel=sent_on))

    def close(self) -> None:
        self.learn.cancel_learning()
        self.input.close()
