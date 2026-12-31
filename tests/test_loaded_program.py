"""
The program catalogue gets what the JD-Xi holds in the slot really loaded: the
slot is followed when selected on the JD-Xi and from the app, and the names
count only when all were read after that.
"""

import mido
import pytest

from jdxi_editor.midi.io import input_handler, program_channel
from jdxi_editor.midi.io.device import JDXiDevice, play_message
from jdxi_editor.midi.io.helper import MidiIOHelper
from jdxi_editor.midi.io.loaded_program import slot_name
from jdxi_editor.midi.io.synth_memory import build_dt1
from jdxi_editor.midi.program.program import JDXiProgram
from jdxi_editor.ui.preset.incoming_data import IncomingPresetData
from jdxi_editor.ui.programs import database

ADDRESSES = {"program": "18000000", "analog": "19420000", "drum": "19700000",
             "digital_1": "19010000", "digital_2": "19210000"}
TONES = ("analog", "drum", "digital_1", "digital_2")


class Port:
    def __init__(self):
        self.sent, self.error = [], None

    def is_port_open(self):
        return True

    def send_message(self, message):
        if self.error:
            raise self.error
        self.sent.append(list(message))


class JDXi:
    """The helper with a scratch catalogue, fed as the JD-Xi would."""

    def __init__(self, helper, db):
        self.helper, self.db = helper, db

    def feed(self, *messages):
        for message in messages:
            self.helper._handle_midi_message(message)

    def select(self, msb, lsb, program, channel=15):
        """A program chosen on the panel."""
        self.feed(mido.Message("control_change", channel=channel, control=0, value=msb),
                  mido.Message("control_change", channel=channel, control=32, value=lsb),
                  mido.Message("program_change", channel=channel, program=program))

    def name(self, part, name):
        raw = build_dt1(bytes.fromhex(ADDRESSES[part]), [ord(c) for c in name.ljust(12)] + [0] * 52)
        self.feed(mido.Message("sysex", data=list(raw)[1:-1]))

    def names(self, tag, parts=("program",) + TONES):
        for part in parts:
            self.name(part, f"{tag} {part[:4]}{part[-1]}")

    def catalogue(self):
        return {p.id: p.name for p in self.db.get_all_programs()}


def rq1(address):
    body = list(bytes.fromhex(address)) + [0, 0, 0, 0x40]
    return [0xF0, 0x41, 0x10, 0, 0, 0, 0x0E, 0x11, *body, (128 - sum(body) % 128) % 128, 0xF7]


@pytest.fixture
def jdxi(monkeypatch, tmp_path):
    program_channel.reset()
    helper = MidiIOHelper()  # shared by the tests: its state is replaced, then put back
    db = database.ProgramDatabase(tmp_path / "programs.db")
    monkeypatch.setattr(database, "_db_instance", db)
    device = JDXiDevice(helper.send_raw_message)
    # windows left by other tests listen to the shared helper and ask for the new
    # program: here only the test makes requests
    monkeypatch.setattr(device.requests, "submit", lambda _messages: 0)
    monkeypatch.setattr(helper, "device", device)
    monkeypatch.setattr(helper, "midi_out", Port())
    monkeypatch.setattr(helper, "_incoming_preset_data", IncomingPresetData())
    monkeypatch.setattr(helper, "_last_auto_added", None, raising=False)
    monkeypatch.setattr(helper, "_auto_add_enabled", True, raising=False)
    yield JDXi(helper, db)
    program_channel.reset()


def test_slot_names():
    assert [slot_name(85, *x) for x in ((64, 0), (65, 127), (0, 0), (0, 64), (1, 63), (1, 127), (96, 0), (103, 63))] == [
        "A01", "D64", "E01", "F01", "G64", "H64", "S01", "Z64"]
    assert slot_name(85, None, 0) is slot_name(None, 0, 0) is slot_name(95, 0, 0) is slot_name(85, 96, 64) is None


