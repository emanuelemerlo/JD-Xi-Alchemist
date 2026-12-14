Playing with a MIDI Controller
==============================

The JD-Xi has 37 small keys. A keyboard or controller connected to the computer can play it
instead, with more keys, a sustain pedal, its wheels and its knobs, while JD-Xi Alchemist keeps
talking to the instrument as usual: reading tones, following its panel, saving programs.
Any controller works: there is nothing to install and no list of supported models.

Connecting it
-------------

1. Connect the controller to the computer (USB, or a MIDI interface) and start JD-Xi Alchemist.
2. **JD-Xi › MIDI Configuration…**: the JD-Xi's input and output stay as they are; under
   **MIDI Controller** choose the controller's port in **Controller (MIDI input)**.
3. **It plays**: *The part selected in the app* (the default: Part Select chooses which part the
   controller plays, as on the JD-Xi), or always one part (Digital Synth 1, Digital Synth 2,
   Analog Synth or Drums).
4. OK.

The choice is remembered. A controller plugged in later is used as soon as it appears; one
unplugged is let go, and taken again when it comes back.

What reaches the JD-Xi
----------------------

Whatever channel the controller sends on, what it plays goes to the part's channel at once:

* the **notes**, with their velocity; the window's keys light up as they are played;
* **pitch bend**, **modulation** and **aftertouch**; the window's wheels follow;
* the **sustain** pedal and the other control changes nobody assigned (volume, expression…);
* program changes.

A note still held when the part changes ends on the part that started it, so no note hangs.

Knobs, faders and buttons: MIDI Learn
-------------------------------------

The JD-Xi answers to its own control change numbers, which few controllers send. To have a knob,
fader or button of the controller drive a control of the app:

1. Right-click the control: a knob or switch of an editor, a slider of the main window's panel,
   or a button (Part Select, Octave, Arpeggio, Program and Tone − +, Vocoder, Effects, the MIDI
   Player's Play, Stop and Pause).
2. **Assign to MIDI Controller…**
3. Move a knob or fader, or press a button, on the controller. (**Esc** cancels.)

From then on the controller moves that control, across its whole range, and the app sends the
value to the JD-Xi as if it had been moved with the mouse; an editor that is open shows it. A
button is pressed by a key or pad (a note) or by a button that sends a control change.

* One knob drives one control: assigning it again moves it to the new control.
* A panel slider acts on the part selected, as the JD-Xi's knobs do; an editor's control always
  on its own part.
* What is assigned drives the app only: it is not also sent to the JD-Xi.
* To undo one: right-click the control › **Remove Controller Assignment**. **JD-Xi › MIDI
  Configuration…** lists them all, with **Remove** and **Remove All**.

If the controller does not play
-------------------------------

* Check that the port chosen under **MIDI Controller** is the controller's, not the JD-Xi's.
* On Windows a MIDI port is used by one program at a time: close a DAW or other program that has
  the controller open.
* **Tools › MIDI Monitor** shows what the JD-Xi receives.
