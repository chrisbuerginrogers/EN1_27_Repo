# M5Stack AtomS3R-CAM showcase for MicroPython (camera-enabled build, see README).
#
# Board:  ESP32-S3-PICO-1-N8R8 (8 MB flash, 8 MB PSRAM), GC0308 camera, BMI270 + BMM150 IMU,
#         IR LED (G47), button (G41), Grove port (G1/G2), 6 spare GPIOs on the bottom.
#
# Run:    mpremote run atoms3r_cam_demo.py      (or Ctrl+B > "Run on ESP")
# Copy as main.py to run on every boot.  Press the button (G41) to skip to the next demo.
# Needs bmi270_config.bin next to it for the IMU, and wifi.json {"ssid": "...", "password": "..."} for Wi-Fi demos.

import time, math, json, gc, sys
import network, camera, jpeg, esp32
from machine import Pin, I2C, PWM

Pin(18, Pin.OUT, value=0)                # camera power: LOW = on (also lights the power LED)
btn = Pin(41, Pin.IN, Pin.PULL_UP)
i2c = I2C(0, sda=Pin(45), scl=Pin(0), freq=400000)
IMU = 0x68
CAM_PINS = dict(data_pins=[3, 42, 46, 48, 4, 17, 11, 13], vsync_pin=10, href_pin=14, sda_pin=12, scl_pin=9,
                pclk_pin=40, xclk_pin=21, xclk_freq=20000000, reset_pin=15)

def pressed():
    return btn.value() == 0

def banner(t):
    print("\n" + "=" * 8, t, "=" * 8)
    while pressed(): time.sleep_ms(20)   # wait for button release

def open_cam(size=camera.FrameSize.QVGA):
    return camera.Camera(pixel_format=camera.PixelFormat.RGB565, frame_size=size, fb_count=2, **CAM_PINS)

