from machine import Pin
hold = Pin(46, Pin.OUT, value=1)     # Din Meter HOLD (G46): must be high or the board powers off on battery
