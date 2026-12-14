#!/usr/bin/env python3
"""Help → Documentation opens the manual inside the package if there is one,
then a local Sphinx build, otherwise the published manual."""

import os
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from jdxi_editor.ui.windows.jdxi import instrument


def _open_docs(tmp_path, bundled: bool = False, local: bool = False):
    bundled_index = tmp_path / "manual" / "index.html"
    local_index = tmp_path / "html" / "index.html"
    for index, there in ((bundled_index, bundled), (local_index, local)):
        if there:
            index.parent.mkdir(parents=True, exist_ok=True)
            index.write_text("<html></html>")
    with patch.object(
        instrument, "bundled_manual_path", return_value=str(bundled_index)
    ), patch.object(
        instrument, "documentation_file_path", return_value=str(local_index)
    ), patch.object(instrument, "os_file_open") as file_open, patch.object(
        instrument.webbrowser, "open"
    ) as browser_open:
        instrument.JDXiInstrument.on_documentation(SimpleNamespace())
    return file_open, browser_open, bundled_index, local_index


def test_without_a_copy_opens_the_published_manual(tmp_path):
    file_open, browser_open, _, _ = _open_docs(tmp_path)
    file_open.assert_not_called()
    browser_open.assert_called_once_with("https://emanuelemerlo.github.io/JD-Xi-Alchemist/")


def test_local_build_is_preferred_to_the_site(tmp_path):
    file_open, browser_open, _, local_index = _open_docs(tmp_path, local=True)
    file_open.assert_called_once_with(str(local_index))
    browser_open.assert_not_called()


def test_the_manual_inside_the_package_comes_first(tmp_path):
    file_open, browser_open, bundled_index, _ = _open_docs(tmp_path, bundled=True, local=True)
    file_open.assert_called_once_with(str(bundled_index))
    browser_open.assert_not_called()
