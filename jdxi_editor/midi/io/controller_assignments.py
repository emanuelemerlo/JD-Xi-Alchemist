"""
The controls of the app assigned to a MIDI controller (MIDI Learn).

Each assignment ties what the controller sends (a control change or a note,
on a channel) to a control of the app, by a key that stays the same from one
start to the next:

- ``param:<editor>:<group>:<parameter>``: a parameter of an editor
  (e.g. ``param:DIGITAL_SYNTH_1:PARTIAL_1:FILTER_CUTOFF``);
- ``panel:<name>``: a slider of the main window's panel (it acts on the part
  selected, as on the JD-Xi);
- ``button:<name>``: a button (Part Select, Octave, Play...).

They are kept in the settings (``controller/assignments``, JSON). The MIDI
thread asks :meth:`Assignments.is_assigned` for every message: the table it
reads is replaced whole on every change, never edited in place.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Optional

SETTING = "controller/assignments"
CC, NOTE = 0xB0, 0x90


@dataclass(frozen=True)
class Assignment:
    kind: int  # CC (0xB0) or NOTE (0x90)
    channel: int  # 0-15, as the controller sends it
    number: int  # the CC or note number
    target: str  # the control's key (see the module)
    label: str = ""  # the control's name, as shown in the lists

    def source_text(self) -> str:
        from jdxi_editor.i18n import tr

        what = "CC" if self.kind == CC else tr("Note")
        return tr("{what} {number} · ch {channel}").format(what=what, number=self.number,
                                                         channel=self.channel + 1)


class Assignments:
    """The assignments, loaded from and saved to *settings* (a QSettings)."""

    def __init__(self, settings=None):
        self.settings = settings
        self._items: tuple[Assignment, ...] = ()
        self._by_source: dict[tuple[int, int, int], Assignment] = {}
        self.load()

    # --- reading (any thread)
    def is_assigned(self, kind: int, channel: int, number: int) -> bool:
        return (kind, channel, number) in self._by_source

    def find(self, kind: int, channel: int, number: int) -> Optional[Assignment]:
        return self._by_source.get((kind, channel, number))

    def for_target(self, target: str) -> Optional[Assignment]:
        return next((a for a in self._items if a.target == target), None)

    def all(self) -> tuple[Assignment, ...]:
        return self._items

    # --- changes (GUI thread)
    def assign(self, kind: int, channel: int, number: int, target: str, label: str = "") -> Assignment:
        """Tie the source to *target*: the source's and the target's earlier
        assignments are replaced (one control per knob, one knob per control)."""
        new = Assignment(kind, channel, number, target, label)
        kept = [a for a in self._items
                if a.target != target and (a.kind, a.channel, a.number) != (kind, channel, number)]
        self._set(kept + [new])
        return new

    def remove(self, target: str) -> None:
        self._set([a for a in self._items if a.target != target])

    def clear(self) -> None:
        self._set([])

    def _set(self, items: list[Assignment]) -> None:
        self._items = tuple(items)
        # a new table, swapped in at once: the MIDI thread never sees half of one
        self._by_source = {(a.kind, a.channel, a.number): a for a in self._items}
        self.save()

    # --- settings
    def load(self) -> None:
        raw = self.settings.value(SETTING, "") if self.settings is not None else ""
        items: list[Assignment] = []
        try:
            for entry in json.loads(raw or "[]"):
                items.append(Assignment(int(entry["kind"]), int(entry["channel"]) & 0x0F,
                                        int(entry["number"]) & 0x7F, str(entry["target"]),
                                        str(entry.get("label", ""))))
        except (ValueError, TypeError, KeyError):
            items = []  # a damaged setting: start with none rather than fail
        self._items = tuple(items)
        self._by_source = {(a.kind, a.channel, a.number): a for a in self._items}

    def save(self) -> None:
        if self.settings is not None:
            self.settings.setValue(SETTING, json.dumps([asdict(a) for a in self._items]))
