# Cytron Maker Pi Pico Mini W showcase for MicroPython (Raspberry Pi Pico W on the Maker Pi Pico Mini carrier).
#
# Board:  six GPIO status LEDs (GP0-GP5), user button GP20 (low = pressed), piezo buzzer GP18 (passive),
#         WS2812B RGB LED GP28, Pico W LED, three Maker Ports (GP0/1, GP4/5, GP26/27), analog A0 / A1 on GP26 / GP27.
#
# Run:    mpremote run cytron_mini_demo.py        (or copy it to the board as main.py to run on every boot)
# The user button (GP20) skips to the next demo.  Ctrl-C to quit.
# Optional: copy a wifi.json ({"ssid": "...", "password": "..."}) to the board and the Wi-Fi demo joins that network.

import time, json, machine
from machine import Pin, PWM, ADC
import neopixel

btn = Pin(20, Pin.IN, Pin.PULL_UP)
led = Pin("LED", Pin.OUT, value=0)
np = neopixel.NeoPixel(Pin(28), 1)
bz = PWM(Pin(18)); bz.duty_u16(0)
gpio_leds = [Pin(n, Pin.OUT, value=0) for n in range(6)]

def tone(f, ms=0):
    if f <= 0: bz.duty_u16(0); return
    bz.freq(f); bz.duty_u16(32768)
    if ms: time.sleep_ms(ms); bz.duty_u16(0)

def rgb(r, g, b, k=0.15):                      # the LED is very bright: scale it down
    np[0] = (int(r * k), int(g * k), int(b * k)); np.write()

def wheel(p):
    p %= 255
    if p < 85: return (255 - p * 3, p * 3, 0)
    if p < 170: p -= 85; return (0, 255 - p * 3, p * 3)
    p -= 170; return (p * 3, 0, 255 - p * 3)

def next_demo():
    if btn.value() == 0:
        while btn.value() == 0: time.sleep_ms(10)
        time.sleep_ms(30)
        return True
    return False

def banner(t): print("\n" + "=" * 8, t, "=" * 8, "(button = next)")

def info_demo():
    banner("System info")
    import sys, gc
    print("MicroPython", sys.version.split(";")[-1].strip())
    print("CPU %d MHz, unique id %s" % (machine.freq() // 1000000, machine.unique_id().hex()))
    gc.collect(); print("heap free %d bytes" % gc.mem_free())
    v = ADC(4).read_u16() * 3.3 / 65535
    print("chip temperature %.1f C" % (27 - (v - 0.706) / 0.001721))
    time.sleep(1)

def leds_demo():
    banner("Six GPIO status LEDs chase (GP0-GP5)")
    while not next_demo():
        for i in list(range(6)) + list(range(4, 0, -1)):
            for k, p in enumerate(gpio_leds): p.value(k == i)
            time.sleep_ms(80)
            if next_demo(): break
        else: continue
        break
    for p in gpio_leds: p.value(0)

def rgb_demo():
    banner("RGB LED rainbow, Pico W LED blinks")
    i = 0
    while not next_demo():
        rgb(*wheel(i)); i += 3
        if i % 60 == 0: led.toggle()
        time.sleep_ms(30)
    rgb(0, 0, 0); led.value(0)

def buzzer_demo():
    banner("Buzzer plays a scale")
    notes = (523, 587, 659, 698, 784, 880, 988, 1047)
    while not next_demo():
        for f in notes:
            tone(f); time.sleep_ms(200)
            if next_demo(): tone(0); return
        tone(0); time.sleep_ms(500)
    tone(0)

def button_demo():
    banner("Button: hold it to buzz and light the LEDs (press twice quickly = next)")
    last = time.ticks_ms()
    while True:
        down = btn.value() == 0
        rgb(255, 255, 255) if down else rgb(0, 0, 0)
        tone(1000 if down else 0)
        for p in gpio_leds: p.value(down)
        if down:
            while btn.value() == 0: time.sleep_ms(10)
            tone(0)
            if time.ticks_diff(time.ticks_ms(), last) < 600:
                for p in gpio_leds: p.value(0)
                rgb(0, 0, 0); return
            last = time.ticks_ms()
        time.sleep_ms(20)

def adc_demo():
    banner("Analog inputs A0 (GP26) and A1 (GP27); connect them to 3V3 or GND to see them move")
    a0 = ADC(Pin(26)); a1 = ADC(Pin(27))
    while not next_demo():
        print("A0 %.2f V   A1 %.2f V" % (a0.read_u16() * 3.3 / 65535, a1.read_u16() * 3.3 / 65535))
        time.sleep_ms(300)

def wifi_demo():
    banner("Wi-Fi scan, then join wifi.json if it exists")
    import network
    w = network.WLAN(network.STA_IF); w.active(True)
    for s in sorted(w.scan(), key=lambda s: -s[3])[:10]: print(s[0].decode(), s[3], "dBm")
    try:
        cfg = json.load(open("wifi.json"))
        w.connect(cfg["ssid"], cfg["password"])
        t = time.ticks_ms()
        while not w.isconnected() and time.ticks_diff(time.ticks_ms(), t) < 15000: time.sleep_ms(200)
        print("joined, IP", w.ifconfig()[0]) if w.isconnected() else print("could not join")
    except OSError:
        print("no wifi.json on the board, skipping the join")
    w.active(False)
    time.sleep(1)

demos = (info_demo, leds_demo, rgb_demo, buzzer_demo, button_demo, adc_demo, wifi_demo)
try:
    while True:
        for d in demos:
            try: d()
            except Exception as e: print("demo", d.__name__, "failed:", e)
except KeyboardInterrupt:
    tone(0); rgb(0, 0, 0)
    for p in gpio_leds: p.value(0)
    print("bye")
