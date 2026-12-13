# Din Meter idle app: shows battery and encoder count, and powers off when the knob is held for 2 s.
# Copy to the board as main.py to run on every boot:  mpremote fs cp din_main.py :main.py
# (needs dinlcd.py, dinpower.py and boot.py on the board too)
import time
from machine import Pin, ADC
from dinlcd import Display, WHITE, BLACK
from dinpower import long_press, power_off

YELLOW, GREEN = 0xFFE0, 0x07E0
disp = Display()
adc = ADC(Pin(10), atten=ADC.ATTN_11DB)
ea, eb = Pin(41, Pin.IN, Pin.PULL_UP), Pin(40, Pin.IN, Pin.PULL_UP)
T = (0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0)
st = [0, ea.value() << 1 | eb.value()]          # [count, last state]
def isr(_):
    n = ea.value() << 1 | eb.value()
    st[0] += T[st[1] << 2 | n]; st[1] = n
ea.irq(isr, Pin.IRQ_FALLING | Pin.IRQ_RISING); eb.irq(isr, Pin.IRQ_FALLING | Pin.IRQ_RISING)

disp.fill(BLACK)
disp.draw_text(4, 4, "Din Meter", WHITE, BLACK, scale=2)
disp.draw_text(4, 120, "hold the knob 2 s: power off", YELLOW, BLACK)
last = None
while True:
    long_press(disp)
    v = sum(adc.read_uv() for _ in range(8)) / 8 * 2 / 1e6
    text = ("%.2f V  %+5d " % (v, st[0]))
    if text != last:
        disp.draw_text(4, 40, "%.2f V " % v, GREEN, BLACK, scale=3); disp.draw_text(4, 80, "%+5d   " % st[0], WHITE, BLACK, scale=3); last = text
    time.sleep_ms(30)
