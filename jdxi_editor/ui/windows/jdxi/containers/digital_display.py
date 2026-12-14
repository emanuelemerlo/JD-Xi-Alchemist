"""
create digital digital container
"""

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from jdxi_editor.core.jdxi import JDXi
from jdxi_editor.ui.widgets.digital.display import DigitalDisplay


def add_digital_display(central_widget, parent, digital_font_family=None):
    """Add container with digital digital on the JD-Xi image"""
    central_widget.setLayout(QVBoxLayout())

    digital_display_container = QWidget(central_widget)
    digital_display_container.setGeometry(
        JDXi.UI.Dimensions.LED.X,
        JDXi.UI.Dimensions.LED.Y,
        JDXi.UI.Dimensions.LED.WIDTH,
        JDXi.UI.Dimensions.LED.HEIGHT,
    )
    digital_display_layout = QHBoxLayout()
    # no margins: the display is as wide as its place (with the default margins
    # its right side, «Oct 0», was cut off)
    digital_display_layout.setContentsMargins(0, 0, 0, 0)
    digital_display_container.setLayout(digital_display_layout)
    digital_display = DigitalDisplay(
        parent=parent,
        digital_font_family=digital_font_family,
    )
    # red, as the JD-Xi's display
    from jdxi_editor.ui.windows.jdxi.panel_look import DISPLAY_RED

    digital_display.text_color = DISPLAY_RED
    digital_display_layout.addWidget(digital_display)
    return digital_display
