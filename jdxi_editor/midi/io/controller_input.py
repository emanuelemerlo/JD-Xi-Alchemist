"""
A MIDI controller connected to the computer, to play and control the JD-Xi.

The JD-Xi keeps its own input and output (the app reads tones, follows the
panel, writes programs): the controller is a second, separate input.

- What is played goes to the JD-Xi at once, on the channel of the part chosen
  (the part selected in the app, or a fixed one), whatever channel the
  controller sends on: notes, aftertouch, pitch bend, program change and the
  control changes nobody assigned (modulation, sustain, and the CCs the JD-Xi
  answers to by itself, such as 74 cutoff). It is sent from the MIDI thread,
  under the output's lock: no wait for the interface.
- A note-off goes to the channel its note-on went to, so changing part while
  a key is held leaves no note hanging; closing the port releases them all.
- A control change or a note *assigned* to a control of the app (MIDI Learn:
  :mod:`jdxi_editor.midi.io.controller_assignments`) is not sent to the
  JD-Xi: the app's control moves, and sends its own parameter.
- A copy of every message reaches the interface ~100 times a second
  (:attr:`ControllerInput.message_received`, on the GUI thread), so the
  window's keys, wheels and sliders follow. No Qt is touched from the MIDI
  thread (on macOS that can deadlock CoreMIDI).

The chosen port is opened again if it appears later (the controller plugged
in after the app started), and released if it disappears.
"""

from __future__ import annotations

import threading
from collections import deque
from typing import Callable, Optional

import mido
from decologr import Decologr as log
from PySide6.QtCore import QObject, QTimer, Signal

from jdxi_editor.midi.io.null_port import open_rtmidi_port

PUMP_MS = 10  # the interface takes the queued messages this often
RESCAN_MS = 3000  # a controller plugged in (or out) later

NOTE_OFF, NOTE_ON, POLY_AT, CC, PROGRAM, CHANNEL_AT, PITCH_BEND = (
    0x80, 0x90, 0xA0, 0xB0, 0xC0, 0xD0, 0xE0,
)
# what goes to the JD-Xi on the part's channel
PLAYED = (NOTE_OFF, NOTE_ON, POLY_AT, CC, PROGRAM, CHANNEL_AT, PITCH_BEND)
CC_ALL_NOTES_OFF = 123


