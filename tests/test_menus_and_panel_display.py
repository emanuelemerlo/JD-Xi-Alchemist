#!/usr/bin/env python3
"""Menus outside the menu bar take the app's colours; the panel display gets
its whole place (with the layout's default margins «Oct 0» was cut off)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QWidget

from jdxi_editor.ui.windows.jdxi.containers.digital_display import add_digital_display
from jdxi_editor.ui.windows.jdxi.window_buttons import MENU_BAR_STYLE, MENU_STYLE

_APP = QApplication.instance() or QApplication([])


def test_the_menu_style_is_dark_and_part_of_the_menu_bar_style():
    assert "QMenu {" in MENU_STYLE and "#111111" in MENU_STYLE
    assert MENU_STYLE in MENU_BAR_STYLE


def test_the_panel_display_has_no_margins_around_it():
    central, parent = QWidget(), QWidget()
    display = add_digital_display(central, parent)
    margins = display.parentWidget().layout().contentsMargins()
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (0, 0, 0, 0)


def test_the_window_menu_is_a_child_of_the_menu_bar_and_styled():
    import inspect

    from jdxi_editor.ui.windows.jdxi import instrument

    source = inspect.getsource(instrument.JDXiInstrument._init_window_layout)
    assert 'QMenu(tr("&Window"), self.menuBar())' in source
    assert "menu.setStyleSheet(MENU_STYLE)" in source
