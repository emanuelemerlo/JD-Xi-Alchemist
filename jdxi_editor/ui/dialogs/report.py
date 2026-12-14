"""
Report a problem or contact the developer (Help › Report a Problem or Contact…).

The app opens no issue by itself (that would need a secret key inside the
program): it writes the report and takes it, already filled in,

- to the project on GitHub (the new-issue page; a GitHub account is needed),
- or into an e-mail to the developer (software@emanuelemerlo.it, no account),
- or to the clipboard.

Version, system, MIDI ports and, if wanted, the last lines of the newest log
are added for you. The user's home folder is written "~" in them. Nothing is
sent until the user presses Submit on GitHub or Send in the e-mail program.
"""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import quote

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from jdxi_editor.i18n import tr
from jdxi_editor.project import __display_name__, __home_url__, __version__

REPORT_EMAIL = "software@emanuelemerlo.it"
LOG_LINES = 40
# GitHub refuses very long links, and mail programs cut them: the report is
# shortened to these lengths (before encoding)
GITHUB_MAX = 5500
MAIL_MAX = 1800

# What the message is: (key, GitHub label)
KINDS = (("problem", "bug"), ("suggestion", "enhancement"), ("question", "question"))


def kind_names() -> dict[str, str]:
    """The kinds as the user reads them."""
    return {
        "problem": tr("A problem (something does not work)"),
        "suggestion": tr("A suggestion"),
        "question": tr("A question or another message"),
    }


def _private(text: str) -> str:
    """The user's home folder (with their name) written "~", however it is written:
    on Windows both C:\\Users\\name and C:/Users/name appear in the logs."""
    home = Path.home()
    for form in sorted({str(home), home.as_posix()}, key=len, reverse=True):
        if form and form not in ("/", "\\"):
            text = text.replace(form, "~")
    return text


def system_report(midi_state: str = "") -> str:
    """Version, system and MIDI, one per line."""
    try:
        from PySide6 import __version__ as pyside_version
    except ImportError:  # pragma: no cover
        pyside_version = "?"
    packaged = tr("packaged app") if getattr(sys, "frozen", False) else tr("from source")
    lines = [
        f"{__display_name__} {__version__} ({packaged})",
        f"{platform.system()} {platform.release()} ({platform.machine()}) · {platform.platform()}",
        f"Python {platform.python_version()} · PySide6 {pyside_version}",
    ]
    if midi_state:
        lines.append(f"MIDI: {midi_state}")
    return _private("\n".join(lines))


def newest_log(folder: Optional[Path] = None) -> Optional[Path]:
    """The newest session log (one is written at every start), or None."""
    from jdxi_editor.log_files import log_dir

    folder = folder or log_dir()
    try:
        logs = sorted(folder.glob("*.log"), key=lambda p: p.stat().st_mtime)
    except OSError:
        return None
    return logs[-1] if logs else None


def log_tail(lines: int = LOG_LINES, folder: Optional[Path] = None) -> str:
    """The last *lines* of the newest log, or "" if there is none."""
    path = newest_log(folder)
    if path is None:
        return ""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return _private("\n".join(text.splitlines()[-lines:]))


def build_report(kind: str, what: str, steps: str = "", expected: str = "",
                 system: str = "", log: str = "") -> str:
    """The report in Markdown (GitHub shows it formatted, e-mail as plain text)."""
    first = tr("What happened") if kind == "problem" else tr("Message")
    text = f"## {first}\n{what.strip()}\n\n"
    if kind == "problem" and steps.strip():
        text += f"## {tr('Steps to reproduce')}\n{steps.strip()}\n\n"
    if kind == "problem" and expected.strip():
        text += f"## {tr('What I expected')}\n{expected.strip()}\n\n"
    if system:
        text += f"## {tr('System')}\n{system}\n"
    if log:
        text += f"\n## {tr('Last lines of the log')}\n```\n{log}\n```\n"
    return text


def report_title(what: str) -> str:
    """The first line of the description, at most 80 characters."""
    line = what.strip().splitlines()[0] if what.strip() else ""
    return line if len(line) <= 80 else line[:77] + "…"


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "\n…"


def github_url(kind: str, title: str, body: str) -> str:
    """The project's new-issue page, filled in."""
    label = dict(KINDS).get(kind, "bug")
    return (f"{__home_url__}/issues/new?labels={quote(label)}"
            f"&title={quote(title)}&body={quote(_shorten(body, GITHUB_MAX))}")


def mail_url(kind: str, title: str, body: str) -> str:
    """An e-mail to the developer, filled in."""
    prefix = {"problem": tr("Problem"), "suggestion": tr("Suggestion")}.get(kind, tr("Message"))
    subject = f"{__display_name__} – {prefix}: {title}" if title else f"{__display_name__} – {prefix}"
    return f"mailto:{REPORT_EMAIL}?subject={quote(subject)}&body={quote(_shorten(body, MAIL_MAX))}"


