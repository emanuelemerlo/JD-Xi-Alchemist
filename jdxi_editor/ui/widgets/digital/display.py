"""
Digital Display

Usage Example:
==============
>>> digital = DigitalDisplay()
>>> digital.setPresetText("Grand Piano")
>>> digital.setPresetNumber(12)
>>> digital.setProgramText("User Program 1")
>>> digital.setProgramNumber(5)
>>> digital.setOctave(1)
"""



from decologr import Decologr as log
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from jdxi_editor.ui.widgets.digital.base import DigitalDisplayBase, display_font
from jdxi_editor.ui.widgets.digital.state import JDXiDisplayState


DISPLAY_FONT_PX = 16  # 17 was too wide with Consolas (Windows): the tone ran into «Oct»
MARGIN = 7  # from the display's edges
GAP = 8  # between the tone name and «Oct»


class DigitalDisplay(DigitalDisplayBase):
    """Digital LCD-style digital widget."""

    # The text's colour; None: the editors' LCD orange. The instrument panel
    # sets the JD-Xi display's red (see containers/digital_display.py)
    text_color: str | None = None

    def __init__(
        self,
        current_octave: int = 0,
        digital_font_family: str | None = None,
        active_synth: str = "D1",
        tone_name: str = "Init Tone",
        tone_number: int = 1,
        program_name: str = "Init Program",
        program_bank_letter: str = "A",
        program_number: int = 1,
        parent: QWidget = None,
    ):
        super().__init__(digital_font_family, parent)
        self.active_synth = active_synth
        self.current_octave = current_octave
        self.tone_name = tone_name
        self.tone_number = tone_number
        self.program_name = program_name or "Untitled Program"
        self.program_number = program_number
        self.program_bank_letter = program_bank_letter
        self.program_id = self.program_bank_letter + str(self.program_number)
        self.margin = 10  # Default margin for digital elements
        self._state: JDXiDisplayState = JDXiDisplayState(
            synth="D1",
            program_name="Init Program",
            program_id="A1",
            tone_name="Init Tone",
            tone_number=1,
            octave=0,
        )

        # Lazy import to avoid circular dependency
        from jdxi_editor.core.jdxi import JDXi

        self.setMinimumSize(
            JDXi.UI.Dimensions.LED.WIDTH, JDXi.UI.Dimensions.LED.HEIGHT
        )  # Set size matching digital
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Handles the rendering of the digital digital.

        :param event: QPaintEvent
        """
        painter = QPainter(self)
        if not painter.isActive():
            return  # Prevents drawing if painter failed to initialize
        painter.setRenderHint(QPainter.Antialiasing, False)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        self.draw_display(painter)

    def draw_display(self, painter: QPainter):
        """Draws the JD-Xi style digital with signature LCD treatment."""
        from jdxi_editor.ui.style.editor_style import AppEditorStyle

        display_x, display_y = 0, 0
        display_width, display_height = self.width(), self.height()

        self._paint_lcd_panel(painter)

        # clear monospaced letters over a faint dot matrix (see display_font)
        font = display_font(DISPLAY_FONT_PX)
        painter.setFont(font)
        program_text, tone_name_text, oct_text = self.display_lines(font, display_width)

        orange = QColor(self.text_color or AppEditorStyle.LCD_ORANGE)

        # No glow: sharp text on black reads better (it blurred on Windows)
        painter.setPen(QPen(orange))
        painter.drawText(display_x + MARGIN, display_y + 20, program_text)
        painter.drawText(display_x + MARGIN, display_y + 50, tone_name_text)
        oct_width = QFontMetrics(font).horizontalAdvance(oct_text)
        painter.drawText(display_x + display_width - MARGIN - oct_width, display_y + 50, oct_text)

    def display_lines(self, font: QFont, width: int) -> tuple[str, str, str]:
        """The program line, the tone line and «Oct», each fitting its place: «Oct» at the
        right edge, the names cut with «…» where they would reach it (the face the
        system gives can be wider than expected: Consolas on Windows)."""
        metrics = QFontMetrics(font)
        oct_text = f"Oct {self.current_octave:+}" if self.current_octave else "Oct 0"
        program_room = width - 2 * MARGIN
        tone_room = width - 2 * MARGIN - metrics.horizontalAdvance(oct_text) - GAP
        program_text = metrics.elidedText(f"{self.program_id}:{self.program_name}",
                                          Qt.TextElideMode.ElideRight, program_room)
        tone_text = metrics.elidedText(f"{self.active_synth}:{self.tone_name}",
                                       Qt.TextElideMode.ElideRight, tone_room)
        return program_text, tone_text, oct_text

    # --- Property Setters ---
    def setPresetText(self, text: str) -> None:
        """Set preset name and trigger repaint.

        :param text: str
        """
        self.tone_name = text
        self.update()

    def setPresetNumber(self, number: int) -> None:
        """Set preset number and trigger repaint.

        :param number: int
        """
        self.tone_number = number
        self.update()

    def setProgramText(self, text: str) -> None:
        """Set program name and trigger repaint.

        :param text: str
        """
        self.program_name = text
        self.update()

    def setProgramNumber(self, number: int) -> None:
        """Set program number and trigger repaint.

        :param number: int
        """
        self.program_number = number
        self.update()

    def setOctave(self, octave: int) -> None:
        """Set current octave and trigger repaint.

        :param octave: int
        """
        self.current_octave = octave
        self.update()

    def repaint_display(
        self,
        current_octave: int,
        tone_number: int,
        tone_name: str,
        program_name: str,
        active_synth: str = "D1",
    ) -> None:
        # Lazy import to avoid circular dependency
        from jdxi_editor.ui.editors.helpers.program import get_program_id_by_name

        self.current_octave = current_octave
        self.tone_number = tone_number
        self.tone_name = tone_name
        self.program_name = program_name or "Untitled Program"
        self.program_id = get_program_id_by_name(self.program_name)
        self.active_synth = active_synth
        self.update()

    def _update_display(
        self,
        synth_type,
        digital1_tone_name,
        digital2_tone_name,
        drums_tone_name,
        analog_tone_name,
        tone_number,
        tone_name,
        program_name,
        program_number,
        program_bank_letter="A",  # Default bank
    ):
        """Update the JD-Xi digital image.

        :param synth_type: str
        :param digital1_tone_name: str
        :param digital2_tone_name: str
        :param drums_tone_name: str
        :param analog_tone_name: str
        """
        # Lazy import to avoid circular dependency
        from jdxi_editor.core.jdxi import JDXi
        from jdxi_editor.ui.editors.helpers.preset import get_preset_list_number_by_name

        if synth_type == JDXi.Synth.DIGITAL_SYNTH_1:
            tone_name = digital1_tone_name
            tone_number = get_preset_list_number_by_name(
                tone_name, JDXi.UI.Preset.Digital.PROGRAM_CHANGE
            )
            active_synth = "D1"
        elif synth_type == JDXi.Synth.DIGITAL_SYNTH_2:
            tone_name = digital2_tone_name
            active_synth = "D2"
            tone_number = get_preset_list_number_by_name(
                tone_name, JDXi.UI.Preset.Digital.PROGRAM_CHANGE
            )
        elif synth_type == JDXi.Synth.DRUM_KIT:
            tone_name = drums_tone_name
            active_synth = "DR"
            tone_number = get_preset_list_number_by_name(
                tone_name, JDXi.UI.Preset.Drum.PROGRAM_CHANGE
            )
        elif synth_type == JDXi.Synth.ANALOG_SYNTH:
            tone_name = analog_tone_name
            active_synth = "AN"
            tone_number = get_preset_list_number_by_name(
                tone_name, JDXi.UI.Preset.Analog.PROGRAM_CHANGE
            )
        else:
            active_synth = "D1"
        log.message(f"current tone number: {tone_number}")
        log.message(f"current tone name: {tone_name}")
        self.repaint_display(
            current_octave=self.current_octave,
            tone_number=tone_number,
            tone_name=tone_name,
            program_name=program_name,
            active_synth=active_synth,
        )
