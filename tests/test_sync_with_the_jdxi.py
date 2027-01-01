"""What is known of the JD-Xi around program changes and writes: replies on
their way, changes that fail, and the program list kept in the database."""

import json
import os
import sys

import mido
import pytest

sys.path.insert(0, os.path.dirname(__file__))

from jdxi_editor.midi.io import program_channel  # noqa: E402
from jdxi_editor.midi.io.synth_memory import build_dt1
from jdxi_editor.midi.program.program import JDXiProgram
from jdxi_editor.ui.programs import database
from test_loaded_program import ADDRESSES, jdxi, rq1  # noqa: F401  (jdxi: the fixture)

CUTOFF = bytes.fromhex("19420021")


def analog(value):
    return mido.Message("sysex", data=list(build_dt1(bytes.fromhex(ADDRESSES["analog"]), [value] * 64))[1:-1])


# --- a reply asked for before a write
def test_an_old_value_does_not_confirm_the_new_one(jdxi):  # noqa: F811
    device = jdxi.helper.device
    device.sent(rq1(ADDRESSES["analog"]))
    device.sent(list(build_dt1(CUTOFF, [80])))
    jdxi.feed(analog(60))
    assert device.memory.read(CUTOFF, 1) == b"\x50"  # the editor's value stays shown
    assert not device.state.is_confirmed(CUTOFF) and device.state.different() == {}
    assert device.state.is_confirmed(bytes.fromhex("19420020"))  # the others are read
    device.sent(rq1(ADDRESSES["analog"]))
    jdxi.feed(analog(80))
    assert device.state.is_confirmed(CUTOFF)


def test_a_value_not_taken_is_seen_at_the_next_reply(jdxi):  # noqa: F811
    device = jdxi.helper.device
    device.sent(rq1(ADDRESSES["analog"]))
    device.sent(list(build_dt1(CUTOFF, [80])))
    jdxi.feed(analog(60))
    device.sent(rq1(ADDRESSES["analog"]))
    jdxi.feed(analog(60))
    assert device.state.different() == {"19420021": (80, 60)}


# --- a reply asked for before a program change
@pytest.mark.parametrize("change, digital_too", [([0xCF, 5], True), ([0xC2, 5], False)])
@pytest.mark.parametrize("from_app", [True, False])
def test_the_previous_programs_reply_is_not_taken(jdxi, change, digital_too, from_app):  # noqa: F811
    helper, device, shown = jdxi.helper, jdxi.helper.device, []
    helper.midi_message_incoming.connect(shown.append)
    try:
        for part in ("analog", "digital_1"):
            device.sent(rq1(ADDRESSES[part]))
        if from_app:
            assert helper.send_raw_message(change)
        else:
            jdxi.feed(mido.Message.from_bytes(change))
        shown.clear()
        jdxi.name("analog", "Old")
        jdxi.name("digital_1", "Old")
        read = lambda part: device.memory.read(bytes.fromhex(ADDRESSES[part]), 3)
        assert read("analog") is None
        assert (read("digital_1") is None) == digital_too  # another part's reply is good
        assert len(shown) == (0 if digital_too else 1)  # nor do the editors get it
        device.sent(rq1(ADDRESSES["analog"]))
        jdxi.name("analog", "New")
        assert read("analog") == b"New"
    finally:
        helper.midi_message_incoming.disconnect(shown.append)


def test_the_queue_goes_on_after_an_old_reply():
    """The reply ends the queue's wait, though nothing is taken from it."""
    from jdxi_editor.midi.io.device import JDXiDevice

    device = JDXiDevice(lambda _m: None)
    device.sent(rq1(ADDRESSES["analog"]))
    device.requests._awaiting = ADDRESSES["analog"]
    device.received([0xCF, 1])
    reply = analog(1).data
    assert device.is_old_reply(reply)
    device.old_reply(reply)
    assert device.requests._reply.is_set() and device.memory.sections() == []


def test_a_program_change_that_fails_forgets_nothing(jdxi):  # noqa: F811
    device = jdxi.helper.device
    jdxi.feed(analog(60))
    before = device.state.snapshot()
    jdxi.helper.midi_out.error = OSError("unplugged")
    for change in ([0xCF, 5], [0xC2, 5]):
        assert not jdxi.helper.send_raw_message(change)
    assert device.memory.read(CUTOFF, 1) == b"\x3c" and device.state.snapshot() == before
    jdxi.helper.midi_out.error = None
    assert jdxi.helper.send_raw_message([0xCF, 5])
    assert device.memory.sections() == [] and device.state.snapshot() == {}