def test_no_names_of_the_previous_program(jdxi):
    jdxi.select(85, 0, 0)
    jdxi.names("E01")
    jdxi.select(85, 0, 64)
    jdxi.names("F01", ("program", "analog", "drum", "digital_1"))
    assert "F01" not in jdxi.catalogue()  # Digital 2 not read yet
    jdxi.names("F01", ("digital_2",))
    program = jdxi.db.get_program_by_id("F01")
    assert program.pc == 65  # 1-128, as in the factory list
    assert (program.name, program.digital_1, program.digital_2, program.analog, program.drums) == (
        "F01 progm", "F01 digi1", "F01 digi2", "F01 analg", "F01 drumm")


def test_a_program_loaded_from_the_app(jdxi):
    jdxi.select(85, 0, 0)
    jdxi.names("E01")
    assert jdxi.helper.send_bank_select_and_program_change(15, 85, 1, 19)
    jdxi.names("G20")
    assert jdxi.catalogue() == {"E01": "E01 progm", "G20": "G20 progm"}


def test_a_factory_program_is_not_a_user_program(jdxi):
    jdxi.select(85, 0, 0)
    jdxi.names("E01")
    for lsb in (64, 65):
        jdxi.select(85, lsb, 0)
        jdxi.names("A01")
    assert jdxi.catalogue() == {"E01": "E01 progm"}


@pytest.mark.parametrize("control, value", [(1, 0), (7, 1), (98, 0)])
def test_other_control_changes_are_not_a_bank(jdxi, control, value):
    jdxi.feed(mido.Message("control_change", channel=15, control=0, value=85),
              mido.Message("control_change", channel=15, control=32, value=1 - value),
              mido.Message("control_change", channel=15, control=control, value=value),
              mido.Message("program_change", channel=15, program=0))
    jdxi.names("X")
    assert list(jdxi.catalogue()) == ["G01" if value == 0 else "E01"]


def test_a_tone_change_is_not_a_program_change(jdxi):
    jdxi.select(85, 0, 0)
    jdxi.names("E01")
    jdxi.select(95, 0, 9, channel=2)  # another analog tone, with its own bank
    jdxi.name("analog", "New bass")
    jdxi.names("E01", ("program", "drum", "digital_1", "digital_2"))
    assert jdxi.catalogue() == {"E01": "E01 progm"}
    assert jdxi.db.get_program_by_id("E01").analog == "E01 analg"  # what the slot holds


def test_a_tone_change_before_all_was_read(jdxi):
    jdxi.select(85, 0, 0)
    jdxi.names("E01", ("program",))
    assert jdxi.helper.send_raw_message([0xC2, 9])
    jdxi.names("E01")
    assert jdxi.catalogue() == {}


def test_a_name_written_by_the_app_is_not_the_slots(jdxi):
    jdxi.select(85, 0, 0)
    jdxi.helper.send_raw_message(list(build_dt1(bytes.fromhex("18000000"), [ord(c) for c in "New name    "])))
    jdxi.names("X")
    assert jdxi.catalogue() == {}


def test_without_a_name_nothing_is_listed(jdxi):
    jdxi.select(85, 0, 0)
    jdxi.names("E01", TONES)
    assert jdxi.catalogue() == {}
    jdxi.name("program", "My lead")
    assert jdxi.catalogue() == {"E01": "My lead"}


def test_without_a_bank_nothing_is_listed(jdxi):
    jdxi.feed(mido.Message("program_change", channel=15, program=0))
    jdxi.names("X")
    assert jdxi.catalogue() == {}


def test_a_late_reply_is_the_previous_programs(jdxi):
    device = jdxi.helper.device
    jdxi.select(85, 0, 0)
    device.sent(rq1(ADDRESSES["analog"]))
    jdxi.select(85, 0, 1)
    jdxi.name("analog", "Of E01")
    jdxi.names("E02", ("program", "drum", "digital_1", "digital_2"))
    assert jdxi.catalogue() == {}
    device.sent(rq1(ADDRESSES["analog"]))
    jdxi.name("analog", "Of E02")
    assert jdxi.db.get_program_by_id("E02").analog == "Of E02"


