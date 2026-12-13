# M5Stack NanoC6 (ESP32-C6) MicroPython showcase
# Run:  mpremote connect /dev/cu.usbmodem2101 run nanoc6_demo.py
# Button (GPIO9) cycles through demos; hold it ~1 s to quit.
#
# NanoC6 pins: WS2812 RGB = GPIO20 (power-enable GPIO19), blue LED = GPIO7 (active high),
#              button = GPIO9, IR TX = GPIO3, Grove I2C = SDA GPIO2 / SCL GPIO1.

import time, math, gc, machine, network, esp32
from machine import Pin, PWM, I2C
from neopixel import NeoPixel

# ---------- hardware ----------
Pin(19, Pin.OUT, value=1)                 # power the RGB LED
rgb = NeoPixel(Pin(20), 1)
blue = PWM(Pin(7), freq=1000, duty_u16=0)   # active high: 0 = off
btn = Pin(9, Pin.IN, Pin.PULL_UP)

def color(r, g, b, level=0.3):
    rgb[0] = (int(r * level), int(g * level), int(b * level)); rgb.write()

def wheel(p):                              # 0..255 -> rainbow
    p &= 255
    if p < 85:  return (255 - p * 3, p * 3, 0)
    if p < 170: p -= 85; return (0, 255 - p * 3, p * 3)
    p -= 170;   return (p * 3, 0, 255 - p * 3)

def pressed(): return btn.value() == 0

def wait_release():
    while pressed(): time.sleep_ms(10)

def banner(t):
    print("\n=== %s ===" % t)

