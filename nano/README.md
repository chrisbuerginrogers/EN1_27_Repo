# M5Stack NanoC6 — MicroPython

ESP32-C6FH4 (RISC-V, 160 MHz, 4 MB flash, ~320 KB free heap) running MicroPython v1.29.0 (`ESP32_GENERIC_C6`).
Serial port on this Mac: `/dev/cu.usbmodem2101` (native USB, Espressif JTAG/serial).

## Capabilities

| Capability | Pins / module | MicroPython API | In demo | Status |
|---|---|---|---|---|
| RGB LED (WS2812) | data GPIO20, power-enable GPIO19 (set high) | `neopixel.NeoPixel` | rainbow | Tested |
| Blue LED (active high) | GPIO7 | `machine.PWM` | breathing fade | Tested |
| User button | GPIO9 (pull-up, pressed = 0) | `machine.Pin` | skip / quit / colour counter | Not tested (needs a press) |
| IR transmitter | GPIO3, 38 kHz carrier | `esp32.RMT(..., tx_carrier=(38000, 33, 1))` | NEC burst | Runs without error; LED output not verified |
| Grove I2C port | SDA GPIO2, SCL GPIO1 | `machine.I2C` | bus scan | Tested (no sensor attached) |
| Wi-Fi 6 (2.4 GHz) | on-chip | `network.WLAN` | scan with signal bars, connect | Tested |
| Bluetooth 5 LE | on-chip | `bluetooth.BLE` | 3 s scan | Tested (25 devices) |
| Clock via NTP | Wi-Fi + `ntptime` | `ntptime.settime()` | UTC sync, tries 4 servers | Tested |
| US Eastern time with DST | — | `eastern()` in the demo | local time after sync | Tested at all DST boundaries |
| Chip temperature | on-chip | `esp32.mcu_temperature()` | system info | Tested |
| Memory / flash stats | — | `gc`, `os.statvfs` | system info | Tested |
| Deep sleep | RTC | `machine.deepsleep()`, `esp32.wake_on_ext1` | mentioned only | Not demoed |
| 802.15.4 (Thread/Zigbee) | on-chip radio | — | — | Not exposed in MicroPython |

## Limitations

- **No battery and no RTC.** USB-C 5 V only. The clock resets to 2000-01-01 on every power-up, so the demo re-syncs over NTP.
- **2.4 GHz Wi-Fi only.**
- **One program on the serial port at a time.** Stop a running task before starting another mpremote session.
- **Clock is UTC.** Use `eastern()` for local time. The DST rule is hard-coded for the US.

## Files

| File | Purpose |
|---|---|
| `nanoc6_demo.py` | The demo. Loops through every capability above. |
| `wifi.json` | `{"ssid": "...", "password": "..."}`. Copied to the board, read by the NTP step. Git-ignored. |
| `factory_backup.bin` | Full 4 MB dump of M5's original firmware. Git-ignored. |
| `.vscode/tasks.json` | Ctrl+B menu: Run on ESP / Open REPL on ESP / Copy to ESP as main.py. |

## Usage

```sh
# Run the demo (button: short press = next demo, hold ~1 s = quit)
mpremote connect auto run nanoc6_demo.py

# Put the Wi-Fi credentials on the board (needed for NTP)
mpremote connect auto fs cp wifi.json :wifi.json

# Interactive REPL
mpremote connect auto repl

# Run the demo on every boot
mpremote connect auto fs cp nanoc6_demo.py :main.py + reset
```

In VS Code, **Ctrl+B** opens the menu for these tasks.

## Reflashing

```sh
# MicroPython
esptool.py --chip esp32c6 --port /dev/cu.usbmodem2101 erase_flash
esptool.py --chip esp32c6 --port /dev/cu.usbmodem2101 write_flash 0x0 ESP32_GENERIC_C6-20260824-v1.29.0.bin

# Restore M5 factory firmware
esptool.py --chip esp32c6 --port /dev/cu.usbmodem2101 write_flash 0x0 factory_backup.bin
```

If the board does not enter download mode, hold the button while plugging in USB.