class ReportDialog(QDialog):
    """Describe the problem (or write the message), then send it on GitHub or by e-mail."""

    def __init__(self, parent: Optional[QWidget] = None,
                 midi_state: Optional[Callable[[], str]] = None):
        super().__init__(parent)
        self._midi_state = midi_state or (lambda: "")
        self.setObjectName("reportDialog")
        self.setWindowTitle(tr("Report a Problem or Contact the Developer"))
        self.setMinimumSize(620, 560)
        # black, as the rest of the app (the editors' and the MIDI connection's look)
        from jdxi_editor.core.jdxi import JDXi

        JDXi.UI.Theme.apply_editor_style(self)
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        intro = QLabel(tr(
            "Describe the problem, or write your suggestion or question. The message goes "
            "to the project on GitHub (you need a GitHub account) or by e-mail to {email}. "
            "Version, system and MIDI ports are added for you; you see everything before it is sent."
        ).format(email=REPORT_EMAIL))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        row = QHBoxLayout()
        row.addWidget(QLabel(tr("This is:")))
        self.kind = QComboBox()
        for key, name in kind_names().items():
            self.kind.addItem(name, key)
        self.kind.currentIndexChanged.connect(self._kind_changed)
        row.addWidget(self.kind, 1)
        layout.addLayout(row)

        self.what_label = QLabel()
        layout.addWidget(self.what_label)
        self.what = QPlainTextEdit()
        layout.addWidget(self.what, 3)

        self.steps_label = QLabel(tr("How to make it happen again (optional)"))
        layout.addWidget(self.steps_label)
        self.steps = QPlainTextEdit()
        self.steps.setPlaceholderText("1. …\n2. …")
        layout.addWidget(self.steps, 2)

        self.expected_label = QLabel(tr("What you expected (optional)"))
        layout.addWidget(self.expected_label)
        self.expected = QPlainTextEdit()
        layout.addWidget(self.expected, 1)

        self.include_log = QCheckBox(tr(
            "Add the last lines of the log (MIDI messages and program events, no personal data)"))
        layout.addWidget(self.include_log)
        self.log_hint = QLabel(tr(
            "For a problem with the instrument, also attach the whole log: "
            "Open the Log Folder shows it, and you can drag it into the GitHub page or the e-mail."))
        self.log_hint.setWordWrap(True)
        self.log_hint.setStyleSheet("color: #a4a4aa;")
        layout.addWidget(self.log_hint)

        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setStyleSheet("color: #7bd88f;")
        self.notice.hide()
        layout.addWidget(self.notice)

        buttons = QHBoxLayout()
        self.log_button = QPushButton(tr("Open the Log Folder"))
        self.log_button.clicked.connect(self.open_log_folder)
        self.copy_button = QPushButton(tr("Copy"))
        self.copy_button.clicked.connect(self.copy_report)
        self.mail_button = QPushButton(tr("Send by E-mail"))
        self.mail_button.clicked.connect(self.send_mail)
        self.github_button = QPushButton(tr("Open on GitHub"))
        self.github_button.setDefault(True)
        self.github_button.clicked.connect(self.open_github)
        close = QPushButton(tr("Close"))
        close.clicked.connect(self.close)
        for button in (self.log_button, self.copy_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        for button in (self.mail_button, self.github_button, close):
            buttons.addWidget(button)
        layout.addLayout(buttons)

        self.what.textChanged.connect(self._update_buttons)
        self._kind_changed()

    # --- state

    def current_kind(self) -> str:
        return self.kind.currentData() or "problem"

    def _kind_changed(self) -> None:
        problem = self.current_kind() == "problem"
        self.what_label.setText(tr("What happened?") if problem else tr("Your message"))
        self.what.setPlaceholderText(
            tr("For example: choosing a tone for Digital Synth 2, the JD-Xi kept the old one")
            if problem else "")
        for widget in (self.steps_label, self.steps, self.expected_label, self.expected, self.log_hint):
            widget.setVisible(problem)
        self.include_log.setChecked(problem)
        self._update_buttons()

    def _update_buttons(self) -> None:
        ready = bool(self.what.toPlainText().strip())
        for button in (self.copy_button, self.mail_button, self.github_button):
            button.setEnabled(ready)

    def _say(self, text: str) -> None:
        self.notice.setText(text)
        self.notice.show()

    # --- the report

    def report(self) -> str:
        midi = ""
        try:
            midi = self._midi_state()
        except Exception:  # the report goes even if the MIDI state cannot be read
            midi = ""
        return build_report(
            self.current_kind(),
            self.what.toPlainText(),
            self.steps.toPlainText(),
            self.expected.toPlainText(),
            system_report(midi),
            log_tail() if self.include_log.isChecked() else "",
        )

    def title(self) -> str:
        return report_title(self.what.toPlainText())

    # --- actions

    def open_log_folder(self) -> None:
        from jdxi_editor.log_files import log_dir

        folder = log_dir()
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.fspath(folder)))

    def copy_report(self) -> None:
        QGuiApplication.clipboard().setText(self.report())
        self._say(tr("Copied: paste it where you prefer."))

    def send_mail(self) -> None:
        QDesktopServices.openUrl(QUrl(mail_url(self.current_kind(), self.title(), self.report()),
                                      QUrl.ParsingMode.TolerantMode))
        self._say(tr("Your e-mail program opens with the message: check it, attach the log "
                     "if you want, and send it."))

    def open_github(self) -> None:
        QDesktopServices.openUrl(QUrl(github_url(self.current_kind(), self.title(), self.report()),
                                      QUrl.ParsingMode.TolerantMode))
        self._say(tr("The GitHub page opens in your browser with the report filled in: "
                     "check it and press Submit new issue."))
