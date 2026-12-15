# Seeed XIAO 1.14" IPS Display (XIAO ESP32-S3 Plus)

[Seeed product page](https://www.seeedstudio.com/1-14-Inch-Display-Powered-by-XIAO-ESP32-S3-Plus-p-6991.html). A XIAO ESP32-S3 Plus (dual-core 240 MHz, 16 MB flash, 8 MB octal PSRAM, Wi-Fi + BLE, U.FL antenna connector) on a carrier with a **135 x 240 ST7789 IPS screen**, an **LSM6DS3 IMU**, a **PDM microphone**, **three user buttons**, a Grove I2C connector, a LiPo connector with a battery-voltage divider, a power slide switch, a user LED and a BOOT button.

![board overview](xiao_114_display_overview.jpg)

The bare XIAO pinout is also here: ![xiao pinout](xiao_s3_plus_pinout.jpg)

## Files

| File | What |
|---|---|
| `dashboard.html` | Live Web Serial dashboard (Chrome / Edge): IMU, orientation, microphone level, battery, buttons, screen fill / text / test pattern, **Screen setup**, backlight, user LED, GPIO list, Wi-Fi, BLE-MIDI keyboard |
| `xiao_114_display_demo.py` | Seven demos (screen, backlight, buttons, IMU, microphone, battery, Wi-Fi); button A = next |

Run the demo with `mpremote exec "$(cat xiao_114_display_demo.py)"`. Do **not** use `mpremote run`: it soft-resets the board when it ends and that switches the backlight off.

## Setup (done)

The 16 MB factory flash was read to `factory_backup.bin` first (git-ignored; restore with `esptool.py write_flash 0 factory_backup.bin`). Then the board was erased and flashed:

```
esptool.py --chip esp32s3 --port /dev/cu.usbmodemXXXX --baud 460800 erase_flash
esptool.py --chip esp32s3 --port /dev/cu.usbmodemXXXX --baud 460800 write_flash -z 0x0 ESP32_GENERIC_S3-SPIRAM_OCT-20260406-v1.28.0.bin
```

Result: MicroPython v1.28.0, about 8 MB heap and 14 MB of filesystem. Bootloader by hand: hold BOOT while pressing RESET (or plugging in).

## Pins (from Seeed's wiki and schematic)

| Function | XIAO name | GPIO | Notes |
|---|---|---|---|
| Microphone clock / data | D0 / D1 | 1 / 2 | PDM (ZTS6131) |
| Screen CS / DC | D2 / D3 | 3 / 4 | ST7789 over SPI |
| I2C SDA / SCL | D4 / D5 | 5 / 6 | shared by the IMU (0x6A) and the Grove connector |
| Button A (left) / B (right) | D6 / D7 | 43 / 44 | low = pressed, external pull-ups |
| Screen SCK / MOSI | D8 / D10 | 7 / 9 | no MISO wire: the screen cannot be read back |
| D9 | D9 | 8 | not connected |
| Pads D11 / D12 / D13 | | 38 / 39 / 40 | I2S pads (SD / SCK / WS), free |
| IMU interrupt | D14 | 41 | INT1 |
| D15 | | 42 | test point; the microphone code uses it as a dummy I2S word-select |
| Battery | D16 | 10 | ADC through a 316 k / 160 k divider (x 2.975) |
| Screen reset / backlight | D17 / D18 | 13 / 12 | backlight high = on (PWM works) |
| Button C (side) | D19 | 11 | low = pressed |
| User LED | | 21 | **active low** |
| BOOT | | 0 | low = pressed |
| USB | | 19 / 20 | native USB |

## Things to know

- **Attach the antenna.** There is no on-board Wi-Fi antenna: the U.FL connector needs the supplied one. With nothing attached a Wi-Fi scan found no networks (BLE still worked).
- **The screen geometry needs tuning.** The panel is 135 x 240 in a 240 x 320 controller, so rotation, offsets, colour order and inversion all matter. Seeed documents portrait as MADCTL 0x00 with offsets 52 / 40 and INVON, but with that setting this board showed shifted bars and swapped colours (red as yellow, blue as purple). Landscape 0xA0 with offsets 40 / 52 (the dashboard default) was the closest ("almost right") but **the edges were still off**; I could not read the frame buffer back to find out why. Use the dashboard's **Screen setup** card (orientation, BGR, invert, offsets, size; remembered in the browser and sent on connect) until the border and the F look right, then copy the numbers into the demo.
- The microphone is read by treating the PDM stream as raw I2S bits and measuring how much the density of ones varies. That is a loudness figure, not audio: idle reads about 2, speech 9 - 19.
- The battery figure comes from the schematic's divider values. No battery was fitted, so the USB-supplied reading (about 3.95 V) is all that was seen. There is no charge-status signal.
- ADC2 (G11 - G20) cannot be used while Wi-Fi is on.

## What was tested

Tested on the board: flash, IMU found at 0x6A and streaming, microphone responds to speech, battery pin reads, buttons idle high, the screen draws (colours, rectangles), backlight PWM, the dashboard's on-board program runs and answers `lcdcfg`, `lcdtest` and `bl`, and the demo's first stage (screen) starts.

Not tested: correct screen geometry (open, above), pressing the buttons, the IMU sign conventions and temperature (the die temperature reads low and noisy), a real battery, the dashboard in a live Web Serial session, Wi-Fi join (no antenna), the BLE-MIDI keyboard on this board, and demos after the first.