def test_a_program_change_that_failed(jdxi):
    jdxi.select(85, 0, 0)
    jdxi.helper.midi_out.error = OSError("unplugged")
    assert not jdxi.helper.send_raw_message([0xCF, 5])
    assert jdxi.helper.device.loaded.slot == "E01"  # still there
    jdxi.names("E01")
    assert list(jdxi.catalogue()) == ["E01"]


def test_a_program_change_the_jdxi_does_not_take(jdxi):
    program_channel.set_from_system(16, 1, 1)  # Program Ctrl Ch: OFF
    jdxi.helper.send_bank_select_and_program_change(15, 85, 0, 5)
    jdxi.names("X")
    assert jdxi.catalogue() == {}


def test_the_jdxis_program_channel(jdxi):
    program_channel.set_from_system(0, 1, 1)  # channel 1, also Digital 1's
    jdxi.select(85, 0, 2, channel=0)
    jdxi.names("E03")
    jdxi.helper.send_bank_select_and_program_change(15, 85, 0, 3)
    jdxi.names("E04")
    assert list(jdxi.catalogue()) == ["E03", "E04"]


def test_a_program_change_in_a_file_being_played(jdxi):
    jdxi.select(85, 0, 0)
    for message in ([0xBF, 0, 85], [0xBF, 32, 0], [0xCF, 7]):
        play_message(jdxi.helper, message)
    jdxi.names("E08")
    assert jdxi.catalogue() == {"E08": "E08 progm"}


def test_the_genre_is_kept(jdxi):
    jdxi.db.add_or_replace_program(JDXiProgram(id="E01", name="E01 progm", genre="Live", tempo=120))
    jdxi.db.add_or_replace_program(JDXiProgram(id="E02", name="Other", genre="Live"))
    for program in (0, 1):
        jdxi.select(85, 0, program)
        jdxi.names(f"E0{program + 1}")
    kept, replaced = jdxi.db.get_program_by_id("E01"), jdxi.db.get_program_by_id("E02")
    assert (kept.genre, kept.tempo, kept.analog) == ("Live", 120, "E01 analg")
    assert replaced.genre == "Unknown"  # another program is there now


def test_the_guided_save_still_asks_for_a_used_slot(jdxi):
    from jdxi_editor.ui.v2.write_wizard import WriteSession

    jdxi.select(85, 0, 0)
    jdxi.names("E01")
    jdxi.helper.send_bank_select_and_program_change(15, 85, 1, 19)
    jdxi.name("program", "Init Program")
    for part in TONES:
        jdxi.name(part, "Init Tone")
    session = WriteSession(None, dict, None, None, jdxi.db.get_all_programs())
    assert session.needs_confirmation("E01")
    assert session.proposed() == "G20"


def test_the_guided_save_keeps_the_tones_just_read(jdxi):
    from jdxi_editor.ui.v2.write_wizard import WriteSession

    old = JDXiProgram(id="E01", name="Old", analog="Old bass")
    jdxi.db.add_or_replace_program(old)
    session = WriteSession(None, dict, None, None, [old])
    session.slot, session.name = "E01", "New"
    jdxi.helper.send_bank_select_and_program_change(15, 85, 0, 0)
    jdxi.name("program", "New")
    for part in TONES:
        jdxi.name(part, "New tone")
    session._remember()
    program = jdxi.db.get_program_by_id("E01")
    assert (program.name, program.analog) == ("New", "New tone")


def test_the_same_request_can_be_queued_after_a_program_change():
    device = JDXiDevice(lambda _m: None)
    data = bytes(rq1(ADDRESSES["analog"]))
    device.requests._pending.add(data)
    device.requests._awaiting_data = data  # its reply is on the way
    device.received([0xCF, 1])
    assert device.request([data]) == 1
