# XIAO ESP32-S3 Plus + 1.14" IPS display board showcase for MicroPython.
#
# Board:  ST7789 135x240 screen (SPI), LSM6DS3 IMU (I2C 0x6A), PDM microphone, three buttons,
#         user LED (G21, active low), battery divider on G10, Grove I2C.
#
# Run:    mpremote exec "$(cat xiao_114_display_demo.py)"     (or copy as main.py to run on every boot)
#         Do not use "mpremote run": it soft-resets on exit and the backlight goes out.
# Button A (left) = next demo.  Ctrl-C to quit.
# Screen geometry: set the constants below (LANDSCAPE values were the closest found; tune with the
# dashboard's Screen setup card and copy the numbers here).

import time, struct, math
from machine import Pin, I2C, SPI, PWM, ADC, I2S

MADCTL, XOFF, YOFF, W, H, INVERT = 0xA0, 40, 52, 240, 135, True

btnA = Pin(43, Pin.IN, Pin.PULL_UP); btnB = Pin(44, Pin.IN, Pin.PULL_UP); btnC = Pin(11, Pin.IN, Pin.PULL_UP)
led = Pin(21, Pin.OUT, value=1)           # active low
i2c = I2C(0, scl=Pin(6), sda=Pin(5), freq=400000)
IMU = 0x6A

# ------------------------------------------------------------ screen
_dc = Pin(4, Pin.OUT); _cs = Pin(3, Pin.OUT, value=1); _rst = Pin(13, Pin.OUT)
_sp = SPI(1, baudrate=20000000, sck=Pin(7), mosi=Pin(9))
bl = PWM(Pin(12), freq=2000, duty_u16=65535)

def cmd(c, d=None):
    _dc.value(0); _cs.value(0); _sp.write(bytes([c])); _cs.value(1)
    if d:
        _dc.value(1); _cs.value(0); _sp.write(d); _cs.value(1)

def screen_init():
    _rst.value(0); time.sleep_ms(10); _rst.value(1); time.sleep_ms(120)
    cmd(1); time.sleep_ms(150); cmd(0x11); time.sleep_ms(120)
    cmd(0x3A, b"\x55"); cmd(0x36, bytes([MADCTL])); cmd(0x21 if INVERT else 0x20); cmd(0x13); cmd(0x29)

def rgb(r, g, b): return struct.pack(">H", ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3))

def rect(x, y, w, h, col):
    cmd(0x2A, struct.pack(">HH", XOFF + x, XOFF + x + w - 1))
    cmd(0x2B, struct.pack(">HH", YOFF + y, YOFF + y + h - 1)); cmd(0x2C)
    _dc.value(1); _cs.value(0)
    line = col * w
    for _ in range(h): _sp.write(line)
    _cs.value(1)

def next_demo():
    if btnA.value() == 0:
        while btnA.value() == 0: time.sleep_ms(10)
        return True
    return False

def banner(t): print("\n" + "=" * 8, t, "=" * 8)

# ------------------------------------------------------------ demos
def screen_demo():
    banner("Screen: colours, then a test pattern (A = next)")
    for c in ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255), (0, 0, 0)):
        rect(0, 0, W, H, rgb(*c)); time.sleep_ms(500)
    rect(0, 0, W, H, rgb(0, 0, 60))
    rect(0, 0, W, 3, rgb(255, 0, 0)); rect(0, H - 3, W, 3, rgb(0, 255, 0)); rect(0, 0, 3, H, rgb(255, 255, 0)); rect(W - 3, 0, 3, H, rgb(0, 255, 255))
    t = 0
    while not next_demo():
        rect(10 + (t * 5) % (W - 40), 20, 20, 20, rgb(255, 255, 255)); t += 1
        rect(0, 20, W, 20, rgb(0, 0, 60)) if t % 40 == 0 else None
        time.sleep_ms(30)

def backlight_demo():
    banner("Backlight: fades down and up (A = next)")
    rect(0, 0, W, H, rgb(255, 255, 255))
    while not next_demo():
        for d in list(range(100, 0, -4)) + list(range(0, 100, 4)):
            bl.duty_u16(d * 655); time.sleep_ms(25)
            if next_demo(): bl.duty_u16(65535); return
    bl.duty_u16(65535)

