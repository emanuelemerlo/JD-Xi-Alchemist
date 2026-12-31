"""Reading the 256 user programs: a simulated JD-Xi, time run by hand."""

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from jdxi_editor.midi.io import program_channel
from jdxi_editor.midi.io.loaded_program import PARTS, LoadedProgram
from jdxi_editor.midi.program.program import JDXiProgram
from jdxi_editor.ui.programs import database
from jdxi_editor.ui.windows.jdxi import user_programs_reader as module


class Helper(QObject):
    update_program_name = Signal(str)
    update_tone_name = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.device = SimpleNamespace(loaded=LoadedProgram(), request=self.request)
        self.latency, self.silent, self.now, self.events = 50, {}, 0, []

    def select(self, msb, lsb, pc):
        for message in ([0xBF, 0, msb], [0xBF, 32, lsb], [0xCF, pc]):
            self.device.loaded.sent(message)
        return True

    def request(self, _messages):
        slot = self.device.loaded.slot
        if self.silent.get(slot, 0):
            self.silent[slot] -= 1
            return
        for n, part in enumerate(PARTS):
            self.events.append((self.now + self.latency + 20 * n, slot, part))

    def answer(self, slot, part):
        if slot != self.device.loaded.slot:
            return
        self.device.loaded.name_read(part, f"{slot} {part}")
        if part == "program":
            self.update_program_name.emit(slot)
        else:
            self.update_tone_name.emit(slot, part)


def run(reader, helper):
    """Let the simulated time pass until the reader ends."""
    timer = SimpleNamespace(at=None)
    timer.start = lambda ms: setattr(timer, "at", helper.now + ms)
    timer.stop = lambda: setattr(timer, "at", None)
    reader._timer = timer
    ended = []
    reader.finished.connect(ended.append)
    reader.start()
    while not ended:
        first = min(helper.events, default=None)
        if first is not None and (timer.at is None or first[0] <= timer.at):
            helper.events.remove(first)
            helper.now = first[0]
            helper.answer(*first[1:])
            QApplication.processEvents()
        else:
            helper.now, timer.at = timer.at, None
            reader._step()
    return ended[0]


@pytest.fixture
def helper(monkeypatch, tmp_path):
    QApplication.instance() or QApplication([])
    program_channel.reset()
    monkeypatch.setattr(database, "_db_instance", database.ProgramDatabase(tmp_path / "p.db"))
    return Helper()


def reader_of(helper, slots=module.USER_SLOTS[:70], **options):
    return module.UserProgramsReader(
        helper, helper.select, database.get_database().add_or_replace_program, slots=slots, **options)


@pytest.mark.parametrize("latency", [50, 300, 600, 1500])
def test_slow_answers_skip_nothing(helper, latency):
    helper.latency = latency
    reader = reader_of(helper)
    assert run(reader, helper) is False
    assert reader.saved == list(module.USER_SLOTS[:70]) and reader.unread == []
    for program in database.get_database().get_all_programs():
        assert {program.name, program.analog, program.drums, program.digital_1, program.digital_2} == {
            f"{program.id} {part}" for part in PARTS}


def test_every_user_slot():
    assert len(module.USER_SLOTS) == 256 and module.USER_SLOTS[::64] == ("E01", "F01", "G01", "H01")


def test_no_answer_once_is_asked_again(helper):
    helper.silent = {"E02": 1}
    reader = reader_of(helper, ["E01", "E02", "E03"])
    run(reader, helper)
    assert reader.saved == ["E01", "E02", "E03"]


def test_a_slot_that_never_answers_stays_as_it_was(helper):
    database.get_database().add_or_replace_program(JDXiProgram(id="E02", name="Mine", analog="Bass"))
    helper.silent = {"E02": 99}
    reader = reader_of(helper, ["E01", "E02", "E03"])
    run(reader, helper)
    assert (reader.saved, reader.unread) == (["E01", "E03"], ["E02"])
    assert database.get_database().get_program_by_id("E02").analog == "Bass"


def test_the_genre_is_kept_and_the_listeners_too(helper):
    database.get_database().add_or_replace_program(JDXiProgram(id="E01", name="E01 program", genre="Live"))
    heard = []
    helper.update_tone_name.connect(lambda *names: heard.append(names))
    run(reader_of(helper, ["E01"]), helper)
    assert database.get_database().get_program_by_id("E01").genre == "Live"
    count = len(heard)
    helper.update_tone_name.emit("x", "y")
    assert len(heard) == count + 1
    assert helper._auto_add_enabled is True


def test_stopped(helper):
    reader = reader_of(helper, ["E01", "E02", "E03"])
    reader.reading.connect(lambda _n, slot: slot == "E02" and reader.stop())
    assert run(reader, helper) is True
    assert reader.saved == ["E01"] and helper.device.loaded.slot == "E01"


def test_program_change_not_sent_or_disconnected(helper):
    helper.select = lambda *_a: False
    assert run(reader_of(helper), helper) is True
    assert run(reader_of(Helper(), connected=lambda: False), helper) is True


# --- the playlist's cheat preset
@pytest.fixture
def playlist(monkeypatch):
    from jdxi_editor.ui.editors.playlist import editor as module

    cls = next(c for c in vars(module).values()
               if isinstance(c, type) and "_play_playlist_program" in vars(c))
    waiting, loaded = [], []
    monkeypatch.setattr(module, "QTimer", SimpleNamespace(singleShot=lambda _ms, f: waiting.append(f)))
    monkeypatch.setattr("jdxi_editor.ui.midi.selection_info.send_program_with_expectation",
                        lambda helper, slot, **_k: setattr(helper.device.loaded, "slot", slot))
    rows = [(JDXiProgram(id="E01", name="A"), 183), (JDXiProgram(id="E02", name="B"), None)]
    item = lambda row: SimpleNamespace(data=lambda _role: rows[row][0], text=lambda: "")
    me = SimpleNamespace(
        _cheat_preset_play_generation=0, channel=15, on_program_loaded_callback=None,
        midi_helper=SimpleNamespace(device=SimpleNamespace(loaded=SimpleNamespace(slot=None))),
        playlist_programs_table=SimpleNamespace(
            item=lambda row, _c: item(row), cellWidget=lambda row, _c: row, rowCount=lambda: 2),
        _cheat_preset_combo_from_cell=lambda row: SimpleNamespace(currentData=lambda: rows[row][1]),
        _normalize_cheat_preset_id=lambda value: value, _load_cheat_preset=loaded.append,
        _playing_item=None)
    for name in ("_load_program_from_table", "_load_cheat_preset_after_program"):
        setattr(me, name, getattr(cls, name).__get__(me))
    me.play = lambda row: cls._play_playlist_program(me, SimpleNamespace(row=lambda: row))
    me.wait = lambda: [f() for f in waiting]
    me.loaded = loaded
    return me


def test_cheat_preset_of_the_program_played(playlist):
    playlist.play(0)
    playlist.wait()
    assert playlist.loaded == [183]


def test_no_cheat_preset_on_the_next_program(playlist):
    playlist.play(0)
    playlist.play(1)
    playlist.wait()
    assert playlist.loaded == []


def test_no_cheat_preset_on_a_program_chosen_elsewhere(playlist):
    playlist.play(0)
    playlist.midi_helper.device.loaded.slot = "F10"
    playlist.wait()
    assert playlist.loaded == []
