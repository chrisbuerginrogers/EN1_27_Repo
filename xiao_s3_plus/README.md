# Seeed XIAO ESP32-S3 Plus

ESP32-S3 (dual-core, 240 MHz) with 16 MB flash, 8 MB octal PSRAM, Wi-Fi + BLE (U.FL antenna connector), USB-C, a battery charger, a user LED and a BOOT button. It has no IMU, screen or other on-board sensors, so the dashboard is about the pins.

![pinout](xiao_s3_plus_pinout.jpg)

## Setup (done)

The 16 MB factory flash was read to `factory_backup.bin` first (git-ignored; restore with `esptool.py write_flash 0 factory_backup.bin`). Then the board was erased and flashed with the octal-PSRAM build:

```
esptool.py --chip esp32s3 --port /dev/cu.usbmodemXXXX --baud 460800 erase_flash
esptool.py --chip esp32s3 --port /dev/cu.usbmodemXXXX --baud 460800 write_flash -z 0x0 ESP32_GENERIC_S3-SPIRAM_OCT-20260406-v1.28.0.bin
```

Result: MicroPython v1.28.0, about 8 MB heap (PSRAM) and 14 MB of filesystem. To enter the ROM bootloader by hand, hold BOOT while pressing RESET (or plugging in).

## Pins

| Seeed name | GPIO | Notes |
|---|---|---|
| D0 – D3 | 1 – 4 | ADC (A0 – A3), touch |
| D4 / D5 | 5 / 6 | ADC (A4, A5), touch, default I2C SDA / SCL |
| D6 / D7 | 43 / 44 | UART TX / RX |
| D8 / D9 / D10 | 7 / 8 / 9 | ADC (A8 – A10), touch, default SPI SCK / MISO / MOSI |
| D11 – D15 | 38 – 42 | back pads (D12 – D15 are also JTAG pins) |
| D16 | 10 | ADC_BAT: battery divider (and a pad); ADC1 |
| D17 / D18 / D19 | 13 / 12 / 11 | back pads, SPI1 SCK / MISO / MOSI; ADC2 |
| BOOT button | 0 | low = pressed; strapping pin |
| User LED (orange) | 21 | **active low** |
| USB | 19 / 20 | native USB, not usable as GPIO |

## Things to know

- **Attach the antenna.** There is no on-board Wi-Fi antenna: the U.FL connector needs the supplied antenna. With nothing attached, a Wi-Fi scan found no networks at all (BLE still saw nearby devices).
- The USB port is the chip's native USB, so it shows as `/dev/cu.usbmodem*` (vendor id 0x303a).
- ADC2 (G11 – G20) cannot be used while Wi-Fi is on; use ADC1 (G1 – G10) for analog work.
- Seeed's pin table lists ADC on G38 – G42; the ESP32-S3 has none there.
- Battery: the dashboard multiplies GPIO10 by 2, assuming a 2:1 divider. That is an assumption, not checked against a battery and a multimeter. With no battery fitted it shows roughly what the charger supplies.
- 8 MB of PSRAM means plenty of memory for Wi-Fi, BLE and larger buffers.

## Files

- `xiao_s3_plus_demo.py` – showcase: system info, LED blink and PWM breathing, BOOT button, ADC, touch, GPIO inputs, Wi-Fi + NTP, BLE scan. BOOT skips to the next demo.
- `dashboard.html` – live Web Serial dashboard (Chrome/Edge): state and edge history of every pin, selected-pin plot with Input / Pull-up / Pull-down / Drive modes, a live analog-input plot, battery plot, user LED control, PWM output on any free pin, Wi-Fi card, BLE-MIDI keyboard, device log, CSV export. Use `?demo=1` for synthetic data.
- `xiao_s3_plus_pinout.jpg` – front and back pin maps from the Seeed wiki.

## Use

```
mpremote connect /dev/cu.usbmodemXXXX run xiao_s3_plus_demo.py
mpremote connect /dev/cu.usbmodemXXXX fs cp xiao_s3_plus_demo.py :main.py    # run on every boot
```

Optional `wifi.json` (`{"ssid": "...", "password": "..."}`, git-ignored) copied to the board enables the Wi-Fi demo.

Dashboard: open the page, click Connect, pick the serial port. It interrupts the board, uploads a streamer to RAM, and nothing is written to flash. Press RESET to get the board back to the REPL or `main.py`.

## Test status

Checked on hardware: backup and flashing, REPL, the streamer output (pin mask, edges, chip temperature, ADC and battery readings), every demo function runs without an error (system info, PWM LED, ADC, touch, GPIO, BLE scan found 6 devices), and the dashboard page renders and runs its demo mode in Chrome.

Not checked: whether the LED visibly blinks or breathes, the BOOT button, touch readings against a finger, the Wi-Fi join (a scan found no networks without an antenna), the dashboard's Web Serial connection and controls (pin modes, PWM, analog select), the BLE-MIDI keyboard on this board, and the battery divider ratio.
