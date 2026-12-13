# M5Stack Din Meter v1.1 — MicroPython

M5StampS3A core: ESP32-S3FN8 (dual-core Xtensa, 240 MHz, 8 MB flash, **no PSRAM**), 1.14" ST7789 LCD, rotary encoder with push button,
BM8563 RTC, buzzer, battery socket (3.7 V / 250 mAh) with a TP4057 charger, 6-36 V DC input, Port A and Port B (HY2.0-4P).
Pin sticker: [din_meter_pinmap.jpg](din_meter_pinmap.jpg) (cropped from M5Stack's product photo).

> **Tested on the board (MicroPython 1.28.0, Dec 2026):** the whole demo ran without errors (system info, LCD, battery, buzzer,
> RTC, Port scans, Wi-Fi join with NTP setting the RTC, BLE scan), and the dashboard's streamer ran and streamed pins, battery
> (about 4.03 V) and the RTC. **Confirmed by eye:** text pushed from the dashboard's Screen text card, and the `main.py` splash
> screen. Screen off/on and the knob-hold power off were used by the user (power off worked). Not verified: the buzzer tones (not
> heard), the encoder direction and counts per click, and the hold-the-knob wake from battery. Ports A and B found no devices
> (nothing attached).
>
> **Tip:** running `mpremote` commands soft-resets the board, which stops `main.py` and turns the backlight off. Press RST or
> replug USB to get the splash screen back.

## Setup

| Item | Detail |
|---|---|
| Download mode | Power off, hold the **G0** button on the Stamp-S3 while plugging in USB, release. A `/dev/cu.usbmodem*` port appears. |
| Factory firmware | M5's Din Meter demo. **No backup exists:** `read_flash` over USB stalled after about 3 MB (it was skipped before erasing), as on the StickS3. Restore with M5Burner. |
| MicroPython | **`ESP32_GENERIC_S3`** (the plain build, not the `SPIRAM_OCT` one: this chip has no PSRAM) from [micropython.org/download/ESP32_GENERIC_S3](https://micropython.org/download/ESP32_GENERIC_S3/). |
| After flashing | It booted MicroPython straight away here. If it stays in the ROM bootloader, power-cycle it (unplug and replug USB, without holding any button). |
| Files on the board | `boot.py` (holds G46 high), `dinlcd.py` (LCD helper), `dinpower.py` (knob-hold power off), `main.py` (= `din_main.py`, optional idle app), `wifi.json` (optional, git-ignored). |

```sh
esptool.py --chip esp32s3 --port /dev/cu.usbmodemXXXX erase_flash
esptool.py --chip esp32s3 --port /dev/cu.usbmodemXXXX write_flash 0x0 ESP32_GENERIC_S3-20260406-v1.28.0.bin
mpremote connect auto fs cp boot.py :boot.py
mpremote connect auto fs cp dinlcd.py :dinlcd.py
mpremote connect auto fs cp dinpower.py :dinpower.py
mpremote connect auto fs cp din_main.py :main.py          # optional: idle screen + knob-hold power off on every boot
mpremote connect auto fs cp wifi.json :wifi.json        # optional
```

## Capabilities

| Capability | Pins / address | MicroPython API | In demo |
|---|---|---|---|
| LCD, ST7789 240×135 (landscape) | DATA/MOSI G5, SCK G6, RS/DC G4, CS G7, RST G8, backlight G9 | `dinlcd.Display` (SPI) + `PWM` on G9 | colours, text, backlight |
| Rotary encoder | A G41, B G40 | `machine.Pin` interrupts, quadrature table | live count |
| Encoder push button / WAKE | G42 (pull-up, pressed = 0) | `machine.Pin` | skips demos |
| RTC, BM8563 (battery-backed) | I2C 0x51, SDA G11 / SCL G12 | `machine.I2C` | read, set from NTP |
| Battery voltage | ADC G10 (VBAT ÷ 2) | `machine.ADC` | volts and rough % |
| Buzzer | G3 | `machine.PWM` | four tones |
| Power latch HOLD | G46 | `machine.Pin` | `boot.py` |
| Port A (HY2.0-4P) | white G15, yellow G13, 5 V, GND | `machine.I2C` / `Pin` | bus scan |
| Port B (HY2.0-4P) | white G1, yellow G2, 5 V, GND | `machine.I2C` / `Pin` | bus scan |
| Wi-Fi 2.4 GHz, BLE 5 | on-chip | `network.WLAN`, `bluetooth.BLE` | scan, join, NTP, BLE scan |
| Chip temperature | on-chip | `esp32.mcu_temperature()` | system info |
| USB | native USB D- G19 / D+ G20 | serial REPL | programming |

## Power on and off

| | How |
|---|---|
| **Off** (software) | Hold the knob for 2 s (the idle app, the demo and the dashboard all do this), or press **Power off board** in the dashboard. On battery it cuts power (HOLD G46 low). On USB power the board cannot switch itself off: the screen goes dark and the next knob press restarts it. |
| **Off** (hardware, battery only) | Press the **RST** button: the small round black button on the **back** (the side with the USB-C port and the green terminal), just left of the Port A / Port B sockets, labelled "RST". |
| **On** (battery only) | Hold the knob (the WAKE button, G42) for about 2 s. Let go too early and it goes back off, because the program only latches the power (G46) about a second after waking. The hold-to-power-off ignores that first press. |
| **On** (USB) | Plug in USB. |

## Things to know

- **Keep G46 (HOLD) high.** (See Power on and off above.) On battery only, the board powers off unless G46 is driven high at start-up. [boot.py](boot.py) does it; the dashboard program does too. On USB power it stays on anyway.
- **No PSRAM.** Use the plain `ESP32_GENERIC_S3` build. Free heap is about 200 KB, and the default build runs the CPU at 160 MHz.
- **Battery reading.** G10 sees half of VBAT through a divider. The percentage is a rough linear estimate between 3.3 V and 4.15 V, not a fuel gauge. It reads the battery socket even when running from USB.
- **RTC stores UTC** in this folder's code, like the Capsule's. The dashboard shows it in your computer's time zone.
- **Encoder counts.** The demo decodes quadrature on both pins and both edges, so a "click" may be 2 or 4 counts. The dashboard has a "counts per turn" box (default 80) for the dial.
- **LCD orientation.** `dinlcd.py` uses landscape (`MADCTL = 0x60`, offsets x 40 / y 52). If the image is upside down, set `MADCTL = 0xA0`.
- **No IMU, no IR, no RGB LED** on this board.
- **One program on the serial port at a time** (mpremote, VS Code REPL and the dashboard cannot share it).

## Files

| File | Purpose |
|---|---|
| `din_demo.py` | Showcase of every feature above. The knob button skips a section. |
| `dinlcd.py` | LCD driver and 8×8 font, adapted from the M5StickS3 library (same panel, Din Meter pins, landscape). |
| `boot.py` | Sets G46 (HOLD) high on boot. |
| `dinpower.py` | Hold the knob 2 s to power off (battery) or go dark (USB). |
| `din_main.py` | Idle app: battery volts and encoder count on the LCD, plus the knob-hold power off. Copy to the board as `main.py`. |
| `dashboard.html` | Live Chrome dashboard (Web Serial): encoder dial and position plot, button, battery plot and gauge, RTC clock with set-from-computer, GPIO states, LCD colour / backlight, buzzer, Wi-Fi card. Open it through `../index.html`, or `?demo=1` for synthetic data. |
| `din_meter_pinmap.jpg` | Pin sticker. |
| `wifi.json` | `{"ssid": "...", "password": "..."}`. Git-ignored, optional. |

## Usage

```sh
# Run the demo (knob button = next section)
mpremote connect auto run din_demo.py

# Run on every boot
mpremote connect auto fs cp din_demo.py :main.py + reset

# REPL
mpremote connect auto repl
```

In VS Code, **Ctrl+B** opens the Run / REPL menu (see `.vscode/tasks.json`).

### Dashboard

Open `../index.html` in Chrome or Edge, choose **Din Meter v1.1**, press **Connect** and pick the port. The page interrupts whatever is
running, uploads a small streaming program over the REPL (nothing is written to flash) and plots the JSON it prints.
Press **Disconnect** or reset the board to return to normal.
