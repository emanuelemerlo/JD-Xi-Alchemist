"""
jdxi_editor.midi.io.loaded_program
Which program slot the JD-Xi has loaded, and the names read from it.

The program catalogue is filled from what the JD-Xi reports: a slot (bank
select + program change) and five names (the program and its four parts), which
arrive one at a time. They belong together only when all were read after the
program was selected, whoever selected it: the JD-Xi's panel or the app. When
in doubt the slot is unknown, and nothing goes into the catalogue.

- a program change on the program channel, received or sent, starts again: a
  new slot, no names. Its bank is the last bank select in the same direction,
  dropped when a program is selected from the other side
- replies to requests made before it are the previous program's: not taken
- a tone change on a part, or a name written by the app, leaves the slot as it
  is on the JD-Xi but not what is played: nothing more is taken from it
- complete() gives the program once per selection: from then on edits change
  the temporary program, not the slot

Example:
    >>> loaded = LoadedProgram()
    >>> for message in ([0xBF, 0, 85], [0xBF, 32, 0], [0xCF, 64]):
    ...     loaded.sent(message)
    >>> loaded.slot
    'F01'
    >>> for part in PARTS:
    ...     loaded.name_read(part, part.title())
    >>> loaded.complete().program_name
    'Program'
    >>> loaded.complete() is None
    True
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Optional, Sequence

from jdxi_editor.midi.io import program_channel

TONE_PARTS = ("digital_1", "digital_2", "analog", "drum")
PARTS = ("program",) + TONE_PARTS
PART_CHANNELS = (0, 1, 2, 9)
NAME_LENGTH = 12
# where the names are: Program Common and each part's Tone Common
NAME_ADDRESSES = {
    "18000000": "program",
    "19010000": "digital_1",
    "19210000": "digital_2",
    "19420000": "analog",
    "19700000": "drum",
}

PROGRAM_MSB = 85
# bank select LSB -> the letters of its programs 1-64 and 65-128
BANKS = {64: "AB", 65: "CD", 0: "EF", 1: "GH"}
BANKS.update({96 + n: chr(ord("S") + n) for n in range(8)})


def slot_name(msb: Optional[int], lsb: Optional[int], program: Optional[int]) -> Optional[str]:
    """The slot («E01») of a bank select and a program change (0-127), or None."""
    if msb != PROGRAM_MSB or lsb not in BANKS or program is None:
        return None
    letters, half = BANKS[lsb], program // 64
    if half >= len(letters):
        return None
    return f"{letters[half]}{program % 64 + 1:02d}"


@dataclass(frozen=True)
class ReadProgram:
    """A slot and the names read from it."""

    program_number: int  # 0-127
    program_name: str
    msb: int
    lsb: int
    tone_names: dict  # part -> name


class LoadedProgram:
    """The slot loaded on the JD-Xi and the names read since it was selected."""

    def __init__(self) -> None:
        self._lock = threading.RLock()  # the MIDI input, the send queue, the GUI
        self._received_bank: dict[int, int] = {}  # controller (0, 32) -> value
        self._sent_bank: dict[int, int] = {}
        self._since = 0  # requests up to this one were for the previous program
        self.forget()

    def forget(self, order: int = 0) -> None:
        """The slot is not known (disconnected, a program change that failed)."""
        with self._lock:
            self._received_bank.clear()
            self._sent_bank.clear()
            self._start(None, None, None, order)

    def _start(self, msb, lsb, program, order: int) -> None:
        self._msb, self._lsb, self._program = msb, lsb, program
        self._names: dict[str, str] = {}
        self._since = max(self._since, order)
        self.slot: Optional[str] = slot_name(msb, lsb, program)
        self._open = self.slot is not None  # names are still taken

    # --- traffic ----------------------------------------------------------
    def received(self, message: Sequence[int], order: int = 0) -> None:
        """A channel message from the JD-Xi; *order*: the last request sent."""
        self._channel_message(message, order, self._received_bank, self._sent_bank)

    def sent(self, message: Sequence[int], order: int = 0) -> None:
        """A message sent to the JD-Xi."""
        if message and message[0] == 0xF0:
            self._sysex_sent(message)
            return
        if (self._is_program_change(message) and program_channel.problem()):
            self.forget(order)  # the JD-Xi does not take it: which one plays is not known
            return
        self._channel_message(message, order, self._sent_bank, self._received_bank)

    @staticmethod
    def _is_program_change(message: Sequence[int]) -> bool:
        return (len(message) >= 2 and message[0] & 0xF0 == 0xC0
                and message[0] & 0x0F == program_channel.channel())

    def _channel_message(self, message, order, bank, other_bank) -> None:
        if len(message) < 2:
            return
        kind, channel = message[0] & 0xF0, message[0] & 0x0F
        if channel == program_channel.channel():
            if kind == 0xB0 and message[1] in (0, 32) and len(message) > 2:
                with self._lock:
                    bank[message[1]] = int(message[2])
            elif kind == 0xC0:
                with self._lock:
                    other_bank.clear()
                    self._start(bank.get(0), bank.get(32), int(message[1]), order)
        elif kind == 0xC0 and channel in PART_CHANNELS:
            with self._lock:
                self._open = False  # another tone in the temporary program

    def _sysex_sent(self, message: Sequence[int]) -> None:
        """A name written by the app is not the slot's."""
        if len(message) < 14 or message[1] != 0x41 or message[7] != 0x12:
            return
        if bytes(message[8:11]).hex() + "00" in NAME_ADDRESSES and message[11] < NAME_LENGTH:
            with self._lock:
                self._open = False

    # --- names ------------------------------------------------------------
    def is_old(self, request_order: Optional[int]) -> bool:
        """The request was made before the program was selected."""
        with self._lock:
            return request_order is not None and request_order <= self._since

    def name_read(self, part: str, name: Optional[str]) -> None:
        """The name of the program or of a part, read from the JD-Xi."""
        with self._lock:
            if self._open and name:
                self._names[part] = name

    def complete(self) -> Optional[ReadProgram]:
        """The slot with its five names, once; None while something is missing."""
        with self._lock:
            if not self._open or any(part not in self._names for part in PARTS):
                return None
            self._open = False
            return ReadProgram(
                program_number=self._program,
                program_name=self._names["program"],
                msb=self._msb,
                lsb=self._lsb,
                tone_names={part: self._names[part] for part in TONE_PARTS},
            )
