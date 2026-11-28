"""
From the names used before to JD-Xi Alchemist's, once.

- 1.0.0a3 to 1.1.0 the program was called JD-Xi Studio: settings key
  «JD-Xi Studio» and user folder ~/.jdxi_studio.
- Up to 1.0.0a2 it kept the original JDXI-Editor's settings key (mabsoft /
  JD-Xi Editor) and user folder (~/.jdxi_editor), shared with that program.

At the first start the settings and files of the newest of these that exists
are copied into the new places, then the older ones fill what is still missing.
The old ones stay where they are.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Iterable, Optional

from PySide6.QtCore import QSettings

from jdxi_editor.project import PREVIOUS_NAMES, __data_name__, __organization_name__, __program__

DONE_KEY = "migrated_to_jdxi_alchemist"
# the marks of earlier copies (they are not settings to bring along)
OLD_DONE_KEYS = {"migrated_from_jdxi_editor", DONE_KEY}
SKIP = {"logs", "temp"}  # the old logs and temporary files stay where they are


def migrate(
    home: Path | None = None,
    new: QSettings | None = None,
    old: Optional[QSettings | Iterable[tuple[QSettings, str]]] = None,
) -> dict[str, int]:
    """Copy the old settings and user files once; returns what was copied.

    *old*: one QSettings (with the original program's folder), or pairs
    (QSettings, folder name), newest first; by default all the previous names."""
    home = home or Path.home()
    new = new if new is not None else QSettings(__organization_name__, __program__)
    copied = {"settings": 0, "files": 0}
    if new.value(DONE_KEY, False, type=bool):
        return copied
    if old is None:
        sources = [(QSettings(org, program), data) for org, program, data in PREVIOUS_NAMES]
    elif isinstance(old, QSettings):
        sources = [(old, PREVIOUS_NAMES[-1][2])]
    else:
        sources = list(old)
    target = home / f".{__data_name__}"
    for settings, data_name in sources:
        present = set(new.allKeys())
        for key in settings.allKeys():
            if key not in present and key not in OLD_DONE_KEYS:  # what is already there is kept
                new.setValue(key, settings.value(key))
                copied["settings"] += 1
        source = home / f".{data_name}"
        if not source.is_dir():
            continue
        for item in source.iterdir():
            if item.name in SKIP or (target / item.name).exists():
                continue
            target.mkdir(parents=True, exist_ok=True)
            try:
                if item.is_dir():
                    shutil.copytree(item, target / item.name)
                else:
                    shutil.copy2(item, target / item.name)
                copied["files"] += 1
            except OSError:
                pass  # a file in use or unreadable: the rest is copied
    new.setValue(DONE_KEY, True)
    new.sync()
    return copied
