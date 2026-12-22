# M5 boards — MicroPython + live dashboards

| Folder | Board | Contents |
|---|---|---|
| [nano/](nano/) | M5Stack NanoC6 (ESP32-C6) | demo, README, pinout, dashboard |
| [capsule_1.1/](capsule_1.1/) | M5Stack Capsule v1.1 (ESP32-S3) | demo, README, pinout, dashboard |
| [atoms3r_cam/](atoms3r_cam/) | M5Stack AtomS3R-CAM (ESP32-S3, GC0308 camera) | demo, README, pinout, dashboard |
| [din_meter/](din_meter/) | M5Stack Din Meter v1.1 (ESP32-S3, encoder, RTC, LCD) | demo, README, pin sticker, dashboard |
| [sticks3/](sticks3/) | M5Stack StickS3 (ESP32-S3, LCD, PMIC, speaker, IR) | demo, README, pinout, dashboard |
| [atom_matrix/](atom_matrix/) | M5 Atom Matrix (ESP32-PICO-D4, 5×5 RGB LEDs, MPU6886 IMU, button, IR) | demo, README, pinout, dashboard |
| [xiao_114_display/](xiao_114_display/) | Seeed XIAO ESP32-S3 Plus with 1.14-inch IPS display (135x240 screen, LSM6DS3 IMU, PDM mic, 3 buttons, battery) | demo, README, board overview, dashboard |
| [cytron_mini/](cytron_mini/) | Cytron Maker Pi Pico Mini W (RP2040 Pico W, Wi-Fi + BLE, 6 GPIO LEDs, WS2812 RGB LED, piezo buzzer, user button, LiPo charging, 3 Qwiic/STEMMA QT Maker Ports) | demo, README, pinout, dashboard |
| [speaker/](speaker/) | StickS3 as a BLE-MIDI speaker: 4-voice synth streamed as I2S (Grove port + one header pin) to an amplifier powered from the Grove 5 V | MicroPython program, README |
| [piano/](piano/) | Grand piano web page (PyScript) that plays the BLE-MIDI notes from the dashboards' keyboards | single page |

## Live dashboard

Open `index.html` in **Chrome or Edge**, pick a board, press **Connect**, and choose the board's serial port.

- Live IMU / gyro / battery graphs (Capsule), button / LED / temperature graphs (NanoC6).
- State of every GPIO, with edge highlighting. Click a pin to graph it; header pins can be driven or pulled.
- AtomS3R-CAM only: live camera view (JPEG over USB serial), IMU, IR LED, and the camera pins.
- Capsule only: aircraft-style attitude display with a relative yaw heading, and a microphone card with live waveform, spectrum, level meter, recording and WAV download.
- BLE-MIDI keyboard (all dashboards): a piano keyboard at the bottom; the board advertises as a BLE-MIDI device and sends Note On/Off. `piano/index.html` receives them (Web Bluetooth or Web MIDI) and plays it as a sampled grand piano or one of 14 other instruments.
- XIAO ESP32-S3 Plus only: every pin's state and history, a live analog-input plot and battery plot, user LED control, and PWM output on any free pin. It has no IMU or screen.
- Cytron Maker Pi Pico Mini W only: every GPIO's state and history (GP0-GP5 light the board's status LEDs), A0 / A1 analog plot, RGB LED colour, buzzer pitch, PWM on any free pin, and an I2C scan of the three Maker Ports. It has no IMU, screen or battery readout.
- Atom Matrix only: a 5×5 LED painter (colour, brightness, presets, tilt "bubble"), button state, IR LED burst. It has no battery and no screen.
- StickS3 only: battery/power-source readout, button states, and controls for the LCD colour, backlight, beep, IR LED, Grove 5 V and charging.
- Din Meter only: rotary encoder dial and position plot, real-time clock readout with set-from-computer, battery voltage, and LCD colour / backlight / buzzer controls.
- Every dashboard has a Wi-Fi card: pick a network, join, see the IP address, and ping google.com.
- Controls for the RGB LED, buzzer, blue LED and IR. "Save CSV" exports the last 2 minutes.

How it works: on connect the page stops whatever is running on the board, uploads a small streaming program over the REPL (nothing is written to flash), and plots the JSON lines it prints. Press **Disconnect** (or reset the board) to go back to normal; `main.py` on the Capsule starts again on the next reset.

If `file://` doesn't work for you, serve the folder instead: `python3 -m http.server 8000` in this directory, then open `http://localhost:8000/`.

Only one program can use a board's serial port at a time, so close mpremote / the VS Code REPL before connecting.
