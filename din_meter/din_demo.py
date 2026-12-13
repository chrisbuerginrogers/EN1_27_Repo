# M5Stack Din Meter v1.1 (Stamp-S3A) showcase for MicroPython.
#
# Board:  ESP32-S3FN8 (8 MB flash, no PSRAM), 1.14" ST7789 LCD, rotary encoder with push button,
#         BM8563 RTC, buzzer, battery input (G10 through a divider), Port A / Port B (HY2.0-4P), 6-36 V input.
#
# Needs dinlcd.py (and boot.py, which holds the power latch G46 high) on the board:
#         mpremote fs cp dinlcd.py :   &&   mpremote fs cp boot.py :
# Run:    mpremote run din_demo.py        (or Ctrl+B > "Run on ESP")
# Copy as main.py to run on every boot.  Press the encoder knob (G42) to skip to the next demo.
# Optional wifi.json {"ssid": "...", "password": "..."} lets the demo join Wi-Fi and set the RTC from NTP.

import time, sys, gc, json, math, machine, esp32
from machine import Pin, I2C, PWM, ADC
from dinlcd import Display, WHITE, BLACK

RED, GREEN, BLUE, YELLOW, CYAN = 0xF800, 0x07E0, 0x001F, 0xFFE0, 0x07FF
hold = Pin(46, Pin.OUT, value=1)                 # HOLD: keeps the board powered on battery
knob = Pin(42, Pin.IN, Pin.PULL_UP)              # encoder push button (also the wake button)
disp = Display()
rtc_i2c = I2C(0, sda=Pin(11), scl=Pin(12), freq=100000)
y_line = 0

def pressed(): return knob.value() == 0

def screen(title, color=CYAN):
    global y_line
    disp.fill(BLACK); disp.draw_text(4, 4, title, color, BLACK, scale=2); y_line = 28

def say(text, color=WHITE, scale=1):
    global y_line
    print(text); disp.draw_text(4, y_line, text, color, BLACK, scale=scale); y_line += 8 * scale + 3

def banner(t):
    print("\n" + "=" * 8, t, "=" * 8); screen(t)
    while pressed(): time.sleep_ms(20)

# ---------- rotary encoder (quadrature on G40 / G41, decoded in an interrupt) ----------
class Encoder:
    _T = (0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0)
    def __init__(self, a=41, b=40):
        self.a = Pin(a, Pin.IN, Pin.PULL_UP); self.b = Pin(b, Pin.IN, Pin.PULL_UP)
        self.count = 0; self.last = self.a.value() << 1 | self.b.value()
        self.a.irq(self._isr, Pin.IRQ_FALLING | Pin.IRQ_RISING); self.b.irq(self._isr, Pin.IRQ_FALLING | Pin.IRQ_RISING)
    def _isr(self, _):
        n = self.a.value() << 1 | self.b.value()
        self.count += self._T[self.last << 2 | n]; self.last = n
enc = Encoder()

# ---------- US Eastern time (DST: 2nd Sun Mar 2am -> 1st Sun Nov 2am) ----------
def _nth_sunday(year, month, n):
    wd = time.gmtime(time.mktime((year, month, 1, 0, 0, 0, 0, 0)))[6]
    return 1 + (6 - wd) % 7 + 7 * (n - 1)
def eastern(utc=None):
    utc = time.time() if utc is None else utc
    y = time.gmtime(utc)[0]
    start = time.mktime((y, 3, _nth_sunday(y, 3, 2), 7, 0, 0, 0, 0)); end = time.mktime((y, 11, _nth_sunday(y, 11, 1), 6, 0, 0, 0, 0))
    dst = start <= utc < end
    return time.gmtime(utc - (4 if dst else 5) * 3600), ("EDT" if dst else "EST")

