# Raspberry Pi Pico W (e.g. on the Cytron Maker Pi Pico Mini W): play the piano page's notes on a Bluetooth speaker.
#
#   piano page --BLE-MIDI--> this board (synth) --Bluetooth Classic A2DP--> your Bluetooth speaker / headphones
#
# Needs the custom MicroPython firmware that has Bluetooth Classic (module `a2dp`, see ../cytron_mini/a2dp_firmware/),
# and speaker.py from this folder on the board too (it holds the synth: 9 instruments + drum kit):
#     mpremote cp speaker.py :speaker.py
#
# Run:   mpremote run pico_a2dp.py             (Ctrl-C to stop)
#        mpremote cp pico_a2dp.py :main.py     (run on every boot)
#
# 1. Put the Bluetooth speaker into pairing mode (usually hold its Bluetooth button until it flashes).
# 2. Run this. It scans for audio devices and connects to the one whose name contains SPEAKER (or the strongest one).
# 3. Open ../piano/index.html, connect the "Pico A2DP" BLE-MIDI device and play.
#
# The link keys are only kept in RAM, so after every reset the speaker has to be in pairing mode again.
# Bluetooth audio has a delay of roughly 150 - 300 ms that no program can remove.

import gc
import speaker as sp                  # synth, instruments, drum kit and BLE-MIDI parser from the StickS3 speaker.
gc.collect()                          # (imported first on purpose: its wavetables need one big free block of RAM)
import sys
import time
import select
from machine import Pin
import neopixel
import binascii
import micropython
import bluetooth
import a2dp

SPEAKER = ""                          # part of the speaker's name, e.g. "JBL"; "" = the strongest audio device found
NAME = "Pico A2DP"                    # BLE-MIDI name the piano page connects to
SCAN_MS = 6400
BUTTON = 20                           # Cytron Maker Pi Pico Mini W user button (low = pressed); short press = next instrument, long press = previous
LED = 28                              # its WS2812 RGB LED: shows the instrument
COLORS = ((255, 255, 255), (0, 200, 255), (255, 0, 0), (255, 255, 0), (0, 0, 255),
          (160, 0, 255), (255, 100, 0), (0, 255, 80), (255, 0, 150))     # one per instrument, same order as speaker.INSTRUMENTS
TARGET_BLOCKS = 3                     # keep this many blocks queued (each is about 12 ms): less = lower delay, more = fewer glitches

# The synth runs at its native 22.05 kHz (half the CPU of 44.1 kHz) and each block is doubled to the 44.1 kHz stream.
assert a2dp.SAMPLE_RATE == 2 * sp.RATE


@micropython.viper
def _up2(dst: ptr16, src: ptr16, n: int, last: int) -> int:
    """Linear-interpolating 2x upsampler; returns the last input sample for the next block."""
    prev = last
    for i in range(n):
        s = int(src[i])
        if s >= 32768:
            s -= 65536
        dst[2 * i] = (prev + s) >> 1
        dst[2 * i + 1] = s
        prev = s
    return prev

_MIDI_SVC = sp._MIDI_SVC
_MIDI_CHR = sp._MIDI_CHR


class Midi:
    """BLE-MIDI peripheral. Same job as speaker.BleMidi, but it does not switch Bluetooth off and on."""

    def __init__(self, ble, name):
        self.queue = []
        self.conns = set()
        self.ble = ble
        ble.irq(self._irq)
        svc = bluetooth.UUID(_MIDI_SVC)
        chr_ = (bluetooth.UUID(_MIDI_CHR),
                bluetooth.FLAG_READ | bluetooth.FLAG_WRITE | bluetooth.FLAG_WRITE_NO_RESPONSE | bluetooth.FLAG_NOTIFY)
        ((self.handle,),) = ble.gatts_register_services(((svc, (chr_,)),))
        nb = name.encode()
        self.adv = bytes([2, 1, 6, len(nb) + 1, 9]) + nb
        self.rsp = bytes([17, 7]) + bytes(reversed(binascii.unhexlify(_MIDI_SVC.replace("-", ""))))
        self._advertise()

    def _advertise(self):
        self.ble.gap_advertise(100000, self.adv, resp_data=self.rsp)

    def _irq(self, ev, data):
        if ev == 1:                                  # central connected
            self.conns.add(data[0])
            print("piano page connected")
        elif ev == 2:                                # central disconnected
            self.conns.discard(data[0])
            print("piano page disconnected")
            self._advertise()
        elif ev == 3:                                # write to our characteristic
            if len(self.queue) < 64:
                self.queue.append(bytes(self.ble.gatts_read(data[1])))

    def messages(self):
        while self.queue:
            for m in sp.parse_blemidi(self.queue.pop(0)):
                yield m


def fmt(addr):
    return ":".join("%02x" % b for b in addr)