class ControllerInput(QObject):
    """The controller's input port, forwarding what is played to the JD-Xi."""

    #: (mido.Message as received, its channel on the JD-Xi or None if not sent),
    #: on the GUI thread
    message_received = Signal(object, object)
    #: the port name when opened, "" when closed
    port_changed = Signal(str)

    def __init__(self, send: Callable[[list[int]], bool],
                 is_assigned: Optional[Callable[[int, int, int], bool]] = None,
                 parent: Optional[QObject] = None):
        """
        :param send: sends raw bytes to the JD-Xi; thread-safe (called on the MIDI thread)
        :param is_assigned: (status kind 0x90/0xB0, channel 0-15, number) -> True if the
            app handles it (MIDI Learn); thread-safe
        """
        super().__init__(parent)
        self._send = send
        self._is_assigned = is_assigned or (lambda kind, channel, number: False)
        self.midi_in, self.backend_error = open_rtmidi_port(_midi_in)
        self.port_name = ""  # the port wanted ("" = none)
        self.open_name = ""  # the port open now
        #: 0-based channel of the part that plays; set from the GUI thread
        self.target_channel = 0
        #: while True nothing is sent to the JD-Xi (MIDI Learn waits for a control)
        self.learning = False
        self._held: dict[int, int] = {}  # note -> channel it was sent on
        self._lock = threading.Lock()
        self._queue: deque = deque(maxlen=2048)
        self._parser = mido.Parser()
        self._pump = QTimer(self)
        self._pump.setInterval(PUMP_MS)
        self._pump.timeout.connect(self._drain)
        self._rescan = QTimer(self)
        self._rescan.setInterval(RESCAN_MS)
        self._rescan.timeout.connect(self.rescan)

    # ------------------------------------------------------------- ports
    def available_ports(self) -> list[str]:
        try:
            return list(self.midi_in.get_ports())
        except Exception:  # the MIDI API can fail while a device comes or goes
            return []

    def choose(self, port_name: str) -> bool:
        """Use *port_name* from now on ("" for none); True if it is open."""
        self.port_name = port_name or ""
        self._close()
        if not self.port_name:
            self._rescan.stop()
            return False
        self._rescan.start()
        return self._open()

    def rescan(self) -> None:
        """Open the chosen port if it has appeared; release it if it has gone."""
        if not self.port_name:
            return
        present = self.port_name in self.available_ports()
        if present and not self.open_name:
            self._open()
        elif not present and self.open_name:
            log.message(f"MIDI controller '{self.open_name}' disconnected", scope="ControllerInput")
            self._close()

    def _open(self) -> bool:
        ports = self.available_ports()
        if self.port_name not in ports:
            return False
        try:
            self.midi_in.open_port(ports.index(self.port_name))
            self.midi_in.ignore_types(sysex=True, timing=True, active_sense=True)
            self.midi_in.set_callback(self._on_midi)
        except Exception as ex:
            log.warning(f"Could not open the MIDI controller '{self.port_name}': {ex}",
                        scope="ControllerInput")
            return False
        self.open_name = self.port_name
        self._pump.start()
        log.message(f"MIDI controller '{self.open_name}' open", scope="ControllerInput")
        self.port_changed.emit(self.open_name)
        return True

    def _close(self) -> None:
        if self.open_name:
            try:
                self.midi_in.cancel_callback()
                self.midi_in.close_port()
            except Exception:
                pass
            self.open_name = ""
            self.release_all()
            self.port_changed.emit("")
        self._pump.stop()

    def close(self) -> None:
        """Release the port (the app is closing)."""
        self._rescan.stop()
        self._close()

    @property
    def is_open(self) -> bool:
        return bool(self.open_name)

    # ------------------------------------------------- the MIDI thread
    def _on_midi(self, event, _data=None) -> None:
        message, _delta = event
        self.handle(list(message))

    def handle(self, data: list[int]) -> Optional[int]:
        """One message from the controller: sent to the JD-Xi (returns the channel it
        went on) or kept for the app (None). Called on the MIDI thread."""
        if not data or data[0] < 0x80 or data[0] >= 0xF0:
            return None
        kind, channel = data[0] & 0xF0, data[0] & 0x0F
        number = data[1] if len(data) > 1 else 0
        sent_on: Optional[int] = None
        assigned = kind in (NOTE_ON, NOTE_OFF, CC) and self._is_assigned(
            NOTE_ON if kind == NOTE_OFF else kind, channel, number)
        if not self.learning and not assigned and kind in PLAYED:
            with self._lock:
                target = self.target_channel
                if kind == NOTE_ON and len(data) > 2 and data[2] > 0:
                    self._held[number] = target
                elif kind == NOTE_OFF or (kind == NOTE_ON and len(data) > 2 and data[2] == 0):
                    target = self._held.pop(number, target)
            out = [kind | (target & 0x0F)] + list(data[1:])
            if self._send(out):
                sent_on = target
        self._queue.append((data, sent_on))
        return sent_on

    def release_all(self) -> None:
        """A note-off for every key still held (the port closed, the part changed)."""
        with self._lock:
            held, self._held = self._held, {}
        for note, channel in held.items():
            self._send([NOTE_OFF | channel, note, 0])

    # ------------------------------------------------------ the GUI thread
    def _drain(self) -> None:
        while self._queue:
            data, sent_on = self._queue.popleft()
            try:
                message = mido.Message.from_bytes(data)
            except (ValueError, TypeError):
                continue
            self.message_received.emit(message, sent_on)


def _midi_in():
    import rtmidi

    return rtmidi.MidiIn()
