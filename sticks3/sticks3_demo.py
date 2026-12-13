# M5Stack StickS3 showcase for MicroPython.
#
# Board:  ESP32-S3-PICO-1-N8R8 (8 MB flash, 8 MB octal PSRAM), 1.14" ST7789 LCD, BMI270 IMU,
#         M5PM1 power chip, ES8311 codec + speaker + mic, IR LED + receiver, 2 buttons, Grove port, Hat2-Bus header.
#
# Needs the m5/ folder (hardware helpers) on the board:  mpremote fs cp -r m5 :
# Run:    mpremote run sticks3_demo.py        (or Ctrl+B > "Run on ESP")
# Copy as main.py to run on every boot.  Press BtnA (front) to skip to the next demo, BtnB to quit.
# Optional wifi.json {"ssid": "...", "password": "..."} enables the Wi-Fi join.

import time, sys, gc, json, math
import esp32
from machine import Pin, I2C
from m5 import m5_power
from m5.m5_display import Display, WHITE, BLACK
from m5.m5_battery import Battery
from m5.m5_buttons import Buttons

RED, GREEN, BLUE, YELLOW, CYAN = 0xF800, 0x07E0, 0x001F, 0xFFE0, 0x07FF
disp = Display()
bat = Battery()
btn = Buttons()
y_line = 0

def screen(title, color=CYAN):
    global y_line
    disp.fill(BLACK)
    disp.draw_text(4, 4, title, color, BLACK, scale=2)
    y_line = 30

def say(text, color=WHITE, scale=1):
    """Print on the LCD and in the REPL."""
    global y_line
    print(text)
    disp.draw_text(4, y_line, text, color, BLACK, scale=scale)
    y_line += 8 * scale + 4

def banner(t):
    print("\n" + "=" * 8, t, "=" * 8)
    screen(t)
    btn.a.wait_for_release()

def skip():
    if btn.b.is_pressed(): raise KeyboardInterrupt
    return btn.a.is_pressed()