# ---------- demos ----------
def info():
    banner("System info")
    import sys, os
    print("MicroPython :", sys.version)
    print("Board       :", os.uname().machine)
    print("CPU freq    : %d MHz" % (machine.freq() // 1_000_000))
    print("Unique ID   :", machine.unique_id().hex())
    gc.collect()
    print("Heap        : %d free / %d used bytes" % (gc.mem_free(), gc.mem_alloc()))
    fs = os.statvfs("/")
    print("Flash FS    : %d KB free" % (fs[0] * fs[3] // 1024))
    try: print("Chip temp   : %s C" % esp32.mcu_temperature())
    except Exception as e: print("Chip temp   : n/a", e)
    color(255, 255, 255); time.sleep(1.5)

def _nth_sunday(year, month, n):          # day-of-month of the nth Sunday
    wd = time.gmtime(time.mktime((year, month, 1, 0, 0, 0, 0, 0)))[6]   # Mon=0..Sun=6
    return 1 + (6 - wd) % 7 + 7 * (n - 1)

def eastern(utc=None):
    """US Eastern local time tuple + abbreviation, with DST (2nd Sun Mar 2am -> 1st Sun Nov 2am)."""
    utc = time.time() if utc is None else utc
    y = time.gmtime(utc)[0]
    start = time.mktime((y, 3, _nth_sunday(y, 3, 2), 7, 0, 0, 0, 0))    # 02:00 EST = 07:00 UTC
    end   = time.mktime((y, 11, _nth_sunday(y, 11, 1), 6, 0, 0, 0, 0))  # 02:00 EDT = 06:00 UTC
    dst = start <= utc < end
    return time.gmtime(utc - (4 if dst else 5) * 3600), ("EDT" if dst else "EST")

def ntp_sync():
    banner("Set clock over Wi-Fi (NTP)")
    color(255, 160, 0)
    # Credentials live on the board in wifi.json: {"ssid": "...", "password": "..."}
    # (kept out of this file so they never get committed/shared)
    try:
        import json
        cfg = json.load(open("wifi.json"))
    except Exception:
        print('No wifi.json on board. Create it with:\n'
              '  mpremote fs cp wifi.json :wifi.json   (contents: {"ssid": "...", "password": "..."})')
        return
    sta = network.WLAN(network.STA_IF); sta.active(True)
    sta.connect(cfg["ssid"], cfg["password"])
    t0 = time.ticks_ms()
    while not sta.isconnected() and time.ticks_diff(time.ticks_ms(), t0) < 15000:
        time.sleep_ms(200)
    if not sta.isconnected():
        print("Wi-Fi connect failed"); sta.active(False); return
    print("Connected, IP", sta.ifconfig()[0])
    import ntptime
    ntptime.timeout = 5
    for host in ("time.google.com", "pool.ntp.org", "time.cloudflare.com", "time.apple.com"):
        try:
            ntptime.host = host
            ntptime.settime()                   # sets RTC to UTC
            print("Clock set via %s (UTC): %04d-%02d-%02d %02d:%02d:%02d" % ((host,) + time.localtime()[:6]))
            lt, tz = eastern()
            print("Local time: %04d-%02d-%02d %02d:%02d:%02d %s" % (lt[:6] + (tz,)))
            break
        except Exception as e:
            print("NTP %s failed: %s" % (host, e))
    sta.active(False)

def rainbow(seconds=6):
    banner("RGB rainbow + breathing blue LED")
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < seconds * 1000 and not pressed():
        t = time.ticks_ms()
        color(*wheel(t // 8), 0.4)
        breath = (math.sin(t / 300) + 1) / 2          # 0..1
        blue.duty_u16(int(breath * 65535))
        time.sleep_ms(15)
    blue.duty_u16(0)

def wifi_scan():
    banner("Wi-Fi 6 scan")
    color(0, 0, 255)
    sta = network.WLAN(network.STA_IF); sta.active(True)
    try:
        nets = sorted(sta.scan(), key=lambda n: -n[3])
        for ssid, bssid, ch, rssi, auth, hidden in nets[:8]:
            bar = "#" * max(0, (rssi + 100) // 5)
            print("%-24s ch%-2d %4d dBm %s" % (ssid.decode() or "<hidden>", ch, rssi, bar))
        print("%d networks found" % len(nets))
    except Exception as e:
        print("scan failed:", e)
    sta.active(False)

def ble_scan():
    banner("Bluetooth LE scan (3 s)")
    color(128, 0, 255)
    try:
        import bluetooth
        found = {}
        def irq(event, data):
            if event == 5:                              # _IRQ_SCAN_RESULT
                addr_type, addr, adv_type, rssi, adv = data
                found[bytes(addr).hex(':')] = rssi
        ble = bluetooth.BLE(); ble.active(True); ble.irq(irq)
        ble.gap_scan(3000, 30000, 30000)
        time.sleep(3.3)
        for a, r in sorted(found.items(), key=lambda x: -x[1])[:8]:
            print(a, r, "dBm")
        print("%d devices found" % len(found))
        ble.active(False)
    except Exception as e:
        print("BLE not available in this build:", e)

def i2c_scan():
    banner("Grove I2C scan (SDA=2, SCL=1)")
    color(0, 255, 255)
    try:
        i2c = I2C(0, sda=Pin(2), scl=Pin(1), freq=400_000)
        devs = i2c.scan()
        print("devices:", [hex(d) for d in devs] if devs else "none (plug in a Grove sensor!)")
    except Exception as e:
        print("I2C error:", e)

def ir_blast():
    banner("IR transmitter (NEC-style burst on GPIO3)")
    color(255, 0, 0)
    try:
        r = esp32.RMT(0, pin=Pin(3), clock_div=80, idle_level=False,
                      tx_carrier=(38000, 33, 1))
        def nec(addr, cmd):
            d = [9000, 4500]
            for byte in (addr, addr ^ 255, cmd, cmd ^ 255):
                for i in range(8):
                    d += [560, 1690 if (byte >> i) & 1 else 560]
            d += [560]
            return d
        r.write_pulses(nec(0x00, 0x45), 1)              # "power" on many remotes
        print("sent NEC addr=0x00 cmd=0x45 (point a phone camera at the IR LED)")
    except Exception as e:
        print("RMT/IR not available:", e)

def touch_pad():
    banner("Button: press to change the colour (10 s)")
    t0 = time.ticks_ms(); n = 0
    while time.ticks_diff(time.ticks_ms(), t0) < 10000:
        if pressed():
            n += 1; color(*wheel(n * 40), 0.5); print("press #%d" % n)
            wait_release()
        time.sleep_ms(10)

def deep_sleep_note():
    banner("Low power")
    print("Next: machine.deepsleep(ms) or wake on button via esp32.wake_on_ext1.")

# ---------- main loop ----------
DEMOS = [info, ntp_sync, rainbow, wifi_scan, ble_scan, i2c_scan, ir_blast, touch_pad, deep_sleep_note]

print("NanoC6 demo starting — hold the button 1 s to exit.")
try:
    while True:
        for d in DEMOS:
            d()
            gc.collect()
            # pause between demos; long-press exits, short press skips ahead
            t0 = time.ticks_ms()
            while time.ticks_diff(time.ticks_ms(), t0) < 1500:
                if pressed():
                    p0 = time.ticks_ms()
                    while pressed():
                        if time.ticks_diff(time.ticks_ms(), p0) > 1000:
                            raise KeyboardInterrupt
                    break
                time.sleep_ms(20)
except KeyboardInterrupt:
    pass
finally:
    color(0, 0, 0); blue.duty_u16(0)
    print("bye")