def find_speaker():
    """Inquiry scan; returns the address of the audio device to use."""
    found = {}
    done = []

    def cb(ev, d):
        if ev == a2dp.SCAN_RESULT:
            addr, cod, rssi, name = d
            found[bytes(addr)] = (cod, rssi, name)
            print("  %s  %-28s rssi %4d  class 0x%06x%s" % (fmt(addr), name or "(no name)", rssi, cod,
                                                          "  <- audio" if (cod >> 8) & 0x1F == 4 else ""))
        elif ev == a2dp.SCAN_DONE:
            done.append(1)

    a2dp.irq(cb)
    while True:
        print("Scanning for Bluetooth speakers (put yours in pairing mode)...")
        found.clear()
        del done[:]
        a2dp.scan(SCAN_MS)
        while not done:
            time.sleep_ms(100)
        audio = [(a, v) for a, v in found.items() if (v[0] >> 8) & 0x1F == 4]      # major device class 4 = audio/video
        if SPEAKER:
            audio = [(a, v) for a, v in audio if SPEAKER.lower() in v[2].lower()]
        if audio:
            audio.sort(key=lambda av: -av[1][1])                                     # strongest signal first
            addr, v = audio[0]
            print("Using %s (%s)" % (v[2] or fmt(addr), fmt(addr)))
            return addr
        print("No audio device found, trying again.")


def connect(addr):
    state = {"streaming": False, "failed": False}

    def cb(ev, d):
        if ev == a2dp.CONNECTED:
            print("connected" if d[0] == 0 else "connect failed, status 0x%02x" % d[0])
            state["failed"] = d[0] != 0
        elif ev == a2dp.STREAMING:
            state["streaming"] = True
            print("streaming")
        elif ev == a2dp.SUSPENDED:
            state["streaming"] = False
            print("stream paused")
        elif ev == a2dp.DISCONNECTED:
            state["streaming"] = False
            state["failed"] = True
            print("speaker disconnected")

    a2dp.irq(cb)
    a2dp.connect(addr)
    t = time.ticks_ms()
    while not state["streaming"] and not state["failed"] and time.ticks_diff(time.ticks_ms(), t) < 20000:
        time.sleep_ms(50)
    return state


def main(test=False, addr=None):
    """addr: address (6 bytes) of a speaker that is already paired, e.g. handed over by the dashboard's Start synth.
    It is tried first without scanning, because a speaker that is paired stops showing up in scans."""
    ble = bluetooth.BLE()
    ble.active(True)
    synth = sp.Synth()
    midi = Midi(ble, NAME)
    btn = Pin(BUTTON, Pin.IN, Pin.PULL_UP)
    led = neopixel.NeoPixel(Pin(LED), 1)

    def show():
        r, g, b = COLORS[synth.inst % len(COLORS)]
        led[0] = (r // 8, g // 8, b // 8)
        led.write()

    def pick(step):
        synth.set_instrument(synth.inst + step)
        synth.all_off()
        synth.note_on(60, 100)                # audition the new instrument with a middle C
        print("Instrument:", sp.INSTRUMENTS[synth.inst][0])
        show()
    poll = select.poll()
    poll.register(sys.stdin, select.POLLIN)
    line = ""

    def serial_midi():
        """The dashboard's keyboard sends 'midi 1 <note> <vel>' / 'midi 0 <note> 0' lines over USB serial."""
        nonlocal line
        while poll.poll(0):
            ch = sys.stdin.read(1)
            if ch == "\n":
                w = line.split()
                line = ""
                if len(w) == 4 and w[0] == "midi":
                    try:
                        synth.handle(0x90 if w[1] == "1" else 0x80, int(w[2]), int(w[3]))
                    except ValueError:
                        pass
            elif len(line) < 40:
                line += ch

        return time.ticks_add(time.ticks_ms(), 400)

    show()
    print("BLE-MIDI: advertising as %r" % NAME)
    if addr:
        print("Reconnecting to %s without scanning..." % fmt(addr))
        state = connect(addr)
    else:
        state = {"streaming": False}
    while not state["streaming"]:
        if addr:
            print("Reconnect failed: put the speaker in pairing mode.")
        state = connect(find_speaker())
        if not state["streaming"]:
            print("Could not start streaming, retrying.")
    if test:
        a2dp.tone(440)
        time.sleep(2)
        a2dp.tone(0)
    # start-up chord so you know it works
    for n in (60, 64, 67):
        synth.note_on(n, 100)
    blk = sp.BLOCK * 4                    # bytes per upsampled block: BLOCK samples -> 2 x BLOCK samples x 2 bytes
    up = bytearray(blk)
    last = 0
    audition = time.ticks_add(time.ticks_ms(), 600)       # start-up chord length
    down = 0                                              # when the button went down (0 = up)
    print("Ready: play the piano page. Button: short press = next instrument, long press = previous.")
    try:
        while state["streaming"] or not state["failed"]:
            for status, d1, d2 in midi.messages():
                synth.handle(status, d1, d2)
            serial_midi()
            now = time.ticks_ms()
            if not btn.value():
                if not down:
                    down = now or 1
                elif time.ticks_diff(now, down) > 700 and down != -1:     # long press fires while still held
                    audition = pick(-1)
                    down = -1
            elif down:
                if down != -1:
                    audition = pick(1)
                down = 0
            if audition and time.ticks_diff(now, audition) > 0:
                audition = 0
                for n in (60, 64, 67):
                    synth.note_off(n)
            if state["streaming"]:
                while a2dp.level() < TARGET_BLOCKS * blk and a2dp.space() >= blk:
                    last = _up2(up, synth.block(), sp.BLOCK, last)
                    a2dp.write(up)
            time.sleep_ms(2)
    except KeyboardInterrupt:
        pass
    finally:
        a2dp.disconnect()
        ble.gap_advertise(None)


if __name__ == "__main__":
    main(test=len(sys.argv) > 1 and sys.argv[1] == "test")
