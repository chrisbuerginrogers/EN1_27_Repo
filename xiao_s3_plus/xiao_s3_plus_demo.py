# Seeed XIAO ESP32-S3 Plus showcase for MicroPython.
#
# Board:  ESP32-S3 (16 MB flash, 8 MB octal PSRAM), user LED (G21, active low), BOOT button (G0), 19 pins incl. 5 back pads,
#         ADC on G1-G10, capacitive touch on D0-D5 / D8-D10, battery charger with ADC_BAT on G10, U.FL antenna connector.
#
# Run:    mpremote run xiao_s3_plus_demo.py        (or copy as main.py to run on every boot)
# Press the BOOT button to go to the next demo.  Ctrl-C to quit.
# Optional wifi.json {"ssid": "...", "password": "..."} copied to the board enables the Wi-Fi join.

import time, sys, gc, json, math
import esp32
from machine import Pin, ADC, PWM, freq

led = Pin(21, Pin.OUT, value=1)          # active low: 0 = on
boot = Pin(0, Pin.IN, Pin.PULL_UP)       # 0 = pressed

def led_on(v): led.value(0 if v else 1)
def pressed(): return boot.value() == 0
def skip():
    if pressed():
        while pressed(): time.sleep_ms(10)
        return True
    return False

def banner(t):
    print("\n" + "=" * 8, t, "=" * 8)
    led_on(False)

# ---------------------------------------------------------------- demos
def system_info():
    banner("System")
    import os
    print(sys.implementation._machine, "MicroPython %d.%d.%d" % sys.implementation.version[:3])
    print("CPU %d MHz" % (freq() // 1000000))
    print("chip temp %.1f C" % esp32.mcu_temperature())
    gc.collect(); print("heap free %d KB (PSRAM)" % (gc.mem_free() // 1024))
    s = os.statvfs("/"); print("flash fs %d KB free" % (s[0] * s[3] // 1024))
    led_on(True); time.sleep(2)

def blink_and_breathe():
    banner("User LED: blink, then breathe with PWM (BOOT = next)")
    for _ in range(6):
        led_on(True); time.sleep_ms(150); led_on(False); time.sleep_ms(150)
    p = PWM(led, freq=1000)
    t = 0
    while not skip():
        p.duty_u16(65535 - int((math.sin(t) + 1) / 2 * 65535))     # inverted: LED is active low
        t += 0.08; time.sleep_ms(20)
    p.deinit(); led.init(Pin.OUT, value=1)

def button_demo():
    banner("BOOT button: the LED follows it (hold 1.5 s = next)")
    t0 = None
    while True:
        led_on(pressed())
        if pressed():
            t0 = t0 or time.ticks_ms()
            if time.ticks_diff(time.ticks_ms(), t0) > 1500:
                while pressed(): time.sleep_ms(10)
                return
        else:
            t0 = None
        time.sleep_ms(20)

def adc_demo():
    banner("ADC: A0 (G1) and the battery divider (G10), BOOT = next")
    a0 = ADC(Pin(1), atten=ADC.ATTN_11DB)
    bat = ADC(Pin(10), atten=ADC.ATTN_11DB)
    while not skip():
        print("A0 %4d mV   G10 %4d mV (battery ~ %.2f V if the divider is 2:1)" % (a0.read_uv() // 1000, bat.read_uv() // 1000, bat.read_uv() * 2 / 1e6))
        time.sleep_ms(300)

def touch_demo():
    banner("Capacitive touch on D0 (G1), touch the pad (BOOT = next)")
    try:
        from machine import TouchPad
        tp = TouchPad(Pin(1))
    except Exception as e:
        print("touch not available:", e); return
    base = tp.read()
    while not skip():
        v = tp.read(); print("touch", v, "(idle ~%d)" % base); led_on(v > base * 1.3 or v < base * 0.7); time.sleep_ms(200)

def gpio_demo():
    banner("Inputs with pull-up on D1-D5 (G2-G6): ground one to light the LED (BOOT = next)")
    pins = [Pin(n, Pin.IN, Pin.PULL_UP) for n in (2, 3, 4, 5, 6)]
    while not skip():
        led_on(any(p.value() == 0 for p in pins)); time.sleep_ms(30)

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
        led_on(time.ticks_ms() // 200 % 2); time.sleep_ms(100)
    if not sta.isconnected(): print("could not join"); return
    led_on(True); print("IP", sta.ifconfig()[0], "RSSI", sta.status("rssi"))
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

DEMOS = [system_info, blink_and_breathe, button_demo, adc_demo, touch_demo, gpio_demo, wifi_demo, ble_demo]
try:
    for d in DEMOS: d()
    print("\nAll done.")
except KeyboardInterrupt:
    print("\nStopped.")
finally:
    led.init(Pin.OUT, value=1)