# ---------------------------------------------------------------- demos
def system_info():
    banner("System")
    import os
    print(sys.implementation._machine, "| MicroPython %d.%d.%d" % sys.implementation.version[:3])
    print("CPU %d MHz | chip temp %.1f C" % (machine_freq() // 1000000, esp32.mcu_temperature()))
    gc.collect(); print("heap free %d KB (PSRAM-backed)" % (gc.mem_free() // 1024))
    s = os.statvfs("/"); print("flash FS free %d KB" % (s[0] * s[3] // 1024))
    print("I2C devices:", [hex(a) for a in i2c.scan()], "(0x68 = BMI270 IMU)")

def machine_freq():
    import machine; return machine.freq()

def camera_stats():
    banner("Camera: GC0308 raw frame + ASCII preview")
    cam = open_cam()
    try:
        print("sensor:", cam.get_sensor_name() if hasattr(cam, "get_sensor_name") else "GC0308",
              "| %dx%d" % (cam.get_pixel_width(), cam.get_pixel_height()))
        for _ in range(8): cam.capture()                       # let auto exposure settle
        t = time.ticks_ms(); n = 0
        while time.ticks_diff(time.ticks_ms(), t) < 2000: buf = cam.capture(); n += 1
        print("capture rate: %.1f frames/s" % (n / 2))
        w, h = 320, 240; ramp = " .:-=+*#%@"
        lum = []
        for y in range(0, h, 12):
            row = ""
            for x in range(0, w, 5):
                i = (y * w + x) * 2
                v = (buf[i] << 8) | buf[i + 1]                    # RGB565, big-endian byte order
                r, g, b = (v >> 11) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3
                l = (r * 30 + g * 59 + b * 11) // 100; lum.append(l)
                row += ramp[min(9, l * 10 // 256)]
            print(row)
        print("mean brightness %d/255" % (sum(lum) // len(lum)))
    finally:
        cam.deinit()

def camera_jpeg():
    banner("Camera: hardware-assisted JPEG encode -> /frame.jpg")
    cam = open_cam()
    try:
        for _ in range(8): cam.capture()
        enc = jpeg.Encoder(pixel_format="RGB565_BE", quality=70, width=320, height=240)
        t = time.ticks_ms(); data = enc.encode(cam.capture())
        print("encoded %d bytes in %d ms" % (len(data), time.ticks_diff(time.ticks_ms(), t)))
        with open("/frame.jpg", "wb") as f: f.write(data)
        print("saved /frame.jpg   (get it with: mpremote cp :frame.jpg .)")
    finally:
        cam.deinit()

def imu_demo():
    banner("BMI270 IMU: tilt the board (4 s)")
    try:
        i2c.writeto_mem(IMU, 0x7C, b"\x00"); time.sleep_ms(2)
        if (i2c.readfrom_mem(IMU, 0x21, 1)[0] & 15) != 1:       # load Bosch's 8 KB config blob
            i2c.writeto_mem(IMU, 0x59, b"\x00")
            with open("bmi270_config.bin", "rb") as f:
                a = 0
                while True:
                    c = f.read(32)
                    if not c: break
                    i2c.writeto_mem(IMU, 0x5B, bytes([(a >> 1) & 15, (a >> 5) & 255]))
                    i2c.writeto_mem(IMU, 0x5E, c); a += len(c)
            i2c.writeto_mem(IMU, 0x59, b"\x01"); time.sleep_ms(30)
        i2c.writeto_mem(IMU, 0x7D, b"\x0e"); time.sleep_ms(2)
        i2c.writeto_mem(IMU, 0x40, b"\xa8"); i2c.writeto_mem(IMU, 0x41, b"\x00"); time.sleep_ms(300)
        t0 = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), t0) < 4000 and not pressed():
            d = i2c.readfrom_mem(IMU, 0x0C, 6)
            ax, ay, az = [(((d[i + 1] << 8 | d[i]) ^ 0x8000) - 0x8000) / 16384 for i in (0, 2, 4)]
            roll = math.degrees(math.atan2(-ax, math.sqrt(ay * ay + az * az))); pitch = math.degrees(math.atan2(ay, az))
            print("acc %+.2f %+.2f %+.2f g | roll %+4.0f pitch %+4.0f" % (ax, ay, az, roll, pitch))
            time.sleep_ms(250)
    except Exception as e:
        print("IMU error:", e, "(is bmi270_config.bin on the board?)")

def ir_demo():
    banner("IR LED (G47): 38 kHz bursts, watch it through a phone camera")
    for _ in range(6):
        p = PWM(Pin(47), freq=38000, duty_u16=21000); time.sleep_ms(120); p.deinit()
        Pin(47, Pin.OUT, value=0); time.sleep_ms(120)
    print("sent 6 bursts")

def button_demo():
    banner("Button (G41): press it, 5 s")
    t0 = time.ticks_ms(); n = 0; was = False
    while time.ticks_diff(time.ticks_ms(), t0) < 5000:
        p = pressed()
        if p and not was: n += 1; print("press #%d" % n)
        was = p; time.sleep_ms(10)

def wifi_scan():
    banner("Wi-Fi scan")
    sta = network.WLAN(network.STA_IF); sta.active(True)
    try:
        nets = sorted(sta.scan(), key=lambda n: -n[3])
        for ssid, bssid, ch, rssi, auth, hid in nets[:8]:
            print("%-24s ch%-2d %4d dBm" % (ssid.decode() or "<hidden>", ch, rssi))
    except Exception as e:
        print("scan failed:", e)

def mjpeg_server(seconds=60):
    banner("Wi-Fi MJPEG camera stream (needs wifi.json)")
    try: cfg = json.load(open("wifi.json"))
    except Exception: print("no wifi.json, skipping"); return
    sta = network.WLAN(network.STA_IF); sta.active(True); sta.connect(cfg["ssid"], cfg["password"])
    t0 = time.ticks_ms()
    while not sta.isconnected() and time.ticks_diff(time.ticks_ms(), t0) < 15000: time.sleep_ms(200)
    if not sta.isconnected(): print("Wi-Fi connect failed"); return
    ip = sta.ifconfig()[0]
    import socket
    srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); srv.bind(("0.0.0.0", 80)); srv.listen(1); srv.settimeout(1)
    print("Open  http://%s/   in a browser (button = stop, %d s max)" % (ip, seconds))
    cam = open_cam(); enc = jpeg.Encoder(pixel_format="RGB565_BE", quality=60, width=320, height=240)
    end = time.ticks_add(time.ticks_ms(), seconds * 1000)
    try:
        while time.ticks_diff(end, time.ticks_ms()) > 0 and not pressed():
            try: c, _ = srv.accept()
            except OSError: continue
            c.settimeout(2)
            try:
                c.recv(512)
                c.send(b"HTTP/1.0 200 OK\r\nContent-Type: multipart/x-mixed-replace; boundary=f\r\nCache-Control: no-cache\r\n\r\n")
                n = 0; t = time.ticks_ms()
                while time.ticks_diff(end, time.ticks_ms()) > 0 and not pressed():
                    j = enc.encode(cam.capture())
                    c.send(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(j)); c.send(j); c.send(b"\r\n"); n += 1
                print("client left after %d frames (%.1f fps)" % (n, n * 1000 / max(1, time.ticks_diff(time.ticks_ms(), t))))
            except OSError: pass
            finally: c.close()
    finally:
        cam.deinit(); srv.close(); sta.active(False)

DEMOS = [system_info, camera_stats, camera_jpeg, imu_demo, ir_demo, button_demo, wifi_scan, mjpeg_server]

def main():
    print("AtomS3R-CAM demo: press the button (G41) to skip a section")
    time.sleep(3)   # short idle window so Ctrl-C / the dashboard can always get in right after a reset
    for d in DEMOS:
        try: d()
        except Exception as e: print("demo failed:", d.__name__, e)
    print("\nAll demos done.")

main()
