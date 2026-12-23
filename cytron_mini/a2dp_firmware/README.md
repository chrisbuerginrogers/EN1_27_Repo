# MicroPython with Bluetooth Classic (A2DP source) for the Pico W

Stock MicroPython only exposes Bluetooth **LE**. Bluetooth speakers and headphones listen over Bluetooth **Classic** (the A2DP profile), so a MicroPython program cannot talk to one without a firmware change. This folder is that change: a new `a2dp` module that lets the Pico W find a speaker, pair with it and stream audio to it.

`RPI_PICO_W-a2dp.uf2` is the ready-built firmware (MicroPython master of 2026-12-23 plus these patches, Raspberry Pi Pico W). To install it, hold BOOTSEL while plugging in USB (or `mpremote bootloader`) and copy the file onto the `RPI-RP2` drive. To go back to stock, flash the normal UF2 from micropython.org.

## What was changed

| Patch | What |
|---|---|
| `micropython-a2dp.patch` | New `extmod/btstack/modbtclassic.c` (the `a2dp` module); BTstack Classic switched on by a build flag; the hook that initialises it before the controller starts; the rp2 CMake / Makefile switch `MICROPY_BTSTACK_CLASSIC=1`; room for two simultaneous links (a BLE-MIDI keyboard and the speaker); an HCI trace printer that works over USB (off by default) |
| `btstack-sync-transport.patch` | A fix inside BTstack: with Classic on, the Pico's CYW43 transport stalled at start-up because two commands (set local name, set EIR data) never released the packet buffer. The stack timed out with `ETIMEDOUT` before this fix |

Base commits: MicroPython `2a26d8e3d7`, BTstack `77e752abd`. The BLE side is unchanged; `bluetooth.BLE()` behaves exactly as before.

## Build it yourself

```
git clone https://github.com/micropython/micropython && cd micropython
git checkout 2a26d8e3d7 && git apply /path/to/micropython-a2dp.patch
make -C mpy-cross && make -C ports/rp2 BOARD=RPI_PICO_W submodules
git -C lib/btstack apply /path/to/btstack-sync-transport.patch
make -C ports/rp2 BOARD=RPI_PICO_W MICROPY_BTSTACK_CLASSIC=1
```

Needs the Arm GNU toolchain (arm-none-eabi-gcc with newlib), cmake and ninja. The result is `ports/rp2/build-RPI_PICO_W/firmware.uf2`. It uses about 29 KB more RAM and 48 KB more flash than stock.

## The `a2dp` module

```python
import bluetooth, a2dp
bluetooth.BLE().active(True)               # starts the shared Bluetooth stack, Classic included

def cb(event, data):
    if event == a2dp.SCAN_RESULT:          # data = (addr, class_of_device, rssi, name)
        ...
a2dp.irq(cb)
a2dp.scan(6400)                            # inquiry, ms; ends with a2dp.SCAN_DONE
a2dp.connect(addr)                         # 6-byte address from a scan result; events CONNECTED, STREAMING, SUSPENDED, DISCONNECTED
a2dp.write(pcm)                            # mono int16 little-endian at 44100 Hz; returns bytes accepted
a2dp.space(); a2dp.level()                 # free / queued bytes (16 KB ring)
a2dp.tone(440)                             # built-in test tone, 0 = off
a2dp.start(); a2dp.stop(); a2dp.disconnect(); a2dp.status()
```

Audio is encoded to SBC on the board (mono only: every speaker must accept mono, and it halves the encoder's CPU use). The encoder is paced by the clock; if Python has not queued audio in time it sends silence and counts an underrun (`status()[3]`).

## Limits

- Source only (the board sends audio; it cannot be a speaker). No AVRCP, so no volume or play buttons from the speaker.
- Link keys are kept in RAM only: after a reset the speaker must be in pairing mode again.
- Do not call `bluetooth.BLE().active(False)` and then `True` again before using `a2dp`; the Classic side is set up once per boot. Reset the board instead.
- Latency is roughly 150 - 300 ms (SBC packets plus the speaker's own buffer). It cannot be removed from the board's side.

## Test status

Tested on a Pico W, 2026-12-23: the firmware boots, `import a2dp` works, the stack starts with Classic enabled, **a Classic inquiry finds nearby devices** (found a MacBook, with its name and signal strength), BLE-MIDI still advertises alongside, and the dashboard's scan command returns results. **Not tested: pairing with, or streaming audio to, a real speaker**, because none was in reach. The connection, SBC encoding and A2DP media path are written from BTstack's own `a2dp_source_demo` but have not yet been heard.
