# BLE-MIDI speaker (StickS3)

The M5Stack StickS3 advertises as a Bluetooth MIDI device (`StickS3 Speaker`), synthesises the notes it receives (4-voice polyphony) and streams them as **I2S** audio to a digital amplifier (for example a MAX98357A board) and speaker. The amp is powered from the Grove port.

> **Status:** the basic speaker works (confirmed by the user). The nine instruments, button switching, the drum kit and the piano page's program-change and drum-pad sending were checked on a computer or in a quick start-up run only; I haven't heard them on the speaker.

## Wiring

I2S needs three signals (bit clock, word clock, data) but the Grove port only has two, so one wire comes from the Hat2-Bus header.

| StickS3 | Amp (MAX98357A) |
|---|---|
| Grove red, 5 V | VIN |
| Grove black, GND | GND |
| Grove yellow, G9 | DIN |
| Grove white, G10 | BCLK |
| Header G1 | LRC |

Leave the amp's SD pin unconnected (or tie it to VIN) and it plays the mono mix. GAIN unconnected is 9 dB. The amp's speaker output goes to a 4-8 Ω speaker. The pins are constants at the top of `speaker.py` if you want to move them.

## Run

```
mpremote cp -r ../sticks3/m5 :          # once: PMIC library that switches on the Grove 5 V rail
mpremote run speaker.py                 # try it (Ctrl-C to stop)
mpremote cp speaker.py :main.py         # start on every boot
```

It plays a four-note arpeggio first, so you know the amp and speaker work, then waits for a connection.

## Play it

Connect to `StickS3 Speaker` from any BLE-MIDI source:

- **The piano page** (needs Chrome or Edge, served over http): in the repo folder run `python3 -m http.server 8000`, open `http://localhost:8000/piano/`, click **Send notes to a BLE-MIDI speaker**, pick `StickS3 Speaker`, and click the keys. Tick **mute this page's sound** to hear only the stick. Don't also connect the stick in macOS Audio MIDI Setup; it only takes one Bluetooth connection.
- macOS: Audio MIDI Setup, Window, Show MIDI Studio, Bluetooth, Connect; then pick it as the output in a MIDI app.
- iOS: the Bluetooth MIDI setting in GarageBand or another synth app.

## Instruments

Nine sounds, each a different waveform plus its own volume envelope:

| # | Sound | How it's made |
|---|---|---|
| 0 | Piano | harmonics that fade out, plucked-style decay |
| 1 | Bells | strong 3rd/4th harmonics, long ring |
| 2 | Organ | steady harmonics, no decay, quick release |
| 3 | Pluck | bright, short decay (guitar, harp) |
| 4 | Bass | low harmonics, holds at half level |
| 5 | Strings | sawtooth-like, 140 ms swell in, slow release |
| 6 | Brass | rich harmonics, short swell |
| 7 | Flute | nearly a sine, soft attack |
| 8 | Synth | square wave |

Choose one with **BtnA** (next) or **BtnB** (previous) on the stick (it plays a middle C so you can hear it), or by sending a MIDI **Program Change**. General MIDI programs map by family: 0-7 piano, 8-15 bells, 16-23 organ, 24-31 and ethnic pluck, 32-39 bass, 40-55 and pads strings, 56-71 brass and reeds, 72-79 flute, 80-87 and FX synth.

The piano page sends its instrument choice automatically: pick "Violin" and the stick switches to Strings, "Flute" gives Flute, and so on. Notes already sounding keep their old sound; only new notes use the new instrument. Notes on MIDI channel 10 play the drum kit instead (below), and program changes on channel 10 are ignored.

## Drum kit (MIDI channel 10)

Send notes on channel 10 (status 0x99) and they play General MIDI percussion. Each drum is made from a sine "thump" and/or noise with its own decay. Drums are one-shots (note-off is ignored) and use four extra voices, so they never steal notes from the melody.

| Note | Drum | Note | Drum |
|---|---|---|---|
| 35, 36 | Kick | 46 | Open hi-hat |
| 38, 40 | Snare | 49, 57 | Crash |
| 37 | Side stick | 51, 53, 59 | Ride |
| 39 | Clap | 54 | Tambourine |
| 41, 43, 45, 47, 48, 50 | Toms, low to high | 56 | Cowbell |
| 42, 44 | Closed hi-hat | other | short hi-hat tick |

The piano page has a row of **Drum pads** that sends these once the speaker is connected. The screen shows `DRUM` when a drum was the last thing played.

## What it plays

Four melodic voices (the oldest is stolen for a fifth note) plus four drum voices, 22.05 kHz 16-bit mono. Note On/Off with velocity, Program Change, CC7 volume, CC120/123 all-notes-off, pitch bend (±2 semitones).

## Things to know

- The Grove 5 V rail is gated by the PMIC and resets on every boot, so the script turns it on each run.
- The built-in speaker (ES8311 codec) isn't used.
- The mixing loop is `@micropython.viper`; plain Python is too slow for 22 kHz polyphony.
- Latency is roughly 50 ms (I2S buffer plus one 12 ms block).
- If `PIN_LRC` G1 is wanted for something else, any free header pin (G2-G8) works.
- Only one program can use the serial port at a time; MicroPico in VS Code blocks `mpremote`.

## Pico W version: a Bluetooth speaker instead of an I2S amp

`pico_a2dp.py` does the same job on a Raspberry Pi Pico W (for example the Cytron Maker Pi Pico Mini W) with **no amplifier**: the piano page sends BLE-MIDI to the board, the board uses this folder's synth, and streams the result over Bluetooth Classic (A2DP) to any Bluetooth speaker or headphones. It needs the custom firmware in `../cytron_mini/a2dp_firmware/` (stock MicroPython has no Bluetooth Classic).

```
mpremote cp speaker.py :speaker.py          # the synth lives here
mpremote run pico_a2dp.py                   # speaker in pairing mode first; "python pico_a2dp.py test" adds a 2 s tone
```

It scans, connects to the audio device whose name contains `SPEAKER` (set at the top of the file; empty = strongest signal), then advertises as "Pico A2DP" for the piano page. The synth runs at 22.05 kHz and is upsampled to the 44.1 kHz stream; four notes plus a drum use about a third of the Pico's CPU. **Choosing the instrument on the board:** the Cytron's user button (GP20) steps through the same 9 instruments (short press = next, hold 0.7 s = previous), plays an audition middle C, and the RGB LED shows the instrument's colour. The piano page's program-change still works too. Expect 150 - 300 ms of Bluetooth delay. Status: the synth, upsampler and scan were run on a Pico W; pairing and sound from a real speaker are untested.
