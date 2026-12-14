#!/usr/bin/env python3
"""Help › Report a Problem or Contact…: the report, its GitHub and e-mail links."""

import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from jdxi_editor.ui.dialogs import report

_APP = QApplication.instance() or QApplication([])


def test_problem_report_has_its_sections():
    text = report.build_report("problem", "The tone did not change", "1. pick a tone",
                               "the new tone", "JD-Xi Alchemist 1.2.0", "a log line")
    for part in ("## What happened", "The tone did not change", "## Steps to reproduce",
                 "## What I expected", "## System", "JD-Xi Alchemist 1.2.0",
                 "## Last lines of the log", "a log line"):
        assert part in text


def test_a_message_leaves_out_the_problem_sections():
    text = report.build_report("question", "How do I save a program?", "steps", "expected")
    assert "## Message" in text
    assert "Steps to reproduce" not in text and "What I expected" not in text


def test_github_link_goes_to_the_new_issue_page_with_its_label():
    url = report.github_url("suggestion", "Dark keys", "a body")
    parts = urlsplit(url)
    assert url.startswith("https://github.com/emanuelemerlo/JD-Xi-Alchemist/issues/new?")
    query = parse_qs(parts.query)
    assert query["labels"] == ["enhancement"]
    assert query["title"] == ["Dark keys"]
    assert query["body"] == ["a body"]


def test_mail_goes_to_the_developer():
    url = report.mail_url("problem", "No sound", "body")
    assert url.startswith("mailto:software@emanuelemerlo.it?")
    assert "No sound" in unquote(url)


def test_long_reports_are_shortened_for_the_links():
    body = "x" * 20000
    assert len(unquote(report.github_url("problem", "t", body))) < report.GITHUB_MAX + 300
    assert len(unquote(report.mail_url("problem", "t", body))) < report.MAIL_MAX + 300


def test_title_is_the_first_line_at_most_80_characters():
    assert report.report_title("First line\nsecond") == "First line"
    assert len(report.report_title("y" * 200)) == 78


def test_home_folder_is_written_as_tilde(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: Path("/home/someone")))
    assert report._private("/home/someone/.jdxi_alchemist/logs/a.log") == "~/.jdxi_alchemist/logs/a.log"


def test_log_tail_reads_the_newest_log(tmp_path):
    old = tmp_path / "old.log"
    new = tmp_path / "new.log"
    old.write_text("old\n")
    new.write_text("\n".join(f"line {i}" for i in range(100)))
    os.utime(old, (1, 1))
    tail = report.log_tail(5, folder=tmp_path)
    assert tail.splitlines() == [f"line {i}" for i in range(95, 100)]
    assert report.log_tail(5, folder=tmp_path / "missing") == ""


def test_dialog_buttons_wait_for_a_description_and_fields_follow_the_kind():
    dialog = report.ReportDialog(midi_state=lambda: "in: JD-Xi · out: JD-Xi")
    assert not dialog.github_button.isEnabled()
    dialog.what.setPlainText("Something")
    assert dialog.github_button.isEnabled() and dialog.mail_button.isEnabled()
    assert not dialog.steps.isHidden()
    dialog.kind.setCurrentIndex(2)  # a question
    assert dialog.steps.isHidden() and not dialog.include_log.isChecked()
    text = dialog.report()
    assert "MIDI: in: JD-Xi · out: JD-Xi" in text
    dialog.close()


def test_a_windows_home_folder_is_hidden_in_both_spellings(monkeypatch):
    from pathlib import PureWindowsPath

    home = PureWindowsPath(r"C:\Users\Mario")
    monkeypatch.setattr(report.Path, "home", classmethod(lambda cls: home))
    text = report._private(r"C:\Users\Mario\.jdxi_alchemist\logs\a.log; C:/Users/Mario/song.mid")
    assert text == r"~\.jdxi_alchemist\logs\a.log; ~/song.mid"
