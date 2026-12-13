"""Din Meter power control: hold the knob for 2 s to switch the board off.
To switch it on again (battery only): hold the knob for about 2 s (WAKE); the hold only counts after you let go once.

On battery, driving HOLD (G46) low cuts the power. On USB power the board cannot switch itself off,
so it goes dark instead and the next knob press restarts it.
"""
import time, machine
from machine import Pin

hold = Pin(46, Pin.OUT, value=1)       # HOLD: must be high or the board powers off on battery
knob = Pin(42, Pin.IN, Pin.PULL_UP)    # encoder push button (also the wake button)
HOLD_MS = 2000
_down = None
_armed = False                         # true once the knob has been released after boot (so the wake press can't switch it straight off)

def power_off(disp=None):
    if disp:
        disp.fill(0); disp.backlight(0)
    print("power off")
    hold.value(0)                       # battery only: power is cut here
    time.sleep_ms(300)
    while knob.value() == 0: time.sleep_ms(20)     # still here = USB powered: wait for release...
    while knob.value() == 1: time.sleep_ms(50)     # ...then for a press, and restart
    machine.reset()

def long_press(disp=None):
    """Call often. True while the knob is down; powers off once it has been down for HOLD_MS."""
    global _down, _armed
    if knob.value() == 0:
        if not _armed: return True       # still holding the knob that woke the board
        now = time.ticks_ms()
        if _down is None: _down = now
        elif time.ticks_diff(now, _down) >= HOLD_MS: power_off(disp)
        return True
    _down = None; _armed = True
    return False
