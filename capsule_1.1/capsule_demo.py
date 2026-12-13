# M5Stack Capsule v1.1 (Stamp-S3A, ESP32-S3, 8 MB flash) MicroPython showcase
# Run:  mpremote connect auto run capsule_demo.py
# Wake button (GPIO42): short press = skip to next demo, hold ~1 s = quit.
#
# Pins: RGB status LED G21 (needs G38 high) | buzzer G2 | IR TX G4 | wake button G42 | battery ADC G6 (÷2)
#       internal I2C: SDA G8, SCL G10 -> BMI270 IMU (0x69), BM8563 RTC (0x51)
#       PDM mic: CLK G40, DAT G41 | microSD (SPI): CS11 MOSI12 SCK14 MISO39
#       Port A (Grove): G13 / G15 | HOLD G46 (keep high to stay powered on battery)

import time, math, gc, json, array, micropython, machine, network, esp32
from machine import Pin, PWM, I2C, ADC, I2S
from neopixel import NeoPixel

# ---------- hardware ----------
hold = Pin(46, Pin.OUT, value=1)           # keep power latched when running from the battery
rgb_pwr = Pin(38, Pin.OUT, value=1)        # Stamp-S3A: G38 high powers the RGB LED
rgb = NeoPixel(Pin(21), 1)
btn = Pin(42, Pin.IN, Pin.PULL_UP)
i2c = I2C(0, sda=Pin(8), scl=Pin(10), freq=400_000)
RTC_ADDR, IMU_ADDR = 0x51, 0x69

def color(r, g, b, level=0.3):
    rgb[0] = (int(r * level), int(g * level), int(b * level)); rgb.write()

def wheel(p):
    p &= 255
    if p < 85:  return (255 - p * 3, p * 3, 0)
    if p < 170: p -= 85; return (0, 255 - p * 3, p * 3)
    p -= 170;   return (p * 3, 0, 255 - p * 3)

def pressed(): return btn.value() == 0
def wait_release():
    while pressed(): time.sleep_ms(10)
def banner(t): print("\n=== %s ===" % t)

def beep(freq, ms, duty=20000):
    if freq:
        p = PWM(Pin(2), freq=freq, duty_u16=duty)
        time.sleep_ms(ms)
        p.deinit()
    else:
        time.sleep_ms(ms)
    Pin(2, Pin.OUT, value=0)

# ---------- US Eastern time (DST: 2nd Sun Mar 2am -> 1st Sun Nov 2am) ----------
def _nth_sunday(year, month, n):
    wd = time.gmtime(time.mktime((year, month, 1, 0, 0, 0, 0, 0)))[6]   # Mon=0..Sun=6
    return 1 + (6 - wd) % 7 + 7 * (n - 1)

def eastern(utc=None):
    utc = time.time() if utc is None else utc
    y = time.gmtime(utc)[0]
    start = time.mktime((y, 3, _nth_sunday(y, 3, 2), 7, 0, 0, 0, 0))
    end   = time.mktime((y, 11, _nth_sunday(y, 11, 1), 6, 0, 0, 0, 0))
    dst = start <= utc < end
    return time.gmtime(utc - (4 if dst else 5) * 3600), ("EDT" if dst else "EST")

