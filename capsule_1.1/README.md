# M5Stack Capsule v1.1 — MicroPython

Stamp-S3A core: ESP32-S3 (dual-core Xtensa, 160 MHz), 8 MB flash, no PSRAM, ~210 KB free heap, 250 mAh battery.
Running MicroPython v1.29.0 (`ESP32_GENERIC_S3`). Pin diagram: [capsule_v1.1_pinmap.jpg](capsule_v1.1_pinmap.jpg).

## Capabilities

| Capability | Pins / address | MicroPython API | In demo | Status |
|---|---|---|---|---|
| RGB status LED (WS2812) | G21, power switch G38 (must be high) | `neopixel.NeoPixel` | rainbow, IMU tilt colours | Runs without error; not verified visually |
| Buzzer | G2 | `machine.PWM` | Ode to Joy | Runs without error; not verified by ear |
| Wake button | G42 (pull-up, pressed = 0) | `machine.Pin` | skip / quit / colour + chirp | Not tested (needs a press) |
| IMU, BMI270 (accel + gyro) | I2C 0x69, SDA G8 / SCL G10 | `machine.I2C` + Bosch config blob | live tilt (roll / pitch) | Tested: reads 1.00 g on Z |
| RTC, BM8563 (battery-backed) | I2C 0x51, same bus | `machine.I2C` | read, set from NTP | Tested |
| Battery voltage | ADC G6 (divider ÷2) | `machine.ADC` | voltage + rough % | Tested (reads ~4.1 V) |
| Wi-Fi (2.4 GHz) | on-chip | `network.WLAN` | scan, connect | Tested |
| Bluetooth 5 LE | on-chip | `bluetooth.BLE` | 3 s scan | Tested (25 devices) |
| NTP + US Eastern time with DST | Wi-Fi | `ntptime`, `eastern()` | sets system clock and RTC | Tested |
| IR transmitter | G4, 38 kHz carrier | `esp32.RMT(..., tx_carrier=...)` | NEC burst | Runs without error; output not verified |
| Port A (Grove I2C) | G13 (SDA) / G15 (SCL) | `machine.I2C` | bus scan | Tested (nothing attached) |
| microSD | SPI: CS G11, MOSI G12, SCK G14, MISO G39 | `machine.SDCard(slot=2, ...)` | mount + size | No card inserted, so mount fails (error 16) |
| Chip temperature | on-chip | `esp32.mcu_temperature()` | system info | Tested |
| Power hold | G46 | `machine.Pin` | `boot.py` | Required, see below |
| Microphone, SPM1423 (PDM) | CLK G40, DAT G41 (+ dummy I2S WS on G18) | `machine.I2S` bit-stream capture + viper decimator | level meter; dashboard mic card | Tested with the buzzer as a sound source (tone clearly detected); not yet tried with voice |
| USB | native USB D- G19 / D+ G20 | serial REPL | — | Used for programming |

## Things to know

- **Set G38 high before using the RGB LED.** The Stamp-S3A core has a separate power switch for the LED on G38 (per M5's docs). Without it the LED stays dark. [boot.py](boot.py) and the demo both set it.
- **How the mic works.** MicroPython's `machine.I2S` has no PDM mode, so the I2S peripheral generates the 2.048 MHz clock on G40 and captures the raw 1-bit stream from G41. A viper (native) routine then counts bits in 64-bit blocks (32 kHz), filters and decimates to 8 kHz signed samples. That is about 1.3 ms of CPU per 20 ms of audio. G18 is used as a dummy I2S word-select output (it is not broken out on the Capsule).
- **USB serial is slow on this board.** Output tops out near 12 KB/s whatever the write size, so 16-bit audio does not fit. The dashboard streamer therefore sends the audio as 4-bit IMA-ADPCM at 8 kHz (about 6 KB/s), decoded in the page. It is telephone-grade audio. 16 kHz or 16-bit would need Wi-Fi or a faster link.
- **Keep G46 high.** The Capsule's power latch is released when G46 floats or goes low. After the first flash the board dropped off USB until it was replugged. [boot.py](boot.py) sets G46 high at every boot so this doesn't happen again.
- **BMI270 needs a config file.** The chip outputs all zeros until an 8 KB blob is uploaded. [bmi270_config.bin](bmi270_config.bin) is Bosch's `bmi270_config_file` from their BSD-3-Clause SensorAPI, and the demo loads it automatically.
- **Clock.** The system clock holds UTC and resets on power loss, but the BM8563 RTC keeps time on the battery. The demo reads the RTC first, then re-syncs it over NTP when Wi-Fi is available. Use `eastern()` for local time (US DST rule is hard-coded).
- **Flash reads are slow on this board.** Backing up 8 MB took about 12 minutes (the NanoC6 took seconds).
- **One program on the serial port at a time.**

## Files

| File | Purpose |
|---|---|
| `capsule_demo.py` | The demo. Loops through every capability above. |
| `boot.py` | Sets G46 (HOLD) high on boot. Copied to the board. |
| `bmi270_config.bin` | IMU firmware blob (Bosch, BSD-3). Copied to the board. |
| `wifi.json` | `{"ssid": "...", "password": "..."}` for NTP. Copied to the board. Keep it out of version control. |
| `factory_backup.bin` | Full 8 MB dump of M5's original firmware. |
| `capsule_v1.1_pinmap.jpg` | Official pin sticker from M5Stack. |

## Usage

```sh
# One-time: put support files on the board
mpremote connect auto fs cp boot.py :boot.py
mpremote connect auto fs cp bmi270_config.bin :bmi270_config.bin
mpremote connect auto fs cp wifi.json :wifi.json

# Run the demo (button: short press = next demo, hold ~1 s = quit)
mpremote connect auto run capsule_demo.py

# Run on every boot
mpremote connect auto fs cp capsule_demo.py :main.py + reset

# REPL
mpremote connect auto repl
```

In VS Code, **Ctrl+B** opens the Run / REPL menu.

## Reflashing

```sh
# MicroPython
esptool.py --chip esp32s3 --port /dev/cu.usbmodem2101 erase_flash
esptool.py --chip esp32s3 --port /dev/cu.usbmodem2101 write_flash 0x0 ESP32_GENERIC_S3-20260824-v1.29.0.bin

# Restore M5 factory firmware (slow, ~12 min)
esptool.py --chip esp32s3 --port /dev/cu.usbmodem2101 write_flash 0x0 factory_backup.bin
```

After flashing, the board may drop off USB; unplug and replug it (press the wake button first if needed).
