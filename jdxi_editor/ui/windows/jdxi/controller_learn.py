"""
MIDI Learn: a knob, fader or button of the MIDI controller drives a control
of the app.

Right-click a control (a knob or switch of an editor, a slider of the main
window's panel, a button such as Part Select or Play) › **Assign to MIDI
Controller…**, then move a knob or press a button on the controller: from
then on it moves that control, and the control sends its parameter to the
JD-Xi as if it had been moved with the mouse. **Remove Controller
Assignment** undoes it; JD-Xi › MIDI Configuration… lists them all.

A control change sets the control across its range (0-127 over minimum to
maximum); a note, or a control change going over 64, presses a button.
What is not assigned plays the JD-Xi (see :mod:`jdxi_editor.midi.io.controller_input`).
"""

from __future__ import annotations

import weakref
from typing import Callable, Optional

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel, QLineEdit, QMenu, QWidget

from jdxi_editor.i18n import tr
from jdxi_editor.midi.io.controller_assignments import CC, NOTE, Assignment, Assignments

LEARN_TIMEOUT_MS = 15000
PRESS_THRESHOLD = 64


def scale(value: int, minimum: int, maximum: int) -> int:
    """0-127 over minimum..maximum."""
    value = max(0, min(127, int(value)))
    return int(round(minimum + value * (maximum - minimum) / 127))


class Target:
    """A control that can be assigned: its key, its name, and how to set it."""

    def __init__(self, key: str, label: str, widget: QWidget,
                 apply: Callable[[int, bool], None]):
        self.key, self.label = key, label
        self._widget = weakref.ref(widget) if widget is not None else (lambda: None)
        self.apply = apply  # (value 0-127, is_press) -> None

    @property
    def widget(self) -> Optional[QWidget]:
        return self._widget()