# ---------- BM8563 RTC (keeps time on the battery) ----------
def _bcd(n): return (n // 10) << 4 | n % 10
def _dec(b): return (b >> 4) * 10 + (b & 15)
def rtc_write(t):                               # t = gmtime tuple (UTC)
    rtc_i2c.writeto_mem(0x51, 0x02, bytes([_bcd(t[5]), _bcd(t[4]), _bcd(t[3]), _bcd(t[2]), _bcd((t[6] + 1) % 7), _bcd(t[1]), _bcd(t[0] - 2000)]))
def rtc_read():
    d = rtc_i2c.readfrom_mem(0x51, 0x02, 7)
    return not (d[0] & 0x80), (2000 + _dec(d[6]), _dec(d[5] & 0x1F), _dec(d[3] & 0x3F), _dec(d[2] & 0x3F), _dec(d[1] & 0x7F), _dec(d[0] & 0x7F))

# ---------- battery: G10 sees half of VBAT ----------
adc = ADC(Pin(10), atten=ADC.ATTN_11DB)
def vbat():
    return sum(adc.read_uv() for _ in range(16)) / 16 * 2 / 1e6

# ---------------------------------------------------------------- demos
def system_info():
    banner("System")
    say(sys.implementation._machine[:38]); say("MicroPython %d.%d.%d" % sys.implementation.version[:3])
    say("CPU %d MHz   chip %.1f C" % (machine.freq() // 1000000, esp32.mcu_temperature()))
    gc.collect(); say("heap free %d KB" % (gc.mem_free() // 1024))
    say("RTC bus: " + " ".join(hex(a) for a in rtc_i2c.scan()) + "  (0x51 = BM8563)")
    time.sleep(4)

def lcd_colors():
    banner("LCD: ST7789 240x135")
    for name, c in (("RED", RED), ("GREEN", GREEN), ("BLUE", BLUE), ("YELLOW", YELLOW), ("WHITE", WHITE)):
        disp.fill(c); disp.draw_text_centered(50, name, BLACK, c, scale=4); print(name)
        t0 = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), t0) < 600:
            if pressed(): return
    for p in (100, 40, 10, 100):
        disp.backlight(p); print("backlight", p, "%"); time.sleep_ms(400)

def battery_demo():
    banner("Battery (G10, divide by 2)")
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < 5000 and not pressed():
        v = vbat(); pct = max(0, min(100, int((v - 3.3) / (4.15 - 3.3) * 100)))
        print("VBAT %.2f V (%d%%)" % (v, pct))
        disp.draw_text(4, 40, "%.2f V " % v, WHITE, BLACK, scale=4); disp.draw_text(4, 90, "%3d %%  " % pct, GREEN, BLACK, scale=3)
        time.sleep_ms(400)

def encoder_demo():
    banner("Encoder: turn the knob (8 s)")
    enc.count = 0; t0 = time.ticks_ms(); last = None
    while time.ticks_diff(time.ticks_ms(), t0) < 8000:
        c = enc.count
        if c != last:
            last = c; print("count %d  (detents %.1f)" % (c, c / 4))
            disp.draw_text(4, 50, "%+5d  " % c, YELLOW, BLACK, scale=4)
        if pressed(): enc.count = 0
        time.sleep_ms(20)

def button_demo():
    banner("Knob button (G42, 5 s)")
    t0 = time.ticks_ms(); n = 0; was = False
    while time.ticks_diff(time.ticks_ms(), t0) < 5000:
        p = pressed()
        if p and not was: n += 1; print("press #%d" % n)
        was = p; disp.draw_text(4, 60, "presses: %d %s " % (n, "DOWN" if p else "up  "), GREEN if p else WHITE, BLACK, scale=2); time.sleep_ms(10)

def buzzer_demo():
    banner("Buzzer (G3)")
    for f in (262, 330, 392, 523):
        say("%d Hz" % f); b = PWM(Pin(3), freq=f, duty_u16=20000); time.sleep_ms(250); b.deinit(); Pin(3, Pin.OUT, value=0)

def rtc_demo():
    banner("BM8563 RTC")
    try:
        ok, t = rtc_read()
        say("RTC %s" % ("valid" if ok else "NOT SET (run the Wi-Fi demo)")); say("%04d-%02d-%02d %02d:%02d:%02d UTC" % t)
        if ok:
            lt, tz = eastern(time.mktime(t + (0, 0))); say("%02d:%02d:%02d %s" % (lt[3], lt[4], lt[5], tz), YELLOW, 2)
    except Exception as e:
        say("RTC error: %s" % e, RED)
    time.sleep(4)

def ports_scan():
    banner("Port A (G13/G15), Port B (G1/G2)")
    for name, sda, scl in (("A", 13, 15), ("B", 2, 1)):
        try: found = I2C(1, sda=Pin(sda), scl=Pin(scl), freq=100000).scan()
        except Exception as e: found = "error %s" % e
        say("Port %s: %s" % (name, " ".join(hex(a) for a in found) if isinstance(found, list) and found else (found or "none")))
    time.sleep(3)

def wifi_demo():
    banner("Wi-Fi scan, join, NTP -> RTC")
    import network
    sta = network.WLAN(network.STA_IF); sta.active(True)
    try:
        for ssid, bssid, ch, rssi, auth, hid in sorted(sta.scan(), key=lambda n: -n[3])[:4]:
            say("%-20s %4d" % ((ssid.decode() or "<hidden>")[:20], rssi))
    except Exception as e: say("scan failed: %s" % e, RED)
    try:
        cfg = json.load(open("wifi.json")); sta.connect(cfg["ssid"], cfg["password"]); t0 = time.ticks_ms()
        while not sta.isconnected() and time.ticks_diff(time.ticks_ms(), t0) < 12000: time.sleep_ms(200)
        if not sta.isconnected(): say("join failed", RED); return
        say("joined " + sta.ifconfig()[0], GREEN)
        import ntptime; ntptime.timeout = 5
        for host in ("time.google.com", "pool.ntp.org", "time.cloudflare.com"):
            try:
                ntptime.host = host; ntptime.settime(); rtc_write(time.gmtime())
                lt, tz = eastern(); say("RTC set: %02d:%02d %s" % (lt[3], lt[4], tz), GREEN); break
            except Exception as e: print("NTP", host, e)
    except OSError: say("(no wifi.json, skipping join)", YELLOW)
    time.sleep(2); sta.active(False)

def ble_demo():
    banner("Bluetooth LE scan (3 s)")
    import bluetooth
    ble = bluetooth.BLE(); ble.active(True); seen = set()
    ble.irq(lambda ev, data: seen.add(bytes(data[1])) if ev == 5 else None)
    ble.gap_scan(3000, 30000, 30000); time.sleep(3.2); ble.active(False)
    say("%d BLE devices seen" % len(seen), GREEN); time.sleep(2)

DEMOS = [system_info, lcd_colors, battery_demo, encoder_demo, button_demo, buzzer_demo, rtc_demo, ports_scan, wifi_demo, ble_demo]

def main():
    print("Din Meter demo: press the knob to skip a section")
    screen("Din Meter"); say("press the knob to skip"); time.sleep(3)   # idle window so Ctrl-C / the dashboard can get in
    for d in DEMOS:
        try: d()
        except Exception as e: print("demo failed:", d.__name__, e)
    screen("Done", GREEN); print("\nAll demos done.")

main()
