# M5 Atom Matrix

ESP32-PICO-D4 (4 MB flash, no PSRAM) with a 5×5 WS2812 RGB LED matrix, MPU6886 IMU, one button, an IR LED, a Grove port and four header pins. No battery, no screen, no PMIC.

![pinout](atom_matrix_pinout.jpg)

## Setup (done)

The board arrived with M5 UIFlow MicroPython (2020 build). It was erased (no backup was taken) and flashed with the generic ESP32 build:

```
esptool.py --chip esp32 --port /dev/cu.usbserial-XXXX --baud 115200 erase_flash
esptool.py --chip esp32 --port /dev/cu.usbserial-XXXX --baud 115200 write_flash -z 0x1000 ESP32_GENERIC-20260406-v1.28.0.bin
```

Use 115200 baud: the FTDI link here failed at 230400 and 460800. To restore the original firmware, use M5Burner. Result: MicroPython v1.28.0, about 142 KB heap free.

## Pins

| Function | Pin |
|---|---|
| WS2812 LED matrix (25, row-major, pixel 0 assumed top-left) | G27 |
| Button (input-only, no internal pull; external pull-up, low = pressed) | G39 |
| IR LED (transmit only, no receiver) | G12 |
| IMU MPU6886 (I2C 0x68, WHO_AM_I 0x19) | SDA G25, SCL G21 |
| Grove (yellow / white) | G32 / G26 |
| Header | G19 (MOSI), G22, G23 (CLK), G33 (MISO/ADC), 5 V, 3V3, GND |
| USB serial (FTDI, do not use) | G1 / G3 |

## Things to know

- The USB chip is an FTDI converter, not native USB. It shows as `/dev/cu.usbserial-*`, and the dashboard filters on vendor id 0x0403.
- Run the IMU I2C at 100 kHz; 400 kHz gave ENODEV in testing.
- The MPU6886 reads +1 g on its own Z axis the other way up from the other boards, so the demo and dashboard flip Y and Z (rotation about X) to read about +1 g on Z lying flat with the matrix up. That orientation is assumed, not checked.
- LEDs at full brightness are very bright. The demo uses 15%.
- G12 is a boot strapping pin; leave it low at reset.
- Only 4 MB flash: the filesystem has about 2 MB.
- esp32.mcu_temperature() does not exist here; use `(esp32.raw_temperature() - 32) / 1.8`.

## Files

- `atom_matrix_demo.py` – showcase: system info, rainbow, tilt bubble, button, IR, GPIO inputs, Wi-Fi + NTP, BLE. The button skips to the next demo.
- `dashboard.html` – live Web Serial dashboard (Chrome/Edge): IMU plots, attitude and heading, LED painter, button, IR, GPIO states, Wi-Fi card, device log. Use `?demo=1` for synthetic data.
- `atom_matrix_pinout.jpg` – M5Stack's pin map.

## Use

```
mpremote connect /dev/cu.usbserial-XXXX run atom_matrix_demo.py
mpremote connect /dev/cu.usbserial-XXXX fs cp atom_matrix_demo.py :main.py   # run on every boot
```

Optional `wifi.json` (`{"ssid": "...", "password": "..."}`, git-ignored) copied to the board enables the Wi-Fi demo.

Dashboard: open the page, click Connect, pick the serial port. It interrupts the board, uploads a streamer to RAM, and nothing is written to flash. Reset the board (unplug and replug) to return to the REPL or main.py.

## Test status

Checked on hardware: flashing, REPL, I2C scan, MPU6886 readings, the streamer output (IMU, pin mask, chip temperature), the demo's system info, and that the LED write runs without error.

Not checked: the LEDs' colours and pixel order (needs eyes), the button, IR output, the dashboard page itself in a browser, Wi-Fi, BLE.
