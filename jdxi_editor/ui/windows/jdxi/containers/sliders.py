"""
Slider container
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontInfo, QFontMetrics
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QSlider, QLabel, QVBoxLayout, QWidget

from jdxi_editor.core.jdxi import JDXi
from jdxi_editor.ui.widgets.midi.slider.amp import AmpEnvelopeSlider, AmpLevelSlider
from jdxi_editor.ui.widgets.midi.slider.effects import (
    DelaySlider,
    Effect1Slider,
    Effect2Slider,
    ReverbSlider,
)
from jdxi_editor.ui.widgets.midi.slider.filter.cutoff import FilterCutoffSlider
from jdxi_editor.ui.widgets.midi.slider.filter.resonance import FilterResonanceSlider
from jdxi_editor.ui.widgets.midi.slider.lfo import (
    LFOAmpDepthSlider,
    LFOFilterDepthSlider,
    LFOPitchSlider,
    LFORateSlider,
)
from jdxi_editor.ui.widgets.midi.slider.lfo.shape import LFOShapeSlider
from jdxi_editor.i18n import tr
from jdxi_editor.ui.windows.jdxi.panel_look import PANEL_SLIDER, SLIDER_NAME, SectionTitle


SLIDER_COUNT = 10  # Filter 2, Amp/Env 2, LFO 4, Effects 2
SECTION_GAP = 8  # between two sections, so their red rules stay apart


SLIDER_NAMES = ("Cutoff", "Reson.", "Level", "Env", "Rate", "Pitch", "Filter", "Amp",
                "Delay", "Reverb")


def _fitting(font: QFont, names, width: int) -> QFont:
    """*font*, smaller where one of *names* would be wider than its column (Reverb,
    Cutoff with larger text or wider system fonts were cut at the sides)."""
    fitted = QFont(font)
    size = QFontInfo(fitted).pixelSize()
    fitted.setPixelSize(size)
    while size > 8 and max(QFontMetrics(fitted).horizontalAdvance(n) for n in names) > width:
        size -= 1
        fitted.setPixelSize(size)
    return fitted


def add_slider_container(central_widget, midi_helper):
    """ad slider container"""
    slider_container = QWidget(central_widget)
    slider_container.setGeometry(
        JDXi.UI.Dimensions.SLIDER.X,
        JDXi.UI.Dimensions.SLIDER.Y,
        JDXi.UI.Dimensions.SLIDER.CONTAINER.WIDTH,
        JDXi.UI.Dimensions.SLIDER.CONTAINER.HEIGHT,
    )

    main_layout = QVBoxLayout(slider_container)
    main_layout.setContentsMargins(0, 0, 0, 0)
    main_layout.setSpacing(3)

    slider_row_container = QWidget(slider_container)
    slider_row_layout = QHBoxLayout(slider_row_container)
    slider_row_layout.setContentsMargins(0, 0, 0, 0)
    # Every slider in a column of the same width, the sections a fixed gap apart:
    # evenly spaced, whatever the names' widths (the columns took their width from
    # the names and the sections' stretch, so the spacing came out uneven)
    slider_row_layout.setSpacing(SECTION_GAP)
    column_width = (JDXi.UI.Dimensions.SLIDER.CONTAINER.WIDTH - 3 * SECTION_GAP) // SLIDER_COUNT

    slider_height = JDXi.UI.Dimensions.SLIDER.HEIGHT
    slider_style = JDXi.UI.Style.ADSR_DISABLED

    def create_slider_with_label(label_text, slider_widget):
        """create a slider with a label"""
        container = QWidget()
        container.setFixedWidth(column_width)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        label = QLabel(label_text)
        label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        label.setMaximumHeight(20)

        slider_widget.setFixedHeight(slider_height)
        slider_widget.setStyleSheet(slider_style)

        # The name centred over the slider: the slider's own label is left-aligned
        # (so the two did not line up); this column's label, centred, replaces it
        inner = slider_widget.layout()
        own = None
        if inner is not None:
            for i in range(inner.count()):
                child = inner.itemAt(i).widget()
                if isinstance(child, QLabel) and child.text():
                    own = child
                    break
        if own is not None:
            label.setText(own.text())
            label.setStyleSheet(SLIDER_NAME)  # printed red, as on the panel
            font = own.font()  # a little smaller: ten names side by side must not touch
            if font.pointSizeF() > 0:
                font.setPointSizeF(font.pointSizeF() * 0.85)
            else:
                font.setPixelSize(max(9, int(font.pixelSize() * 0.85)))
            # one size for every name: the largest at which all of them fit
            label.setFont(_fitting(font, SLIDER_NAMES, column_width - 2))
            own.hide()
            # the slider sits in the middle of the column (its wrapper is wider
            # than the column and kept the slider at its left edge)
            for i in range(inner.count()):
                child = inner.itemAt(i).widget()
                if isinstance(child, QSlider):
                    inner.setAlignment(child, Qt.AlignmentFlag.AlignHCenter)
                    child.setStyleSheet(PANEL_SLIDER)  # red-ringed cap (see PANEL_SLIDER)
            slider_widget.setMinimumWidth(0)
            slider_widget.setSizePolicy(QSizePolicy.Policy.Ignored, slider_widget.sizePolicy().verticalPolicy())
            # short enough for its column under the section's title (taller, it was
            # cut at the bottom and the cap at its lowest showed only in half)
            slider_widget.setFixedHeight(slider_height - label.sizeHint().height() - 10)
            layout.addWidget(label)
        layout.addWidget(slider_widget)

        return container

    def create_columns_with_label(label_text, *columns):
        """A section of the panel: its name over a red rule, then its sliders."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        layout.addWidget(SectionTitle(label_text))
        row_layout = QHBoxLayout()
        row_layout.setSpacing(0)  # the columns side by side: their width is the spacing
        layout.addLayout(row_layout)
        for column in columns:
            row_layout.addWidget(column)
        return container

    # Create sliders with tooltips
    filter_cutoff_slider = FilterCutoffSlider(midi_helper, label="Cutoff")
    filter_cutoff_slider.setToolTip(
        tr("Filter Cutoff: Sets the filter cutoff frequency for all MIDI channels")
    )

    filter_resonance_slider = FilterResonanceSlider(midi_helper, label="Reson.")
    filter_resonance_slider.setToolTip(
        tr("Filter Resonance: Sets the filter resonance (Q) for all MIDI channels")
    )

    amp_level_slider = AmpLevelSlider(midi_helper, label="Level")
    amp_level_slider.setToolTip(
        tr("Amp Level: Sets the amplifier level for all MIDI channels")
    )

    amp_env_slider = AmpEnvelopeSlider(midi_helper, label="Env")
    amp_env_slider.setToolTip(
        tr("Amp Envelope: shorter or longer than the program's envelope, for all MIDI channels "
           "(in the middle: the program as saved; back there with every program)")
    )

    lfo_rate_slider = LFORateSlider(midi_helper, label="Rate")
    lfo_rate_slider.setToolTip(
        tr("LFO Rate: Sets the LFO rate (speed) for all MIDI channels")
    )

    lfo_pitch_slider = LFOPitchSlider(midi_helper, label="Pitch")
    lfo_pitch_slider.setToolTip(
        tr("LFO Pitch Depth: Sets the LFO pitch modulation depth for all MIDI channels")
    )

    lfo_filter_slider = LFOFilterDepthSlider(midi_helper, label="Filter")
    lfo_filter_slider.setToolTip(
        tr("LFO Filter Depth: Sets the LFO filter modulation depth for all MIDI channels")
    )

    lfo_amp_slider = LFOAmpDepthSlider(midi_helper, label="Amp")
    lfo_amp_slider.setToolTip(
        tr("LFO Amp Depth: Sets the LFO amplitude modulation depth for all MIDI channels")
    )

    effect1_slider = Effect1Slider(midi_helper, label="Efx1")
    effect1_slider.setToolTip(
        tr("Effect 1: Sets the Effect 1 send level for all MIDI channels")
    )

    effect2_slider = Effect2Slider(midi_helper, label="Efx2")
    effect2_slider.setToolTip(
        tr("Effect 2: Sets the Effect 2 send level for all MIDI channels")
    )

    lfo_shape_slider = LFOShapeSlider(midi_helper, label="LFSh")
    lfo_shape_slider.setToolTip(
        tr("LFO Shape: Sets the LFO waveform shape for all MIDI channels")
    )

    delay_slider = DelaySlider(midi_helper, label="Delay")
    delay_slider.setToolTip(tr("Delay: Sets the delay send level for all MIDI channels"))

    reverb_slider = ReverbSlider(midi_helper, label="Reverb")
    reverb_slider.setToolTip(tr("Reverb: Sets the reverb send level for all MIDI channels"))

    filter_cutoff_container = create_slider_with_label("Cut.", filter_cutoff_slider)
    filter_resonance_container = create_slider_with_label(
        "Reson.", filter_resonance_slider
    )

    amp_level_container = create_slider_with_label("Level", amp_level_slider)
    amp_env_container = create_slider_with_label("Env", amp_env_slider)

    lfo_rate_container = create_slider_with_label("Rate", lfo_rate_slider)
    lfo_pitch_container = create_slider_with_label("Pitch", lfo_pitch_slider)

    lfo_filter_container = create_slider_with_label("Filter", lfo_filter_slider)
    lfo_amp_container = create_slider_with_label("Amp", lfo_amp_slider)

    # lfo_shape_container = create_slider_with_label("LFO", lfo_shape_slider)

    delay_container = create_slider_with_label("Dely.", delay_slider)
    reverb_container = create_slider_with_label("Revb.", reverb_slider)

    slider_row_layout.addStretch(1)  # what the columns leave, half each side
    slider_row_layout.addWidget(
        create_columns_with_label(
            "Filter", filter_cutoff_container, filter_resonance_container
        )
    )
    # as the JD-Xi's sections: AMP/ENV, and one LFO over its rate and three depths
    slider_row_layout.addWidget(
        create_columns_with_label("Amp/Env", amp_level_container, amp_env_container)
    )
    slider_row_layout.addWidget(
        create_columns_with_label(
            "LFO", lfo_rate_container, lfo_pitch_container,
            lfo_filter_container, lfo_amp_container,
        ),
    )
    slider_row_layout.addWidget(
        create_columns_with_label("Effects", delay_container, reverb_container)
    )
    slider_row_layout.addStretch(1)

    # Add to main layout
    slider_row_container.setStyleSheet(JDXi.UI.Style.ADSR_DISABLED)
    main_layout.addWidget(slider_row_container)
    # by name, for the window to show the instrument's values (see follow.py)
    return {
        "cutoff": filter_cutoff_slider,
        "resonance": filter_resonance_slider,
        "level": amp_level_slider,
        "envelope": amp_env_slider,
        "lfo_rate": lfo_rate_slider,
        "lfo_pitch": lfo_pitch_slider,
        "lfo_filter": lfo_filter_slider,
        "lfo_amp": lfo_amp_slider,
        "delay": delay_slider,
        "reverb": reverb_slider,
    }