def test_the_whole_program_goes_on_the_jdxis_program_channel(jdxi):  # noqa: F811
    program_channel.set_from_system(0, 1, 1)  # channel 1, otherwise Digital 1's
    jdxi.feed(analog(60), mido.Message("program_change", channel=0, program=1))
    assert jdxi.helper.device.memory.sections() == []


# --- the program list
def test_a_program_replaced_stays_in_its_playlists(jdxi):  # noqa: F811
    db = jdxi.db
    db.add_or_replace_program(JDXiProgram(id="E01", name="Old", genre="Live"))
    lists = [db.create_playlist(name) for name in ("A", "B")]
    for playlist in lists:
        assert db.add_program_to_playlist(playlist, "E01")
    assert db.add_or_replace_program(JDXiProgram(id="E01", name="New"))
    for playlist in lists:
        assert [item["program"].name for item in db.get_playlist_programs(playlist)] == ["New"]
    with db._get_connection() as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_a_slot_not_read_is_not_added_to_a_playlist(jdxi):  # noqa: F811
    playlist = jdxi.db.create_playlist("A")
    assert jdxi.db.add_program_to_playlist(playlist, "G01") is False
    assert jdxi.db.add_program_to_playlist(playlist, "A01") is True  # a factory one


def old_list(tmp_path, monkeypatch, text):
    from jdxi_editor.project import __data_name__

    monkeypatch.setattr(database.Path, "home", staticmethod(lambda: tmp_path))
    folder = tmp_path / f".{__data_name__}"
    folder.mkdir(exist_ok=True)
    (folder / "user_programs.json").write_text(text)


def open_again(monkeypatch):
    monkeypatch.setattr(database, "_db_instance", None)
    return database.get_database()


def test_the_old_list_is_added_to_a_database_in_use(tmp_path, monkeypatch):
    old_list(tmp_path, monkeypatch, "not json")
    open_again(monkeypatch).add_or_replace_program(JDXiProgram(id="E01", name="Newer"))
    programs = [JDXiProgram(id=f"E{n:02d}", name=f"Old {n}").to_dict() for n in range(1, 41)]
    old_list(tmp_path, monkeypatch, json.dumps(programs))
    db = open_again(monkeypatch)
    assert len(db.get_all_programs()) == 40
    assert db.get_program_by_id("E01").name == "Newer"
    db.delete_program("E05")  # once only: it does not come back
    assert open_again(monkeypatch).get_program_by_id("E05") is None


# --- the guided save
@pytest.mark.parametrize("updated", [True, False])
def test_the_guided_save_tells_when_the_list_is_behind(jdxi, monkeypatch, updated):  # noqa: F811
    from jdxi_editor.ui.v2.write_wizard import WriteSession

    if not updated:
        monkeypatch.setattr(type(jdxi.db), "add_or_replace_program", lambda *_a: False)
    session = WriteSession(None, dict, None, None, [])
    session.slot, session.name, told = "E07", "New", []
    session.finished.connect(lambda saved, message: told.append((saved, message)))
    session._end(True, "Saved in E07 ✓")
    assert told[0][0] is True  # it is saved on the JD-Xi in any case
    assert ("was not updated" in told[0][1]) is not updated


def test_the_menu_of_a_slot_not_read(jdxi):  # noqa: F811
    from PySide6.QtWidgets import QApplication

    from jdxi_editor.ui.v2 import programs as module

    app = QApplication.instance() or QApplication([])
    cls = next(c for c in vars(module).values() if isinstance(c, type) and "build_menu" in vars(c))
    library = cls()
    library.set_programs([JDXiProgram(id="E01", name="Mine")])
    enabled = lambda slot: {a.text(): a.isEnabled() for a in library.build_menu(slot).actions()}
    assert enabled("E01")["Genre…"] and enabled("E01")["Add to playlist"]
    assert not enabled("G01")["Genre…"] and not enabled("G01")["Add to playlist"]
    assert enabled("G01")["Load G01"]
    assert app is not None
