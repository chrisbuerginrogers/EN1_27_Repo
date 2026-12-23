# Cytron Maker Pi Pico Mini W

A carrier for a Raspberry Pi Pico W (RP2040, 2 MB flash, 264 KB RAM, CYW43439 Wi-Fi + Bluetooth LE), 23 x 54 mm. The carrier adds six GPIO status LEDs, a user button, a passive piezo buzzer, a WS2812B RGB LED, a LiPo connector with charger, and three JST-SH Maker Ports (Qwiic / STEMMA QT compatible). There is no IMU, screen or microphone. [Cytron's datasheet](https://core-electronics.com.au/attachments/uploads/Maker-Pi-Pico-Mini-Datasheet.pdf) (rev 1.0, June 2022) is the source for everything below.

![pinout](cytron_mini_pinout.png)

## Files

| File | What |
|---|---|
| `dashboard.html` | Live Web Serial dashboard (Chrome / Edge): every GPIO's state and history, A0 / A1 analog plot, on-chip temperature, user button, RGB LED colour and brightness, buzzer pitch (and a scale), Pico W LED, drive / pull / PWM on any free pin, I2C scan of the three Maker Ports, Wi-Fi, a **Bluetooth speaker** pairing card (Scan / Pair & connect / Test tone; needs the A2DP firmware), BLE-MIDI keyboard. `?demo=1` shows synthetic data. |
| `cytron_mini_demo.py` | Seven demos (system info, LED chase, RGB rainbow, buzzer scale, button, analog inputs, Wi-Fi); the user button skips to the next |
| `a2dp_firmware/` | **Custom MicroPython with Bluetooth Classic**, so the board can pair with a Bluetooth speaker: patches, a ready-built UF2 and notes. Stock MicroPython cannot do this. |
| `cytron_mini_pinout.png` | Cytron's pinout diagram (cropped from the datasheet) |

## Setup

MicroPython for the Pico W is a UF2 file. Hold the **BOOTSEL** button on the Pico while plugging in USB, a drive called `RPI-RP2` appears, and you drag the file onto it. Use the **Raspberry Pi Pico W** build from <https://micropython.org/download/RPI_PICO_W/>; the board reboots into MicroPython and shows up as `/dev/cu.usbmodem*`. The firmware must be the **W** build for Wi-Fi, Bluetooth, and the `"LED"` pin name the dashboard uses.

## Pins (from the datasheet)

| Function | GPIO | Notes |
|---|---|---|
| Status LEDs | GP0 - GP5 | light when the pin is high; cut the solder jumper next to the LiPo connector to disable them |
| User button | GP20 | low = pressed (the dashboard turns on the internal pull-up) |
| Piezo buzzer | GP18 | passive: give it a PWM frequency, 50 % duty |
| RGB LED (WS2812B) | GP28 | `neopixel.NeoPixel(Pin(28), 1)`; very bright, scale it down |
| Maker Port 1 | GP0 (SDA0), GP1 (SCL0) | I2C0, shared with two status LEDs |
| Maker Port 2 | GP4 (SDA0), GP5 (SCL0) | I2C0 (port 1 and 2 cannot be used at once) |
| Maker Port 3 | GP26 (SDA1), GP27 (SCL1) | I2C1, also ADC A0 / A1 |
| Analog in | GP26 (A0), GP27 (A1), GP28 (A2, taken by the RGB LED) | 0 - 3.3 V |
| Other free pins | GP6 - GP17, GP19, GP21, GP22 | header breakout |
| Pico W only | GP23, GP24, GP25, GP29 | belong to the Wi-Fi chip; the Pico W LED is `Pin("LED")`, not a GPIO |
| Reset button | RUN | resets the Pico |

The port pins also have UART (GP0/GP1 UART0, GP4/GP5 UART1) and SPI roles; see the pinout picture. Power: USB 4.5 - 5.5 V or a single-cell LiPo 3.3 - 4.2 V, charged over USB (the CHG LED lights while charging). GPIO levels are 3.3 V (inputs tolerate up to 3.6 V).

## Things to know

- GP0 - GP5 are wired to LEDs: the pins read fine, but anything weak you connect there is loaded by the LED. Driving them is a quick way to see the dashboard work.
- PWM slices are shared: pins GP*n* and GP*n*^1 are two channels of one slice and must use the same frequency (slice = GP / 2 mod 8, so GP0, GP1, GP16 and GP17 are one slice too). The buzzer's slice also holds GP19, GP2 and GP3. The dashboard shows the slice for the selected pin.
- Scanning Maker Port 3 turns GP26 / GP27 into I2C pins; the dashboard restores them as analog inputs afterwards.
- The battery voltage is not measured by the dashboard: VSYS is on GP29, which the Pico W shares with the Wi-Fi chip.
- The Pico's own USB is the only serial link. Only one program can use the port at a time, so close mpremote / the VS Code REPL before pressing Connect.
- The on-chip temperature sensor is only good to a couple of degrees and reads the die, not the room.

## Use

```
mpremote connect /dev/cu.usbmodemXXXX run cytron_mini_demo.py
mpremote connect /dev/cu.usbmodemXXXX fs cp cytron_mini_demo.py :main.py   # run on every boot
```

Optional `wifi.json` (`{"ssid": "...", "password": "..."}`, git-ignored) copied to the board enables the Wi-Fi join in the demo.

Dashboard: open `dashboard.html` (or pick it in the top-level `index.html`), click Connect, pick the serial port. It interrupts the board, uploads a streamer to RAM, and nothing is written to flash. Press Disconnect or reset the board to go back to the REPL or `main.py`.

The BLE-MIDI keyboard makes the board advertise as "MakerPicoMini MIDI". Tick "also play the note on the buzzer" to hear the notes from the board itself (one voice, the last key pressed).

## Test status

Tested on a board on 2026-12-23. It arrived with MicroPython 1.23.0 and an empty filesystem; I put it in the bootloader with `mpremote ... bootloader` and copied `RPI_PICO_W-20260824-v1.29.0.uf2` onto `RPI-RP2`. Results:

- The dashboard's streamer uploads over the raw REPL exactly as the page does it, starts, and streams about 25 lines a second (button released reads high, A0 / A1 float near 0.6 V, chip temperature 27 - 31 C).
- Every command was sent over serial and accepted: RGB, buzzer, Pico W LED (on, blink, off), driving GP2 high and low (read back correctly), PWM on GP6, I2C scan of all three Maker Ports (nothing plugged in, so empty lists), Wi-Fi status / scan (found the local networks) / ping (correctly says not connected), BLE-MIDI start, and a MIDI note with the buzzer option. Ctrl-C stops the streamer and returns to the REPL.
- The demo starts and its first two stages run.

Bluetooth speaker pairing was added afterwards and needs the custom firmware in `a2dp_firmware/` (the board in this test now runs it). The scan returns real results; pairing with and streaming to an actual speaker has **not** been tried yet.

Not checked, because it needs a person looking at or touching the board: that the RGB LED colour order is right, that the buzzer is audible, button polarity (the pin reads high at rest, so low = pressed is expected), an I2C scan with a module, a Wi-Fi join, a BLE-MIDI connection from a computer or phone, and the dashboard page in an actual Chrome session (the Web Serial path itself, as opposed to the serial protocol above).
