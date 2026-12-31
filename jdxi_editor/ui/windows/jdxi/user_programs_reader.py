"""
jdxi_editor.ui.windows.jdxi.user_programs_reader
Reads the names of the user programs (E-H) from the JD-Xi into the catalogue.

The JD-Xi tells what a slot holds only when it is loaded: each one is selected,
its five names are asked for and, once all came (see LoadedProgram), saved. One
timer drives it, for the slot being read only: a slot that is slow or does not
answer never takes time from the next. After TRIES it is left as it was in the
catalogue and listed in ``unread``.
"""

from __future__ import annotations

from typing import Callable, Optional, Sequence

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from jdxi_editor.midi.io.input_handler import _with_the_users_labels
from jdxi_editor.midi.io.loaded_program import slot_name
from jdxi_editor.midi.program.program import JDXiProgram
from jdxi_editor.midi.sysex.request.midi_requests import MidiRequests
from jdxi_editor.ui.editors.helpers.program import calculate_midi_values

USER_SLOTS = tuple(f"{bank}{n:02d}" for bank in "EFGH" for n in range(1, 65))
LOAD_MS = 1000  # the JD-Xi loads the program
REPLY_MS = 2000  # ... and answers five requests (normally within 0.1 s)
NEXT_MS = 200
TRIES = 3


class UserProgramsReader(QObject):
    """One reading of *slots*. finished(stopped): every slot was done, or not."""

    reading = Signal(int, str)  # how many are done, the slot now being read
    finished = Signal(bool)  # True: stopped before the end

    def __init__(self, helper, select: Callable[[int, int, int], bool],
                 save: Callable[[JDXiProgram], bool], connected: Callable[[], bool] = lambda: True,
                 slots: Sequence[str] = USER_SLOTS, parent: Optional[QObject] = None) -> None:
        """
        :param select: sends bank MSB, LSB and program (0-127); False if not sent
        :param save: puts a program into the catalogue
        """
        super().__init__(parent)
        self._helper, self._select, self._save, self._connected = helper, select, save, connected
        self._slots = list(slots)
        self._index = 0
        self._tries = 0
        self._next_step: Callable[[], None] = self._load
        self._running = False
        self._auto_add = True
        self.saved: list[str] = []
        self.unread: list[str] = []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._step)

    # --- start and end
    def start(self) -> None:
        self._running = True
        # the names are taken here, not by the input handler
        self._auto_add = getattr(self._helper, "_auto_add_enabled", True)
        self._helper._auto_add_enabled = False
        # beside the other listeners; queued: the names come on the MIDI thread
        self._helper.update_program_name.connect(self._name_came, Qt.ConnectionType.QueuedConnection)
        self._helper.update_tone_name.connect(self._name_came, Qt.ConnectionType.QueuedConnection)
        self._load()

    def stop(self) -> None:
        self._end(True)

    def _end(self, stopped: bool) -> None:
        if not self._running:
            return
        self._running = False
        self._timer.stop()
        self._helper._auto_add_enabled = self._auto_add
        self._helper.update_program_name.disconnect(self._name_came)
        self._helper.update_tone_name.disconnect(self._name_came)
        self.finished.emit(stopped)

    # --- one slot
    def _after(self, milliseconds: int, step: Callable[[], None]) -> None:
        self._next_step = step
        self._timer.start(milliseconds)

    def _step(self) -> None:
        if self._running:
            self._next_step()

    def _load(self) -> None:
        if self._index >= len(self._slots):
            self._end(False)
            return
        slot = self._slots[self._index]
        self.reading.emit(self._index, slot)
        if not self._running:
            return  # cancelled while the progress was shown
        self._tries += 1
        if not self._connected() or not self._select(*calculate_midi_values(slot[0], int(slot[1:]))):
            self._end(True)  # no JD-Xi, or the person keeps the unsaved changes
            return
        self._after(LOAD_MS, self._ask)

    def _ask(self) -> None:
        self._after(REPLY_MS, self._no_answer)
        self._helper.device.request(MidiRequests.PROGRAM_TONE_NAME)

    def _name_came(self, *_names) -> None:
        if self._running:
            self._take()

    def _take(self) -> bool:
        """Save the program if all its names came; True when done with the slot."""
        read = self._helper.device.loaded.complete()
        if read is None or self._index >= len(self._slots):
            return False
        slot = self._slots[self._index]
        if slot_name(read.msb, read.lsb, read.program_number) != slot:
            return False  # another one was chosen on the JD-Xi meanwhile: tried again
        tones = read.tone_names
        program = JDXiProgram(
            id=slot, name=read.program_name, genre="Unknown",
            pc=read.program_number + 1,  # 1-128, as in the factory list
            msb=read.msb, lsb=read.lsb, digital_1=tones["digital_1"],
            digital_2=tones["digital_2"], analog=tones["analog"], drums=tones["drum"])
        self._done(bool(self._save(_with_the_users_labels(program))))
        return True

    def _no_answer(self) -> None:
        if self._take():
            return
        if self._tries < TRIES:
            self._load()
        else:
            self._done(False)

    def _done(self, saved: bool) -> None:
        (self.saved if saved else self.unread).append(self._slots[self._index])
        self._index += 1
        self._tries = 0
        self._after(NEXT_MS, self._load)
