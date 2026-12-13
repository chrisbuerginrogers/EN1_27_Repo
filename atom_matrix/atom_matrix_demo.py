# M5Stack Atom Matrix showcase for MicroPython.
#
# Board:  ESP32-PICO-D4 (4 MB flash, no PSRAM), 5x5 WS2812 LED matrix (G27), MPU6886 IMU (I2C SDA G25 / SCL G21),
#         one button under the matrix (G39), IR LED (G12), Grove port (G26 / G32), 4 header pins, FTDI USB serial.
#
# Run:    mpremote run atom_matrix_demo.py        (or copy as main.py to run on every boot)
# Press the button to go to the next demo.  Ctrl-C to quit.
# Optional wifi.json {"ssid": "...", "password": "..."} enables the Wi-Fi join (copy it to the board).

import time, sys, gc, json, struct, math
import esp32, neopixel
from machine import Pin, I2C, PWM, freq

np = neopixel.NeoPixel(Pin(27), 25)
btn = Pin(39, Pin.IN)
i2c = I2C(0, scl=Pin(21), sda=Pin(25), freq=100000)
BRI = 0.15                      # full-brightness WS2812s are painfully bright

def show(f):
    """f(x, y) -> (r, g, b) or None for each pixel; applies the brightness."""
    for i in range(25):
        c = f(i % 5, i // 5) or (0, 0, 0)
        np[i] = (int(c[0] * BRI), int(c[1] * BRI), int(c[2] * BRI))
    np.write()

def hsv(h, s=1, v=1):
    h = h % 360; i = int(h // 60); f = h / 60 - i
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    r, g, b = [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]
    return int(r * 255), int(g * 255), int(b * 255)

def pressed(): return btn.value() == 0
def skip():
    if pressed():
        while pressed(): time.sleep_ms(10)
        return True
    return False

def banner(t):
    print("\n" + "=" * 8, t, "=" * 8)
    show(lambda x, y: None)

# ---------------------------------------------------------------- demos
def system_info():
    banner("System")
    import os
    print(sys.implementation._machine, "MicroPython %d.%d.%d" % sys.implementation.version[:3])
    print("CPU %d MHz" % (freq() // 1000000))
    print("chip temp %.1f C" % ((esp32.raw_temperature() - 32) / 1.8))
    gc.collect(); print("heap free %d KB" % (gc.mem_free() // 1024))
    s = os.statvfs("/"); print("flash fs %d KB free" % (s[0] * s[3] // 1024))
    print("I2C internal:", [hex(a) for a in i2c.scan()], "(0x68 = MPU6886)")
    show(lambda x, y: (0, 255, 0) if (x, y) == (2, 2) else None)
    time.sleep(2)

def rainbow():
    banner("Rainbow (button = next)")
    t = 0
    while not skip():
        show(lambda x, y: hsv(t + (x + y) * 36)); t += 8; time.sleep_ms(40)

def tilt_bubble():
    banner("Level bubble: tilt the board (button = next)")
    i2c.writeto_mem(0x68, 0x6B, b"\x80"); time.sleep_ms(100); i2c.writeto_mem(0x68, 0x6B, b"\x01"); time.sleep_ms(10)
    i2c.writeto_mem(0x68, 0x1C, b"\x10"); i2c.writeto_mem(0x68, 0x1B, b"\x18")
    time.sleep_ms(100)
    while not skip():
        d = struct.unpack(">hhhhhhh", i2c.readfrom_mem(0x68, 0x3B, 14))
        ax, ay, az = d[0] / 4096, -d[1] / 4096, -d[2] / 4096
        gx, gy, gz = d[4] / 16.4, -d[5] / 16.4, -d[6] / 16.4
        bx = max(0, min(4, round(2 - ax * 5))); by = max(0, min(4, round(2 + ay * 5)))
        show(lambda x, y: (255, 80, 0) if (x, y) == (bx, by) else ((0, 40, 0) if (x, y) == (2, 2) else None))
        print("acc %+.2f %+.2f %+.2f g  gyro %+6.1f %+6.1f %+6.1f dps  imu %.1f C" % (ax, ay, az, gx, gy, gz, d[3] / 326.8 + 25))
        time.sleep_ms(100)

def button_demo():
    banner("Button: hold it down to light the matrix (hold 1.5 s = next)")
    t0 = None
    while True:
        if pressed():
            t0 = t0 or time.ticks_ms()
            show(lambda x, y: (255, 255, 255))
            if time.ticks_diff(time.ticks_ms(), t0) > 1500:
                while pressed(): time.sleep_ms(10)
                return
        else:
            t0 = None; show(lambda x, y: (0, 0, 60) if (x, y) == (2, 2) else None)
        time.sleep_ms(20)

def ir_demo():
    banner("IR LED: 38 kHz bursts on G12 (point a phone camera at it)")
    show(lambda x, y: (255, 0, 0) if y == 0 else None)
    for _ in range(5):
        p = PWM(Pin(12), freq=38000, duty=512); time.sleep_ms(300); p.deinit(); Pin(12, Pin.OUT, value=0); time.sleep_ms(300)
        print("burst")
        if skip(): return

def gpio_demo():
    banner("Header pins G19 G22 G23 G33 and Grove G26 G32 (inputs with pull-up; ground one to see it)")
    pins = [Pin(n, Pin.IN, Pin.PULL_UP) for n in (19, 22, 23, 33, 26, 32)]
    while not skip():
        show(lambda x, y: (255, 0, 0) if y < 2 and x < 3 and pins[y * 3 + x].value() == 0 else ((0, 0, 40) if y < 2 and x < 3 else None))
        time.sleep_ms(50)

def wifi_demo():
    banner("Wi-Fi + NTP (needs wifi.json)")
    import network
    try:
        cfg = json.load(open("wifi.json"))
    except Exception:
        print("no wifi.json on the board, skipping"); time.sleep(1); return
    sta = network.WLAN(network.STA_IF); sta.active(True); sta.connect(cfg["ssid"], cfg["password"])
    t = time.ticks_ms()
    while not sta.isconnected() and time.ticks_diff(time.ticks_ms(), t) < 15000:
        show(lambda x, y: (0, 0, 255) if (x + y + time.ticks_ms() // 200) % 5 == 0 else None); time.sleep_ms(100)
    if not sta.isconnected(): print("could not join"); show(lambda x, y: (255, 0, 0)); time.sleep(1); return
    print("IP", sta.ifconfig()[0], "RSSI", sta.status("rssi"))
    show(lambda x, y: (0, 255, 0))
    try:
        import ntptime; ntptime.settime(); print("UTC", time.localtime())
    except Exception as e: print("ntp failed:", e)
    time.sleep(2); sta.active(False)

def ble_demo():
    banner("BLE scan (3 s)")
    try:
        import bluetooth
        ble = bluetooth.BLE(); ble.active(True); seen = set()
        def irq(ev, d):
            if ev == 5: seen.add(bytes(d[1]))
        ble.irq(irq); ble.gap_scan(3000, 30000, 30000)
        time.sleep(3.5); print("devices seen:", len(seen)); ble.active(False)
    except Exception as e:
        print("BLE:", e)

DEMOS = [system_info, rainbow, tilt_bubble, button_demo, ir_demo, gpio_demo, wifi_demo, ble_demo]
try:
    for d in DEMOS: d()
    print("\nAll done.")
except KeyboardInterrupt:
    print("\nStopped.")
finally:
    show(lambda x, y: None)