class ControllerLearn(QObject):
    """The right-click menu on the app's controls, learning, and applying."""

    def __init__(self, window, controller, assignments: Assignments, parent=None):
        super().__init__(parent if parent is not None else (window if isinstance(window, QObject) else None))
        self.window = window
        self.controller = controller
        self.assignments = assignments
        # key -> (getter of the button, its name): a getter, since some (the MIDI
        # Player's) are built later or again
        self.buttons: dict[str, tuple[Callable[[], Optional[QAbstractButton]], str]] = {}
        self._learning: Optional[Target] = None
        self._last_cc: dict[tuple[int, int], int] = {}  # (channel, cc) -> value, for presses
        self._found: dict[str, weakref.ref] = {}  # param key -> its ParamValue
        self._learn_timer = QTimer(self)
        self._learn_timer.setSingleShot(True)
        self._learn_timer.timeout.connect(self.cancel_learning)
        self._hint = QLabel()
        self._hint.setWindowFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self._hint.setStyleSheet(
            "QLabel { background: #121214; color: #ffffff; border: 1px solid #e8321f;"
            " border-radius: 6px; padding: 8px 12px; font-size: 13px; }")
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    # ------------------------------------------------------------ targets
    def register_button(self, key: str, button, name: str) -> None:
        """A button that can be assigned (pressed by the controller): the button,
        or a function that returns it (None while it does not exist)."""
        if isinstance(button, QAbstractButton):
            ref = weakref.ref(button)
            self.buttons[key] = (ref, name)
        else:
            self.buttons[key] = (button, name)

    def _button(self, key: str) -> Optional[QAbstractButton]:
        getter, _name = self.buttons.get(key, (None, ""))
        try:
            return getter() if getter is not None else None
        except (AttributeError, RuntimeError):  # not built yet, or deleted
            return None

    def target_at(self, widget: Optional[QWidget]) -> Optional[Target]:
        """The assignable control *widget* belongs to, if any."""
        if isinstance(widget, QLineEdit):
            return None  # a value field keeps its own menu (copy, paste)
        panel = getattr(self.window, "panel_sliders", None) or {}
        node = widget
        while node is not None:
            for name, slider in panel.items():
                if node is slider:
                    return self._panel_target(name, slider)
            for key, (_getter, name) in self.buttons.items():
                if node is self._button(key):
                    return self._button_target(key, node, name)
            pv = getattr(node, "pv", None)
            if pv is not None and hasattr(pv, "setValue") and hasattr(pv, "minimum"):
                target = self._param_target(node, pv)
                if target is not None:
                    return target
            node = node.parentWidget()
        return None

    def _panel_target(self, name: str, slider) -> Target:
        def apply(value: int, _press: bool) -> None:
            inner = slider.slider
            slider.setValue(scale(value, inner.minimum(), inner.maximum()))  # sends its CC

        label = tr("Panel: {name}").format(name=getattr(slider, "label_text", "") or name)
        return Target(f"panel:{name}", label, slider, apply)

    def _button_target(self, key: str, button: QAbstractButton, name: str) -> Target:
        def apply(_value: int, press: bool) -> None:
            if press and button.isEnabled():
                button.click()

        return Target(f"button:{key}", name, button, apply)

    def _param_target(self, widget: QWidget, pv) -> Optional[Target]:
        # the ParamValue's Qt parent is its editor; the widget may be shown in
        # another window (the Programs page's mixer shows the parts' values)
        owner = pv.parent() if hasattr(pv, "parent") else None
        editor = owner if hasattr(owner, "values") and hasattr(owner, "block_of") else self._editor_of(widget)
        spec = getattr(pv, "param", None)
        if editor is None or spec is None:
            return None
        block = getattr(editor, "block_of", {}).get(spec)
        group = getattr(block, "key", "") or getattr(spec, "group", "")
        key = f"param:{self._editor_key(editor)}:{group}:{spec.name}"
        title = editor.windowTitle() or self._editor_key(editor)
        label = f"{title} › {pv.info.label}"

        def apply(value: int, _press: bool) -> None:
            pv.setValue(scale(value, pv.minimum, pv.maximum))  # the editor sends it

        return Target(key, label, widget, apply)

    @staticmethod
    def _editor_of(widget: QWidget):
        node = widget
        while node is not None:
            if hasattr(node, "values") and hasattr(node, "block_of"):
                return node
            node = node.parentWidget()
        return None

    @staticmethod
    def _editor_key(editor) -> str:
        synth = getattr(editor, "SYNTH_TYPE", None)
        return str(getattr(synth, "name", synth) or "") or type(editor).__name__

    def resolve(self, key: str) -> Optional[Target]:
        """The control of an assignment, wherever it is now."""
        kind, _, rest = key.partition(":")
        if kind == "panel":
            slider = (getattr(self.window, "panel_sliders", None) or {}).get(rest)
            return self._panel_target(rest, slider) if slider is not None else None
        if kind == "button":
            button = self._button(rest)
            name = self.buttons.get(rest, (None, ""))[1]
            return self._button_target(rest, button, name) if button is not None else None
        if kind == "param":
            pv = self._param_value(key, rest)
            if pv is not None:
                return Target(key, "", pv.parent(), lambda v, _p, pv=pv: pv.setValue(
                    scale(v, pv.minimum, pv.maximum)))
        return None

    def _param_value(self, key: str, rest: str):
        """The ParamValue of a param: key; found once, then kept (a knob sends
        many values a second)."""
        cached = self._found.get(key)
        pv = cached() if cached is not None else None
        if pv is not None:
            return pv
        editor_key, group, name = (rest.split(":", 2) + ["", ""])[:3]
        editors = list(getattr(self.window, "editors", []) or [])
        app = QApplication.instance()
        if app is not None:  # editors shown inside other windows (the Programs page)
            editors += [w for w in app.allWidgets() if hasattr(w, "values") and hasattr(w, "block_of")]
        for editor in editors:
            if not hasattr(editor, "block_of") or self._editor_key(editor) != editor_key:
                continue
            for spec, value in editor.values.items():
                block = editor.block_of.get(spec)
                if spec.name == name and (getattr(block, "key", "") or "") == group:
                    self._found[key] = weakref.ref(value)
                    return value
        return None

    # ---------------------------------------------------------- the menu
    def eventFilter(self, watched, event) -> bool:  # noqa: N802 (Qt)
        kind = event.type()
        if kind == QEvent.Type.ContextMenu and isinstance(watched, QWidget):
            target = self.target_at(watched)
            if target is not None:
                self.show_menu(target, event.globalPos())
                return True
        elif kind == QEvent.Type.KeyPress and self._learning is not None:
            if event.key() == Qt.Key.Key_Escape:
                self.cancel_learning()
                return True
        return False

    def show_menu(self, target: Target, where: QPoint) -> None:
        menu = QMenu(target.widget)
        from jdxi_editor.ui.windows.jdxi.window_buttons import MENU_STYLE

        menu.setStyleSheet(MENU_STYLE)
        assign = menu.addAction(tr("Assign to MIDI Controller…"))
        ready = bool(getattr(self.controller, "is_open", False))
        assign.setEnabled(ready)
        if not ready:
            assign.setText(tr("Assign to MIDI Controller… (choose one in JD-Xi › MIDI Configuration)"))
        assign.triggered.connect(lambda: self.start_learning(target))
        current = self.assignments.for_target(target.key)
        if current is not None:
            remove = menu.addAction(tr("Remove Controller Assignment ({source})").format(
                source=current.source_text()))
            remove.triggered.connect(lambda: self.assignments.remove(target.key))
        menu.exec(where)

    # --------------------------------------------------------- learning
    def start_learning(self, target: Target) -> None:
        self._learning = target
        self.controller.learning = True  # nothing goes to the JD-Xi meanwhile
        self._hint.setText(tr("Move a knob or fader, or press a button, on the controller "
                              "for «{control}»   (Esc: cancel)").format(control=target.label))
        self._hint.adjustSize()
        widget = target.widget
        pos = (widget.mapToGlobal(QPoint(0, widget.height() + 6)) if isinstance(widget, QWidget)
               else QCursor.pos())
        self._hint.move(pos)
        self._hint.show()
        self._learn_timer.start(LEARN_TIMEOUT_MS)

    def cancel_learning(self) -> None:
        self._learning = None
        self.controller.learning = False
        self._learn_timer.stop()
        self._hint.hide()

    @property
    def is_learning(self) -> bool:
        return self._learning is not None

    # ---------------------------------------------------------- messages
    def on_message(self, message, _sent_on=None) -> None:
        """A message from the controller (GUI thread): learn it, or apply it."""
        kind = getattr(message, "type", "")
        if kind not in ("control_change", "note_on", "note_off"):
            return
        channel = message.channel
        if kind == "control_change":
            source, number, value = CC, message.control, message.value
            previous = self._last_cc.get((channel, number), 0)
            self._last_cc[(channel, number)] = value
            press = value >= PRESS_THRESHOLD > previous
        else:
            source, number = NOTE, message.note
            value = message.velocity if kind == "note_on" else 0
            press = kind == "note_on" and value > 0
        if self._learning is not None:
            if kind == "note_off" or (kind == "note_on" and not press):
                return  # the release of the key just learnt
            target = self._learning
            self.cancel_learning()
            self.assignments.assign(source, channel, number, target.key, target.label)
            self._flash(tr("«{control}» ← {source}").format(
                control=target.label, source=Assignment(source, channel, number, "").source_text()))
            return
        assignment = self.assignments.find(source, channel, number)
        if assignment is None:
            return
        target = self.resolve(assignment.target)
        if target is not None:
            target.apply(value, press)

    def _flash(self, text: str) -> None:
        self._hint.setText(text)
        self._hint.adjustSize()
        self._hint.show()
        QTimer.singleShot(1800, self._hint.hide)