def buttons_demo():
    banner("Buttons A / B / C light the screen and LED (A twice = next)")
    last = time.ticks_ms()
    while True:
        a, b, c = (btnA.value() == 0, btnB.value() == 0, btnC.value() == 0)
        rect(0, 0, W, H, rgb(255 * a, 255 * b, 255 * c)); led.value(0 if (a or b or c) else 1)
        if a:
            while btnA.value() == 0: time.sleep_ms(10)
            if time.ticks_diff(time.ticks_ms(), last) < 600: led.value(1); return
            last = time.ticks_ms()
        time.sleep_ms(30)

def imu_demo():
    banner("IMU: tilt the board, a block follows (A = next)")
    i2c.writeto_mem(IMU, 0x12, b"\x44"); i2c.writeto_mem(IMU, 0x10, b"\x5c"); i2c.writeto_mem(IMU, 0x11, b"\x5c")
    time.sleep_ms(100)
    px = py = 0
    rect(0, 0, W, H, rgb(0, 0, 0))
    while not next_demo():
        d = struct.unpack("<hhhhhhh", i2c.readfrom_mem(IMU, 0x20, 14))
        ax, ay, az = d[4] / 4096, d[5] / 4096, d[6] / 4096
        x = int(max(0, min(W - 20, W / 2 - 10 + ax * (W / 2)))); y = int(max(0, min(H - 20, H / 2 - 10 + ay * (H / 2))))
        rect(px, py, 20, 20, rgb(0, 0, 0)); rect(x, y, 20, 20, rgb(0, 255, 0)); px, py = x, y
        print("accel g: %.2f %.2f %.2f   gyro dps: %.0f %.0f %.0f   temp %.1f C" % (ax, ay, az, d[1] * .07, d[2] * .07, d[3] * .07, 25 + d[0] / 16))
        time.sleep_ms(60)

PC = bytes(bin(i).count("1") for i in range(256))
def mic_demo():
    banner("Microphone: bar length follows the sound level (A = next)")
    mic = I2S(0, sck=Pin(1), ws=Pin(42), sd=Pin(2), mode=I2S.RX, bits=16, format=I2S.STEREO, rate=44100, ibuf=4096)
    buf = bytearray(2048); mv = memoryview(buf); rect(0, 0, W, H, rgb(0, 0, 0))
    try:
        while not next_demo():
            n = mic.readinto(buf)
            g = [sum(PC[b] for b in mv[i:i + 32]) for i in range(0, n, 32)]
            m = sum(g) / len(g); lvl = (sum((x - m) ** 2 for x in g) / len(g)) ** 0.5
            w = int(min(W, lvl / 20 * W))
            rect(0, 50, w, 30, rgb(255, 160, 0)); rect(w, 50, W - w, 30, rgb(0, 0, 0))
            print("level %.1f" % lvl)
    finally:
        mic.deinit()

def battery_demo():
    banner("Battery voltage on G10 (divider 316k/160k, x2.975) (A = next)")
    adc = ADC(Pin(10), atten=ADC.ATTN_11DB)
    while not next_demo():
        mv = sum(adc.read_uv() for _ in range(16)) // 16000 * 2975 // 1000
        print("battery %d mV (no battery fitted reads about what the USB charger supplies)" % mv)
        pct = max(0, min(100, (mv - 3300) * 100 // 900))
        rect(0, 50, W * pct // 100, 30, rgb(0, 255, 0)); rect(W * pct // 100, 50, W - W * pct // 100, 30, rgb(60, 0, 0))
        time.sleep_ms(500)

def wifi_demo():
    banner("Wi-Fi scan (needs the antenna on the U.FL connector) (A = next)")
    import network
    w = network.WLAN(network.STA_IF); w.active(True)
    for s in w.scan()[:10]: print(s[0].decode(), s[3], "dBm")
    w.active(False)
    time.sleep_ms(500)

# ------------------------------------------------------------ main
screen_init()
demos = (screen_demo, backlight_demo, buttons_demo, imu_demo, mic_demo, battery_demo, wifi_demo)
try:
    while True:
        for d in demos:
            try: d()
            except Exception as e: print("demo", d.__name__, "failed:", e)
except KeyboardInterrupt:
    print("bye")