# ---------- BM8563 RTC (battery-backed!) ----------
def _bcd(n): return (n // 10) << 4 | n % 10
def _dec(b): return (b >> 4) * 10 + (b & 15)

def rtc_write(t):                          # t = gmtime tuple (UTC)
    i2c.writeto_mem(RTC_ADDR, 0x02, bytes([_bcd(t[5]), _bcd(t[4]), _bcd(t[3]),
                                           _bcd(t[2]), _bcd((t[6] + 1) % 7),
                                           _bcd(t[1]), _bcd(t[0] - 2000)]))

def rtc_read():
    d = i2c.readfrom_mem(RTC_ADDR, 0x02, 7)
    valid = not (d[0] & 0x80)              # VL bit set = clock lost power / never set
    return valid, (2000 + _dec(d[6]), _dec(d[5] & 0x1F), _dec(d[3] & 0x3F),
                   _dec(d[2] & 0x3F), _dec(d[1] & 0x7F), _dec(d[0] & 0x7F))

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
    print("I2C devices :", [hex(a) for a in i2c.scan()], "(expect 0x51 RTC, 0x69 IMU)")
    color(255, 255, 255); time.sleep(1.5)

def battery():
    banner("Battery (250 mAh) via ADC on G6, divider /2")
    adc = ADC(Pin(6), atten=ADC.ATTN_11DB)
    mv = sum(adc.read_uv() for _ in range(16)) // 16 // 1000 * 2
    pct = max(0, min(100, int((mv - 3300) / (4150 - 3300) * 100)))
    print("Vbat ~ %.2f V  (~%d%%, only meaningful when a battery is fitted)" % (mv / 1000, pct))

def rainbow(seconds=5):
    banner("RGB status LED rainbow")
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < seconds * 1000 and not pressed():
        color(*wheel(time.ticks_ms() // 8), 0.4)
        time.sleep_ms(15)

def buzzer():
    banner("Buzzer melody (G2)")
    color(255, 120, 0)
    # Ode to Joy, first phrase
    E, F, G, C, D = 659, 698, 784, 523, 587
    for f, d in ((E,250),(E,250),(F,250),(G,250),(G,250),(F,250),(E,250),(D,250),
                 (C,250),(C,250),(D,250),(E,250),(E,375),(D,125),(D,500)):
        beep(f, d); time.sleep_ms(30)

def imu():
    banner("BMI270 IMU: tilt the Capsule (4 s)")
    color(0, 255, 120)
    try:
        cid = i2c.readfrom_mem(IMU_ADDR, 0x00, 1)[0]
        print("chip id: 0x%02x (expect 0x24)" % cid)
        i2c.writeto_mem(IMU_ADDR, 0x7C, b"\x00"); time.sleep_ms(2)     # no adv. power save
        if (i2c.readfrom_mem(IMU_ADDR, 0x21, 1)[0] & 0x0F) != 1:        # INTERNAL_STATUS: not initialised
            i2c.writeto_mem(IMU_ADDR, 0x59, b"\x00")                  # INIT_CTRL: start config load
            with open("bmi270_config.bin", "rb") as f:                  # Bosch config blob (BSD-3)
                addr = 0
                while True:
                    chunk = f.read(32)
                    if not chunk: break
                    i2c.writeto_mem(IMU_ADDR, 0x5B, bytes([(addr >> 1) & 0x0F, (addr >> 5) & 0xFF]))
                    i2c.writeto_mem(IMU_ADDR, 0x5E, chunk)
                    addr += len(chunk)
            i2c.writeto_mem(IMU_ADDR, 0x59, b"\x01")                  # INIT_CTRL: done
            time.sleep_ms(30)
            print("IMU init status: %d (1 = ok)" % (i2c.readfrom_mem(IMU_ADDR, 0x21, 1)[0] & 0x0F))
        i2c.writeto_mem(IMU_ADDR, 0x7D, b"\x0e"); time.sleep_ms(2)     # acc + gyr + temp on
        i2c.writeto_mem(IMU_ADDR, 0x40, b"\xa8")                      # acc 100 Hz, normal
        i2c.writeto_mem(IMU_ADDR, 0x41, b"\x00")                      # +/-2 g
        t0 = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), t0) < 4000 and not pressed():
            d = i2c.readfrom_mem(IMU_ADDR, 0x0C, 6)
            ax, ay, az = [(((d[i + 1] << 8 | d[i]) ^ 0x8000) - 0x8000) / 16384 for i in (0, 2, 4)]
            roll = math.degrees(math.atan2(-ax, math.sqrt(ay*ay + az*az))); pitch = math.degrees(math.atan2(ay, az))
            print("acc %+.2f %+.2f %+.2f g | roll %+4.0f pitch %+4.0f" % (ax, ay, az, roll, pitch))
            color(int(abs(ax) * 255), int(abs(ay) * 255), int(abs(az) * 255), 0.6)
            time.sleep_ms(250)
    except Exception as e:
        print("IMU error:", e)

def rtc_demo():
    banner("BM8563 RTC (keeps time on battery)")
    try:
        ok, t = rtc_read()
        print("RTC %s: %04d-%02d-%02d %02d:%02d:%02d UTC" % ((("valid" if ok else "NOT SET"),) + t))
        if ok:
            machine.RTC().datetime((t[0], t[1], t[2], 0, t[3], t[4], t[5], 0))
            lt, tz = eastern()
            print("Local time: %04d-%02d-%02d %02d:%02d:%02d %s" % (lt[:6] + (tz,)))
    except Exception as e:
        print("RTC error:", e)

def wifi_scan():
    banner("Wi-Fi scan")
    color(0, 0, 255)
    sta = network.WLAN(network.STA_IF); sta.active(True)
    try:
        nets = sorted(sta.scan(), key=lambda n: -n[3])
        for ssid, bssid, ch, rssi, auth, hidden in nets[:8]:
            print("%-24s ch%-2d %4d dBm %s" % (ssid.decode() or "<hidden>", ch, rssi, "#" * max(0, (rssi + 100) // 5)))
        print("%d networks found" % len(nets))
    except Exception as e:
        print("scan failed:", e)
    sta.active(False)

def ntp_sync():
    banner("NTP -> system clock + hardware RTC")
    color(255, 160, 0)
    try: cfg = json.load(open("wifi.json"))      # {"ssid": "...", "password": "..."}
    except Exception:
        print('No wifi.json on board: mpremote fs cp wifi.json :wifi.json'); return
    sta = network.WLAN(network.STA_IF); sta.active(True); sta.connect(cfg["ssid"], cfg["password"])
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
            ntptime.host = host; ntptime.settime()
            rtc_write(time.gmtime())             # persist to the battery-backed RTC
            lt, tz = eastern()
            print("Clock set via %s; RTC updated" % host)
            print("Local time: %04d-%02d-%02d %02d:%02d:%02d %s" % (lt[:6] + (tz,)))
            break
        except Exception as e:
            print("NTP %s failed: %s" % (host, e))
    sta.active(False)

def ble_scan():
    banner("Bluetooth LE scan (3 s)")
    color(128, 0, 255)
    try:
        import bluetooth
        found = {}
        def irq(event, data):
            if event == 5:
                found[bytes(data[1]).hex(':')] = data[3]
        ble = bluetooth.BLE(); ble.active(True); ble.irq(irq)
        ble.gap_scan(3000, 30000, 30000); time.sleep(3.3)
        for a, r in sorted(found.items(), key=lambda x: -x[1])[:8]:
            print(a, r, "dBm")
        print("%d devices found" % len(found))
        ble.active(False)
    except Exception as e:
        print("BLE not available:", e)

def grove_scan():
    banner("Port A (Grove) I2C scan, SDA=13 SCL=15")
    color(0, 255, 255)
    try:
        bus = I2C(1, sda=Pin(13), scl=Pin(15), freq=400_000)
        d = bus.scan()
        print("devices:", [hex(x) for x in d] if d else "none (plug in a Grove sensor!)")
    except Exception as e:
        print("I2C error:", e)

def sd_card():
    banner("microSD (SPI: CS11 MOSI12 SCK14 MISO39)")
    color(255, 255, 0)
    try:
        import os
        sd = machine.SDCard(slot=2, sck=Pin(14), mosi=Pin(12), miso=Pin(39), cs=Pin(11))
        os.mount(sd, "/sd")
        s = os.statvfs("/sd")
        print("mounted: %d MB total, %d MB free" % (s[0] * s[2] // 1048576, s[0] * s[3] // 1048576))
        os.umount("/sd")
    except Exception as e:
        print("no card / not mountable:", e)

def ir_blast():
    banner("IR transmitter (NEC burst on G4)")
    color(255, 0, 0)
    try:
        r = esp32.RMT(0, pin=Pin(4), clock_div=80, idle_level=False, tx_carrier=(38000, 33, 1))
        d = [9000, 4500]
        for byte in (0x00, 0xFF, 0x45, 0xBA):
            for i in range(8):
                d += [560, 1690 if (byte >> i) & 1 else 560]
        r.write_pulses(d + [560], 1)
        print("sent NEC addr=0x00 cmd=0x45 (view with a phone camera)")
    except Exception as e:
        print("RMT/IR not available:", e)

def button_demo():
    banner("Wake button: press to change colour + chirp (8 s)")
    t0 = time.ticks_ms(); n = 0
    while time.ticks_diff(time.ticks_ms(), t0) < 8000:
        if pressed():
            n += 1; color(*wheel(n * 40), 0.5); print("press #%d" % n)
            beep(600 + 100 * (n % 6), 80)
            wait_release()
        time.sleep_ms(10)

# --- PDM microphone: the SPM1423 outputs a 1-bit PDM stream. MicroPython's I2S has no PDM mode, so we let the I2S
# peripheral generate the clock on G40 (2.048 MHz) and capture the raw bits from G41, then decimate in viper code:
# popcount of 64-bit blocks (32 kHz) -> triangular filter -> 8 kHz signed samples.
_KK = array.array("I", [0x55555555, 0x33333333, 0x0F0F0F0F, 0x01010101])
@micropython.viper
def _decim(src: ptr32, nw: int, dst: ptr32, st: ptr32, kk: ptr32) -> int:
    m1 = int(kk[0]); m2 = int(kk[1]); m4 = int(kk[2]); mh = int(kk[3])
    pc = int(st[0]); dc = int(st[1]); yp = int(st[2])
    o = 0; i = 0
    while i + 7 < nw:
        c0 = 0; c1 = 0; c2 = 0; c3 = 0; j = 0
        while j < 8:
            x = int(src[i + j])
            x = x - ((x >> 1) & m1)
            x = (x & m2) + ((x >> 2) & m2)
            x = (x + (x >> 4)) & m4
            x = ((x * mh) >> 24) & 255
            k = j >> 1
            if k == 0: c0 += x
            elif k == 1: c1 += x
            elif k == 2: c2 += x
            else: c3 += x
            j += 1
        ya = pc + 2 * c0 + c1
        yb = c1 + 2 * c2 + c3
        y = (yp + 2 * ya + yb - 512) << 6
        dc += (y - dc) >> 7
        v = y - dc
        if v > 32767: v = 32767
        if v < -32768: v = -32768
        dst[o] = v
        o += 1
        yp = yb
        pc = c3
        i += 8
    st[0] = pc; st[1] = dc; st[2] = yp
    return o

def mic_level():
    banner("Microphone: live level meter (5 s, make some noise!)")
    color(255, 0, 255)
    rbuf = bytearray(5120); pcm = array.array("i", [0] * 160); st = array.array("i", [0, 0, 0, 0, 0])
    try:
        i2s = I2S(0, sck=Pin(40), ws=Pin(18), sd=Pin(41), mode=I2S.RX, bits=32, format=I2S.STEREO, rate=32000, ibuf=32768)
    except Exception as e:
        print("I2S error:", e); return
    t0 = time.ticks_ms(); n = 0; peak = 0
    try:
        while time.ticks_diff(time.ticks_ms(), t0) < 5000 and not pressed():
            i2s.readinto(rbuf)                      # blocks about 20 ms
            _decim(rbuf, 1280, pcm, st, _KK)
            e = 0
            for k in range(160): e += (pcm[k] * pcm[k]) >> 6
            rms = math.sqrt(e / 160 * 64); peak = max(peak, rms); n += 1
            if n % 5 == 0:
                print("%5d %s" % (rms, "#" * min(50, int(rms / 60))))
                lv = min(255, int(rms / 8)); color(lv, 0, 255 - lv)
    finally:
        i2s.deinit()
    print("peak level %d" % peak)

# ---------- main loop ----------
DEMOS = [info, battery, rtc_demo, ntp_sync, rainbow, buzzer, imu, wifi_scan, ble_scan,
         grove_scan, sd_card, ir_blast, button_demo, mic_level]

print("Capsule v1.1 demo starting — hold the button 1 s to exit.")
try:
    while True:
        for d in DEMOS:
            d()
            gc.collect()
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
    color(0, 0, 0)
    print("bye")
