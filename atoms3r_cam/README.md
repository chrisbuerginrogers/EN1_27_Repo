# M5Stack AtomS3R-CAM + MicroPython

ESP32-S3-PICO-1-N8R8 (8 MB flash, 8 MB octal PSRAM) with a GC0308 camera, BMI270 + BMM150 IMU, IR LED, a button and a Grove port.

![pin map](atoms3r_cam_pinmap.jpg)

## Setup

| Item | Detail |
|---|---|
| Download mode | Hold the reset button about 2 s until the green LED lights, release. A `/dev/cu.usbmodem*` port appears. |
| Factory firmware | UVC webcam + Wi-Fi stream. Backed up to `factory_backup.bin` (8 MB, git-ignored). Restore with `esptool.py --chip esp32s3 write_flash 0x0 factory_backup.bin`. |
| MicroPython | **Camera build `M5STACK_ATOM_S3R` from [cnadler86/micropython-camera-API](https://github.com/cnadler86/micropython-camera-API) v0.6.2** (MicroPython 1.27, PSRAM enabled, `camera` and `jpeg` modules). Stock MicroPython has neither a camera driver nor PSRAM support for this board. Flashed at `0x0` after `erase_flash`. |
| After flashing | Unplug and replug the board (it stays in download mode after a software reset). |
| Files on the board | `bmi270_config.bin` (IMU firmware blob), `wifi.json` (optional, holds your Wi-Fi password, git-ignored). |

## Capabilities

| Feature | Pins / address | Status | Notes |
|---|---|---|---|
| Camera GC0308, 0.3 MP, 57.6° FOV | XCLK G21, SDA G12, SCL G9, VSYNC G10, HREF G14, PCLK G40, D0-D7 = G3 G42 G46 G48 G4 G17 G11 G13, RESET G15, **power G18 LOW = on** | works | RGB565 QVGA at 20 fps. The GC0308 has no JPEG engine, so the ESP32 encodes (about 80 ms for 320x240). |
| JPEG encode | `jpeg.Encoder` | works | 320x240 frames are about 3 KB. |
| Wi-Fi MJPEG stream | port 80 | works | About 15 fps to a browser. See `mjpeg_server()` in the demo. |
| IMU BMI270 (accel + gyro) | I2C SDA G45, SCL G0, 0x68 | works | Needs Bosch's 8 KB config blob loaded after every power-up (`bmi270_config.bin`). |
| Magnetometer BMM150 | behind the BMI270 aux bus | not used | Needs the BMI270 sensor hub set up. |
| IR LED | G47 | works | 38 kHz PWM bursts. Invisible to the eye, visible in a phone camera. |
| Button | G41 | works | Active low, internal pull-up. |
| Status LED | G18 low powers the camera and the power LED | works | The green LED is only used for download mode. |
| Grove port | G1 (white), G2 (yellow), 5 V, GND | free | Any I2C/UART/GPIO device. |
| Bottom header | G5 G6 G7 G8 G38 G39, 5 V, 3V3, GND | free | G5-G8 also have ADC/touch. |
| Wi-Fi 2.4 GHz, BLE 5 | | works | Scan and join tested. |
| Chip temperature | `esp32.mcu_temperature()` | works | |
| USB | native USB, `303a:4001` once MicroPython runs | works | The serial link carries only about 10 KB/s, which limits camera frames to a few per second in the dashboard. |

## Files

| File | What |
|---|---|
| `atoms3r_cam_demo.py` | Showcase: system info, ASCII camera preview, JPEG capture, IMU tilt, IR bursts, button, Wi-Fi scan, MJPEG server. Button skips a section. |
| `dashboard.html` | Live Chrome dashboard (Web Serial): camera view, IMU plots, 27 GPIO states, aircraft attitude display. Open it through `../index.html`, or `?demo=1` for synthetic data. |
| `atoms3r_cam_pinmap.jpg` | M5Stack pin map. |
| `bmi270_config.bin` | Bosch BMI270 config blob (BSD-3). |

Run the demo with `mpremote run atoms3r_cam_demo.py` or `Ctrl+B` in VS Code.
