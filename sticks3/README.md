# M5Stack StickS3 — MicroPython

ESP32-S3-PICO-1-N8R8: dual-core Xtensa 240 MHz, 8 MB flash, 8 MB **octal** PSRAM, 1.14" ST7789 LCD, 250 mAh battery.
Pin diagram: [sticks3_pinout.png](sticks3_pinout.png) (unofficial, compiled from M5Stack's docs).

Hardware details (register maps, bring-up sequences, what was tried) come from the `M5StickS3` library in the
`micropython` repo; its [m5/CLAUDE.md](https://github.com/chrisbuerginrogers/micropython/blob/main/M5StickS3/m5/CLAUDE.md) is the long version. The `m5/` folder here is a trimmed copy of that library.

> **Tested on the board (MicroPython 1.28.0, Dec 2026):** the full demo ran without errors (system info, LCD, IMU, speaker,
> IR, Grove scan, Wi-Fi scan + join, BLE scan), and the dashboard's streamer program ran and streamed IMU, battery and pin
> data. Not verified by eye or ear: the LCD colours, speaker tones and IR output. The dashboard's controls (LCD fill, beep,
> Grove 5 V, charging) have not been exercised from the web page. The Grove scan found nothing (nothing attached).

## Setup

| Item | Detail |
|---|---|
| Download mode | Hold the side button (KEY2 / power button) about 2 s until the green LED flashes, release. A `/dev/cu.usbmodem*` port appears (shown as `USB JTAG_serial debug unit`). |
| Factory firmware | UIFlow2 (`V2.4.8` was on the unit). **No usable backup exists:** `read_flash` over this USB link stalled at about 4.5 MB twice (about 11 KB/s), so it was skipped before erasing. To get the original back, use M5Stack's UIFlow / M5Burner. |
| MicroPython | **`ESP32_GENERIC_S3-SPIRAM_OCT`** build from [micropython.org/download/ESP32_GENERIC_S3](https://micropython.org/download/ESP32_GENERIC_S3/). The plain/quad build does not work on this board (octal PSRAM). |
| After flashing | The board stays in the ROM bootloader (`boot:0x0 DOWNLOAD`) after esptool's reset. **Power it off, then unplug and replug USB without holding any button**; it then shows up as `Espressif Device` running MicroPython. |
| Files on the board | `m5/` (hardware helpers, for the demo), `bmi270_config.bin` (IMU blob, for the dashboard), `wifi.json` (optional, git-ignored). |

### Flash MicroPython

```sh
esptool.py --chip esp32s3 --port /dev/cu.usbmodemXXXX erase_flash
esptool.py --chip esp32s3 --port /dev/cu.usbmodemXXXX write_flash 0x0 ESP32_GENERIC_S3-SPIRAM_OCT-20260406-v1.28.0.bin
```

### Copy the support files

```sh
mpremote connect auto fs cp -r m5 :
mpremote connect auto fs cp bmi270_config.bin :bmi270_config.bin
mpremote connect auto fs cp wifi.json :wifi.json        # optional
```

## Capabilities

| Capability | Pins / address | MicroPython API | In demo | Notes |
|---|---|---|---|---|
| LCD, ST7789 135×240 | SPI: SCLK G40, MOSI G39, DC G45, CS G41, RST G21, backlight G38 | `m5.m5_display.Display` | colour fills, text everywhere | LCD power is gated by PMIC GPIO2 (the library handles it). Needs colour inversion on. Visible window sits at offset (52, 40) in the 240×320 GRAM. |
| Buttons | KEY1 (front, "A") G11, KEY2 (side, "B") G12, active low | `m5.m5_buttons.Buttons` | A = next demo, B = quit | Internal pull-ups. |
| IMU, BMI270 (accel + gyro) | internal I2C 0x68, SDA G47 / SCL G48 | `m5.m5_imu.IMU` | tilt readout on LCD | Needs Bosch's 8 KB config blob (embedded in the library; `bmi270_config.bin` is used by the dashboard). **No magnetometer.** |
| Power chip, M5PM1 | internal I2C 0x6E | `m5.m5_power` | power source, charge control | Rails (LCD, Grove 5 V, speaker) are gated here and **reset on every boot**, so re-enable them. |
| Battery voltage | PMIC regs 0x22/0x23, mV | `m5.m5_battery.Battery` | mV and rough % | Percentage is a linear 3.3-4.2 V estimate, not a fuel gauge. |
| Charging control | PMIC `PWR_CFG` bit 0 | `m5_power.set_charge_enable` | on at start | There is no "is charging" signal; `get_power_source()` reports USB / 5V-IO / battery presence only. |
| Speaker, ES8311 codec + AW8737 amp | I2S BCLK G17, WS G15, DOUT G14; codec I2C 0x18; amp enable = PMIC GPIO3 | `m5.m5_audio.Speaker` | four tones | MicroPython's I2S can't drive MCLK, so the codec runs from BCLK at 16 kHz. The codec has been seen to stop answering (`ENODEV`); catch it. |
| Microphone | I2S DIN G16 (same codec) | not wrapped | — | Input path of the ES8311 is not set up in the library yet. |
| IR LED + receiver | TX G46, RX G42, 38 kHz | `m5.m5_ir.IRTransmitter` / `IRReceiver` | blinks + one NEC frame | Raw pulse trains. The speaker amp must be off for the receiver to work. |
| Grove port (HY2.0-4P) | SDA G9, SCL G10, 5 V, GND | `machine.I2C` | bus scan | 5 V is off until `m5_power.power_on_grove_5v()`. |
| Hat2-Bus header | G1-G8, G43 (TX), G44 (RX), 3V3, GND | `machine.Pin` etc. | — | Free for your own use. The dashboard can drive or pull each pin. |
| Wi-Fi 2.4 GHz | on-chip | `network.WLAN` | scan, join | Join needs `wifi.json`. |
| Bluetooth 5 LE | on-chip | `bluetooth.BLE` | 3 s scan | |
| Chip temperature | on-chip | `esp32.mcu_temperature()` | system info | |
| USB | native USB D- G19 / D+ G20 | serial REPL | — | Programming and REPL. No separate UART bridge: a firmware hang can wedge USB until a reset or replug. |

There is no simple user LED on the StickS3; the LCD backlight (G38) is the closest thing.

## Things to know

- **Octal PSRAM build only.** The plain S3 build will not boot this board properly.
- **PMIC rails reset on boot.** LCD power, Grove 5 V and charging are cleared by every reset, so scripts must turn them on again. The library does this inside each class.
- **Speaker vs IR receiver.** M5Stack notes the amp must be off for reliable IR reception. Call `m5_power.power_off_speaker()` first.
- **BMI270 needs its config blob** (Bosch BSD-3). Without it the chip reads all zeros. The library's `BMI270.__init__` must also *not* call the magnetometer aux setup (it would clobber the power registers; the library already skips it).
- **Grove accessories.** An analog potentiometer on G10 cannot share the bus with an I2C hub (the hub's pull-ups swamp the signal).
- **MicroPico in VS Code** auto-connects to the serial port and blocks mpremote ("could not enter raw repl"). Check `lsof /dev/cu.usbmodem*`.
- **One program on the serial port at a time** (mpremote, VS Code REPL and the dashboard cannot share it).

## Files

| File | Purpose |
|---|---|
| `sticks3_demo.py` | Showcase: system info, LCD colours, battery/power, IMU, buttons, speaker, IR, Grove scan, Wi-Fi, BLE. BtnA skips, BtnB quits. |
| `dashboard.html` | Live Chrome dashboard (Web Serial): accel/gyro plots, attitude and heading, battery graph, 29 GPIO states, buttons, controls for LCD colour, backlight, beep, IR LED, Grove 5 V and charging. Open it through `../index.html`, or `?demo=1` for synthetic data. |
| `m5/` | Hardware helpers copied from the `micropython` repo's M5StickS3 library (power, display, battery, buttons, IMU, audio, IR). |
| `bmi270_config.bin` | Bosch BMI270 config blob (BSD-3), used by the dashboard streamer. |
| `sticks3_pinout.png` | Pin diagram. |
| `wifi.json` | `{"ssid": "...", "password": "..."}`. Git-ignored, optional. |

## Usage

```sh
# Run the demo (BtnA = next, BtnB = quit)
mpremote connect auto run sticks3_demo.py

# Run on every boot
mpremote connect auto fs cp sticks3_demo.py :main.py + reset

# REPL
mpremote connect auto repl
```

In VS Code, **Ctrl+B** opens the Run / REPL menu (see `.vscode/tasks.json`).

### Dashboard

Open `../index.html` in Chrome or Edge, choose **StickS3**, press **Connect** and pick the port. The page interrupts whatever is
running, uploads a small streaming program over the REPL (nothing is written to flash), and plots the JSON it prints.
Press **Disconnect** or reset the board to return to normal. If a `main.py` is running, hold BtnB / press reset and try again.

## Restoring factory firmware

There is no local backup (see Setup). Reinstall M5Stack's UIFlow2 firmware with M5Burner.
