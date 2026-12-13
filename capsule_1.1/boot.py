from machine import Pin
hold = Pin(46, Pin.OUT, value=1)     # keep Capsule powered (G46 HOLD)
rgb_pwr = Pin(38, Pin.OUT, value=1)  # Stamp-S3A: G38 high powers the RGB LED