# ---------------------------------------------------------------- demos
def system_info():
    banner("System")
    import os
    say(sys.implementation._machine[:22]); say("MicroPython %d.%d.%d" % sys.implementation.version[:3])
    say("CPU %d MHz" % (__import__("machine").freq() // 1000000))
    say("chip temp %.1f C" % esp32.mcu_temperature())
    gc.collect(); say("heap %d KB (PSRAM)" % (gc.mem_free() // 1024))
    s = os.statvfs("/"); say("flash fs %d KB free" % (s[0] * s[3] // 1024))
    say("I2C int: " + " ".join(hex(a) for a in m5_power.internal_i2c().scan()))
    say("(0x18 codec 0x68 IMU 0x6e PMIC)", YELLOW)
    time.sleep(4)

def lcd_colors():
    banner("LCD: ST7789 135x240")
    for name, c in (("RED", RED), ("GREEN", GREEN), ("BLUE", BLUE), ("YELLOW", YELLOW), ("WHITE", WHITE)):
        disp.fill(c); disp.draw_text_centered(110, name, BLACK, c, scale=3); print(name)
        t0 = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), t0) < 700:
            if skip(): return

def battery_demo():
    banner("Battery + power (PMIC)")
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < 6000 and not skip():
        src = m5_power.get_power_source()
        names = [n for b, n in ((1, "USB"), (2, "5V-IO"), (4, "BAT")) if src & b]
        mv = bat.read_mv(); pct = bat.read_percent()
        print("battery %d mV (%d%%), power present: %s" % (mv, pct, "+".join(names) or "none"))
        disp.draw_text(4, 40, "%4d mV " % mv, WHITE, BLACK, scale=3)
        disp.draw_text(4, 80, "%3d %%  " % pct, GREEN, BLACK, scale=3)
        disp.draw_text(4, 120, ("+".join(names) or "none") + "      ", YELLOW, BLACK, scale=2)
        time.sleep_ms(500)

def imu_demo():
    banner("IMU: tilt the stick")
    try:
        from m5.m5_imu import IMU
        imu = IMU(); time.sleep_ms(300)    # first samples are zero until the filters settle
    except Exception as e:
        say("IMU error: %s" % e, RED); time.sleep(2); return
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < 8000 and not skip():
        ax, ay, az = imu.accel(); gx, gy, gz = imu.gyro()
        roll = math.degrees(math.atan2(-ax, math.sqrt(ay * ay + az * az))); pitch = math.degrees(math.atan2(ay, az))
        print("acc %+.2f %+.2f %+.2f g | gyro %+6.1f %+6.1f %+6.1f dps | roll %+4.0f pitch %+4.0f" % (ax, ay, az, gx, gy, gz, roll, pitch))
        disp.draw_text(4, 40, "ax %+.2f " % ax, RED, BLACK, scale=2)
        disp.draw_text(4, 64, "ay %+.2f " % ay, GREEN, BLACK, scale=2)
        disp.draw_text(4, 88, "az %+.2f " % az, BLUE, BLACK, scale=2)
        disp.draw_text(4, 130, "roll %+4.0f " % roll, WHITE, BLACK, scale=2)
        disp.draw_text(4, 154, "pitch%+4.0f " % pitch, WHITE, BLACK, scale=2)
        disp.draw_text(4, 190, "T %.1f C " % imu.temperature(), YELLOW, BLACK, scale=2)
        time.sleep_ms(100)

def button_demo():
    banner("Buttons: press A or B (6 s)")
    t0 = time.ticks_ms(); na = nb = 0; wa = wb = False
    while time.ticks_diff(time.ticks_ms(), t0) < 6000:
        a, b = btn.a.is_pressed(), btn.b.is_pressed()
        if a and not wa: na += 1; print("BtnA press #%d" % na)
        if b and not wb: nb += 1; print("BtnB press #%d" % nb)
        wa, wb = a, b
        disp.draw_text(4, 60, "A: %d %s " % (na, "DOWN" if a else "up  "), GREEN if a else WHITE, BLACK, scale=2)
        disp.draw_text(4, 90, "B: %d %s " % (nb, "DOWN" if b else "up  "), GREEN if b else WHITE, BLACK, scale=2)
        time.sleep_ms(10)

def speaker_demo():
    banner("Speaker (ES8311 + AW8737)")
    try:
        from m5.m5_audio import Speaker
        spk = Speaker(volume=70)
    except Exception as e:
        say("speaker error: %s" % e, RED); say("(ENODEV = codec not answering)", YELLOW); time.sleep(3); return
    try:
        for f in (262, 330, 392, 523):
            say("%d Hz" % f); spk.tone(f, 250)
    finally:
        spk.deinit()

def ir_demo():
    banner("IR LED (G46): 38 kHz")
    from m5.m5_ir import IRTransmitter
    tx = IRTransmitter()
    say("watch it with a phone camera", YELLOW)
    for _ in range(6): tx.send([600, 600]); time.sleep_ms(150)
    # NEC frame for address 0x00, command 0x45 (a typical "power" button)
    def nec(addr, cmd):
        d = [9000, 4500]
        for byte in (addr, addr ^ 255, cmd, cmd ^ 255):
            for i in range(8): d += [560, 1690 if byte >> i & 1 else 560]
        return d + [560]
    tx.send(nec(0x00, 0x45)); say("sent NEC 0x00/0x45")
    time.sleep(1)

def grove_scan():
    banner("Grove port (G9 SDA / G10 SCL)")
    m5_power.power_on_grove_5v(); time.sleep_ms(150)
    found = I2C(0, scl=Pin(10), sda=Pin(9), freq=100000).scan()
    say("devices: " + (" ".join(hex(a) for a in found) or "none"))
    m5_power.set_bit(0x06, 1 << 3, False)    # 5 V rail off again
    time.sleep(2)

def wifi_demo():
    banner("Wi-Fi scan + join")
    import network
    sta = network.WLAN(network.STA_IF); sta.active(True)
    try:
        for ssid, bssid, ch, rssi, auth, hid in sorted(sta.scan(), key=lambda n: -n[3])[:6]:
            say("%-14s %4d" % ((ssid.decode() or "<hidden>")[:14], rssi))
    except Exception as e:
        say("scan failed: %s" % e, RED)
    try:
        cfg = json.load(open("wifi.json"))
        sta.connect(cfg["ssid"], cfg["password"]); t0 = time.ticks_ms()
        while not sta.isconnected() and time.ticks_diff(time.ticks_ms(), t0) < 12000: time.sleep_ms(200)
        say("joined " + sta.ifconfig()[0] if sta.isconnected() else "join failed", GREEN if sta.isconnected() else RED)
    except OSError:
        say("(no wifi.json, skipping join)", YELLOW)
    time.sleep(2); sta.active(False)

def ble_demo():
    banner("Bluetooth LE scan (3 s)")
    import bluetooth
    ble = bluetooth.BLE(); ble.active(True); seen = set()
    ble.irq(lambda ev, data: seen.add(bytes(data[1])) if ev == 5 else None)
    ble.gap_scan(3000, 30000, 30000); time.sleep(3.2); ble.active(False)
    say("%d BLE devices seen" % len(seen), GREEN)
    time.sleep(2)

DEMOS = [system_info, lcd_colors, battery_demo, imu_demo, button_demo, speaker_demo, ir_demo, grove_scan, wifi_demo, ble_demo]

def main():
    print("StickS3 demo: BtnA = next demo, BtnB = quit")
    m5_power.set_charge_enable(True)
    screen("StickS3"); say("BtnA: next", WHITE); say("BtnB: quit", WHITE)
    time.sleep(3)   # idle window so Ctrl-C / the dashboard can always get in right after a reset
    try:
        for d in DEMOS:
            try: d()
            except KeyboardInterrupt: raise
            except Exception as e: print("demo failed:", d.__name__, e)
    except KeyboardInterrupt:
        pass
    screen("Done", GREEN); print("\nDemos finished.")

main()
