# BLE-MIDI speaker for the M5Stack StickS3: the board advertises as a Bluetooth MIDI device, synthesises every note it
# receives (4-voice polyphony) and streams it as I2S audio to a digital amplifier (e.g. MAX98357A) driving a speaker.
# The amp is powered from the Grove port's 5 V.
#
#   Grove cable:  red 5 V -> amp VIN | black GND -> amp GND | yellow G9 -> amp DIN | white G10 -> amp BCLK
#   Header pin:   G1 -> amp LRC     (I2S needs three signals; the Grove port only has two)
#   Needs the m5 folder from ../sticks3 on the board (PMIC library that gates the Grove 5 V rail):
#       mpremote cp -r ../sticks3/m5 :
#
# Run:   mpremote run speaker.py          (stop with Ctrl-C)
# Boot:  mpremote cp speaker.py :main.py
#
# Plays from anything that sends BLE-MIDI: ../piano/index.html, macOS Audio MIDI Setup -> Bluetooth, iOS synth apps, a DAW.
# Understands Note On/Off, Program Change (9 instruments), a drum kit on channel 10, CC7 volume, CC120/123 all-off, pitch bend (+/- 2 semitones).
# BtnA / BtnB on the stick step through the instruments too.

import time
import math
import random
import array
import bluetooth
import binascii
import micropython
from machine import Pin, I2S

NAME = "StickS3 Speaker"     # BLE-MIDI device name
PIN_DIN = 9                  # Grove yellow  (SDA)
PIN_BCLK = 10                # Grove white   (SCL)
PIN_LRC = 1                  # Hat2-Bus header, free pin
SCREEN = True                # show instructions and status on the StickS3 LCD
GROVE_5V = True              # power the amp from the Grove port (PMIC rail, off at every boot)
RATE = 22050                 # sample rate
BLOCK = 256                  # samples per mixing block (about 12 ms)
VOICES = 4                   # melodic voices
DRUMV = 4                    # extra voices reserved for the drum kit (MIDI channel 10)
TOTAL = VOICES + DRUMV

_MIDI_SVC = "03B80E5A-EDE8-4B33-A751-6CE34EC4C700"
_MIDI_CHR = "7772E5DB-3868-4112-A1A9-F2669D106BF3"


# ---------------------------------------------------------------- BLE-MIDI packet parser
def parse_blemidi(pkt):
    """Turn one BLE-MIDI packet into a list of (status, data1, data2) tuples.

    Packet = header byte (bit 7 set) then, for each message, a timestamp byte (bit 7 set) and a MIDI message.
    A status byte can be omitted (running status) and several messages can follow one timestamp."""
    out = []
    n = len(pkt)
    i = 1                                    # skip the header (timestamp high bits)
    status = 0
    while i < n:
        if pkt[i] & 0x80:                    # a timestamp-low byte...
            i += 1
            if i >= n:
                break
            if pkt[i] & 0x80:                # ...followed by a status byte
                status = pkt[i]
                i += 1
            # else: running status, the data bytes follow directly
        if status == 0xF0:                   # SysEx: skip to the end
            while i < n and pkt[i] != 0xF7:
                i += 1
            i += 1
            status = 0
            continue
        if status < 0x80 or status >= 0xF0:  # system real-time / common: no data bytes we care about
            i += 1 if status == 0 else 0
            status = 0
            continue
        need = 1 if (status & 0xF0) in (0xC0, 0xD0) else 2
        if i + need > n:
            break
        d1 = pkt[i]
        d2 = pkt[i + 1] if need == 2 else 0
        i += need
        out.append((status, d1, d2))
    return out


# ---------------------------------------------------------------- instruments
# Each instrument = one waveform (a stack of harmonics) + a volume envelope.
#   name, harmonic amplitudes (1st, 2nd, 3rd...), attack blocks, decay per block while held (x), floor, release blocks, gain
# One block is about 12 ms: attack 12 = 140 ms; decay 0.985 = the level halves in about 0.55 s.
INSTRUMENTS = (
    ("Piano",   (1, .6, .35, .2, .12, .07),                     0, 0.985, 0.05, 8,  0.8),
    ("Bells",   (1, 0, .5, .7, 0, .3, 0, .2),                   0, 0.990, 0.0,  20, 0.6),
    ("Organ",   (1, .8, .6, .5, .3, .2, .1),                    0, 1.0,   1.0,  3,  0.6),
    ("Pluck",   (1, .7, .5, .4, .25, .15, .1),                  0, 0.975, 0.0,  6,  0.8),
    ("Bass",    (1, .5, .2, .1),                                0, 0.990, 0.5,  6,  1.0),
    ("Strings", (1, .5, .33, .25, .2, .17, .14, .12, .11, .1),  12, 1.0,  1.0,  20, 0.6),
    ("Brass",   (1, .9, .7, .6, .5, .35, .25, .15),             4, 1.0,   1.0,  8,  0.5),
    ("Flute",   (1, .15, .05),                                  6, 1.0,   1.0,  8,  0.9),
    ("Synth",   (1, 0, .33, 0, .2, 0, .14, 0, .11, 0, .09),     0, 1.0,   1.0,  5,  0.5),
)
N_INST = len(INSTRUMENTS)
# General MIDI program number -> instrument (programs come in families of 8)
_FAMILY = (0, 1, 2, 3, 4, 5, 5, 6, 6, 7, 8, 5, 8, 3, 1, 8)      # indexed by program // 8 (the 16 GM families)


def instrument_for_program(prog):
    return _FAMILY[(prog & 127) >> 3]


T_SINE, T_NOISE, T_HAT = N_INST, N_INST + 1, N_INST + 2      # extra tables for the drums: sine, white noise, bright noise


def _build_table():
    # Compact float arrays (4 bytes per value) instead of lists of boxed floats: the tables must also fit on a Pico W.
    sine = array.array("f", (math.sin(2 * math.pi * i / 1024) for i in range(1024)))
    t = array.array("h", bytes(2 * 1024 * (N_INST + 3)))
    for k, inst in enumerate(INSTRUMENTS):
        harm = [(h, a) for h, a in enumerate(inst[1], 1) if a]
        wave = array.array("f", (sum(a * sine[(h * i) & 1023] for h, a in harm) for i in range(1024)))
        peak = max(abs(x) for x in wave) or 1
        for i in range(1024):
            t[k * 1024 + i] = int(9000 * wave[i] / peak)
        del wave
    random.seed(7)
    white = array.array("h", (random.getrandbits(15) - 16384 for _ in range(1024)))
    bright = array.array("h", (white[i] - white[i - 1] for i in range(1024)))     # first difference: removes the low end
    bpeak = max(abs(x) for x in bright)
    for i in range(1024):
        t[T_SINE * 1024 + i] = int(9000 * sine[i])
        t[T_NOISE * 1024 + i] = int(9000 * white[i] / 16384)
        t[T_HAT * 1024 + i] = int(9000 * bright[i] / bpeak)
    return t


TABLE = _build_table()


# ---------------------------------------------------------------- drum kit (General MIDI percussion, channel 10)
# A drum sound is one or two components: (table, start, end, decay per block, gain, sweep per block)
#   sine component:  start / end are frequencies in Hz, sliding from start to end (the "thump" of a kick or tom)
#   noise component: start / end are the read speed through the noise table (1.0 = every sample)
# One block is about 12 ms, so a decay of 0.93 per block halves the level in about 110 ms.
def _tom(f):
    return ((T_SINE, f * 1.6, f, 0.93, 0.9, 0.82),)


_KICK = ((T_SINE, 150, 48, 0.93, 1.0, 0.80), (T_NOISE, 0.5, 0.5, 0.6, 0.25, 1.0))
_SNARE = ((T_NOISE, 1.0, 1.0, 0.88, 0.7, 1.0), (T_SINE, 200, 170, 0.87, 0.6, 0.92))
_SIDE = ((T_SINE, 400, 400, 0.6, 0.6, 1.0), (T_NOISE, 1.0, 1.0, 0.6, 0.3, 1.0))
_CLAP = ((T_NOISE, 0.8, 0.8, 0.86, 0.8, 1.0),)
_HAT = ((T_HAT, 1.0, 1.0, 0.68, 0.6, 1.0),)
_OPEN = ((T_HAT, 1.0, 1.0, 0.93, 0.5, 1.0),)
_CRASH = ((T_HAT, 1.0, 1.0, 0.985, 0.55, 1.0), (T_NOISE, 1.3, 1.3, 0.95, 0.15, 1.0))
_RIDE = ((T_HAT, 1.0, 1.0, 0.97, 0.35, 1.0), (T_SINE, 3300, 3300, 0.95, 0.2, 1.0))
_TAMB = ((T_HAT, 1.0, 1.0, 0.9, 0.55, 1.0),)
_COW = ((T_SINE, 560, 560, 0.93, 0.5, 1.0), (T_SINE, 845, 845, 0.93, 0.4, 1.0))
DRUMS = {
    35: _KICK, 36: _KICK, 37: _SIDE, 38: _SNARE, 39: _CLAP, 40: _SNARE,
    41: _tom(80), 43: _tom(100), 45: _tom(125), 47: _tom(155), 48: _tom(190), 50: _tom(230),
    42: _HAT, 44: _HAT, 46: _OPEN, 49: _CRASH, 57: _CRASH, 51: _RIDE, 59: _RIDE, 53: _RIDE,
    54: _TAMB, 56: _COW,
}
_NO_COMP = (0, 0, 0, 1.0, 0.0, 1.0)


# ---------------------------------------------------------------- synth
@micropython.viper
def _mix(buf: ptr16, n: int, table: ptr16, offs: ptr32, phases: ptr32, incs: ptr32, amps: ptr32, nv: int):
    for i in range(n):
        acc = 0
        for v in range(nv):
            a = int(amps[v])
            if a:
                p = int(phases[v])
                s = int(table[int(offs[v]) + ((p >> 22) & 1023)])
                if s >= 32768:
                    s -= 65536
                acc += (s * a) >> 8
                phases[v] = p + int(incs[v])
        if acc > 32767:
            acc = 32767
        elif acc < -32768:
            acc = -32768
        buf[i] = acc


class Synth:
    def __init__(self):
        self.phases = array.array("i", [0] * TOTAL)
        self.incs = array.array("i", [0] * TOTAL)
        self.amps = array.array("i", [0] * TOTAL)        # output level 0..256, recomputed each block
        self.offs = array.array("i", [0] * TOTAL)        # start of this voice's waveform in TABLE
        self.dc = [_NO_COMP] * DRUMV                     # drum voices (mixer slots VOICES..TOTAL-1): component,
        self.dl = [0.0] * DRUMV                          #   level,
        self.df = [0.0] * DRUMV                          #   current start/end value,
        self.dv = [0.0] * DRUMV                          #   velocity,
        self.da = [0] * DRUMV                            #   age
        self.note = [-1] * VOICES                        # -1 = free / released, else the MIDI note held
        self.vi = [0] * VOICES                           # instrument each voice was started with
        self.lvl = [0.0] * VOICES                        # envelope level 0..1
        self.att = [False] * VOICES                      # still in the attack ramp
        self.vel = [0.0] * VOICES
        self.age = [0] * VOICES
        self.clock = 0
        self.volume = 1.0
        self.bend = 0.0
        self.inst = 0
        self.buf = bytearray(BLOCK * 2)

    def set_instrument(self, k):
        self.inst = k % N_INST

    def _inc(self, note):
        f = 440 * 2 ** ((note + self.bend - 69) / 12)
        return int(f * 4294967296 / RATE)

    def note_on(self, note, vel):
        if vel == 0:
            return self.note_off(note)
        self.clock += 1
        v = -1
        for i in range(VOICES):                          # same note again, else a free voice, else steal the oldest
            if self.note[i] == note:
                v = i
                break
        if v < 0:
            for i in range(VOICES):
                if self.note[i] < 0 and self.amps[i] == 0:
                    v = i
                    break
        if v < 0:
            v = min(range(VOICES), key=lambda i: self.age[i])
        if self.amps[v] == 0:
            self.phases[v] = 0
        k = self.inst
        self.note[v] = note
        self.vi[v] = k
        self.offs[v] = k * 1024
        self.age[v] = self.clock
        self.incs[v] = self._inc(note)
        self.vel[v] = 0.3 + 0.7 * vel / 127
        self.att[v] = INSTRUMENTS[k][2] > 0              # attack blocks > 0
        self.lvl[v] = 0.0 if self.att[v] else 1.0

    @staticmethod
    def _dinc(table, f):
        return int(f * 4294967296 / RATE) if table == T_SINE else int(f * 4194304)

    def drum(self, note, vel):
        self.clock += 1
        for c in DRUMS.get(note) or _HAT:
            d = -1
            for j in range(DRUMV):
                if self.dl[j] == 0:
                    d = j
                    break
            if d < 0:
                d = min(range(DRUMV), key=lambda j: self.da[j])
            v = VOICES + d
            self.dc[d], self.dl[d], self.df[d], self.da[d] = c, 1.0, c[1], self.clock
            self.dv[d] = 0.3 + 0.7 * vel / 127
            self.offs[v] = c[0] * 1024
            self.phases[v] = (((note * 7919) << 20) & 0x7FFFFFFF)  # a different noise start for each drum
            self.incs[v] = self._dinc(c[0], c[1])

    def note_off(self, note):
        for i in range(VOICES):
            if self.note[i] == note:
                self.note[i] = -1

    def all_off(self):
        for i in range(VOICES):
            self.note[i] = -1

    def handle(self, status, d1, d2):
        kind = status & 0xF0
        if status & 0x0F == 9 and kind in (0x80, 0x90, 0xC0):    # channel 10 is the drum kit
            if kind == 0x90 and d2:
                self.drum(d1, d2)                                # drums are one-shots: note-off is ignored
            return
        if kind == 0x90:
            self.note_on(d1, d2)
        elif kind == 0x80:
            self.note_off(d1)
        elif kind == 0xC0:
            self.set_instrument(instrument_for_program(d1))
        elif kind == 0xB0:
            if d1 == 7:
                self.volume = d2 / 127
            elif d1 in (120, 123):
                self.all_off()
        elif kind == 0xE0:
            self.bend = ((d2 << 7 | d1) - 8192) / 8192 * 2
            for i in range(VOICES):
                if self.note[i] >= 0:
                    self.incs[i] = self._inc(self.note[i])

    def block(self):
        """Advance each voice's envelope one step, then mix one block of audio into self.buf and return it."""
        for i in range(VOICES):
            _, _, attack, decay, floor, release, gain = INSTRUMENTS[self.vi[i]]
            lv = self.lvl[i]
            if self.note[i] >= 0:
                if self.att[i]:
                    lv += 1 / attack
                    if lv >= 1:
                        lv = 1.0
                        self.att[i] = False
                else:
                    lv *= decay
                    if lv < floor:
                        lv = floor
            else:
                lv -= 1 / release
                if lv < 0:
                    lv = 0.0
            self.lvl[i] = lv
            self.amps[i] = int(256 * lv * self.vel[i] * self.volume * gain)
        for d in range(DRUMV):
            lv = self.dl[d]
            c = self.dc[d]
            if lv:
                lv *= c[3]
                if lv < 0.004:
                    lv = 0.0
                f = c[2] + (self.df[d] - c[2]) * c[5]
                self.df[d] = f
                self.incs[VOICES + d] = self._dinc(c[0], f)
            self.dl[d] = lv
            self.amps[VOICES + d] = int(256 * lv * self.dv[d] * self.volume * c[4])
        _mix(self.buf, BLOCK, TABLE, self.offs, self.phases, self.incs, self.amps, TOTAL)
        return self.buf


# ---------------------------------------------------------------- BLE-MIDI peripheral
class BleMidi:
    def __init__(self, name):
        self.queue = []
        self.conns = set()
        self.ble = bluetooth.BLE()
        self.ble.active(False)
        self.ble.active(True)
        self.ble.irq(self._irq)
        svc = bluetooth.UUID(_MIDI_SVC)
        chr_ = (bluetooth.UUID(_MIDI_CHR),
                bluetooth.FLAG_READ | bluetooth.FLAG_WRITE | bluetooth.FLAG_WRITE_NO_RESPONSE | bluetooth.FLAG_NOTIFY)
        ((self.handle,),) = self.ble.gatts_register_services(((svc, (chr_,)),))
        nb = name.encode()
        self.adv = bytes([2, 1, 6, len(nb) + 1, 9]) + nb
        self.rsp = bytes([17, 7]) + bytes(reversed(binascii.unhexlify(_MIDI_SVC.replace("-", ""))))
        self._advertise()

    def _advertise(self):
        self.ble.gap_advertise(100000, self.adv, resp_data=self.rsp)

    def _irq(self, ev, data):
        if ev == 1:                                  # central connected
            self.conns.add(data[0])
            print("connected")
        elif ev == 2:                                # central disconnected
            self.conns.discard(data[0])
            print("disconnected, advertising again")
            self._advertise()
        elif ev == 3:                                # write to our characteristic
            if len(self.queue) < 64:
                self.queue.append(bytes(self.ble.gatts_read(data[1])))

    def messages(self):
        while self.queue:
            for m in parse_blemidi(self.queue.pop(0)):
                yield m


# ---------------------------------------------------------------- screen
CYAN, WHITE, GREEN, YELLOW, GRAY, BLACK, ORANGE = 0x07FF, 0xFFFF, 0x07E0, 0xFFE0, 0x8410, 0x0000, 0xFD20
NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# (key, y, text, colour, scale); text is padded to the screen width so a redraw wipes the old text
SCREEN_WAIT = (
    ("t1", 6, "SPEAKER", CYAN, 2),
    ("t2", 26, "BLE-MIDI", CYAN, 2),
    ("a1", 56, "Waiting for", WHITE, 1), ("a2", 68, "Bluetooth...", WHITE, 1),
    ("b0", 92, "ON YOUR COMPUTER", YELLOW, 1),
    ("b1", 108, "1 Run a server in", WHITE, 1), ("b2", 120, "  the repo folder:", WHITE, 1),
    ("b3", 132, "  python3 -m", GRAY, 1), ("b4", 144, "  http.server", GRAY, 1),
    ("c1", 162, "2 Chrome: open", WHITE, 1), ("c2", 174, "  localhost:8000", WHITE, 1), ("c3", 186, "  /piano/", WHITE, 1),
    ("d1", 204, "3 Click 'Send", WHITE, 1), ("d2", 216, "  notes to a", WHITE, 1), ("d3", 228, "  speaker'", WHITE, 1),
)
SCREEN_LINK = (
    ("t1", 6, "SPEAKER", CYAN, 2),
    ("t2", 26, "LINKED", GREEN, 2),
    ("a1", 56, "Play the keys on", WHITE, 1), ("a2", 68, "the piano page.", WHITE, 1),
    ("a3", 84, "Tick 'mute this", GRAY, 1), ("a4", 96, "page's sound' to", GRAY, 1), ("a5", 108, "hear only me.", GRAY, 1),
    ("n0", 132, "NOTE", YELLOW, 1),
    ("n5", 226, "BtnA/B: change", GRAY, 1),
)


class Screen:
    """Draws a few characters per call, so the (slow) LCD never starves the audio."""

    def __init__(self):
        self.d = None
        if SCREEN:
            try:
                from m5.m5_display import Display
                self.d = Display()
            except Exception as e:
                print("no screen:", e)
        self.mode = None
        self.queue = []
        self.shown = {}

    def mode_set(self, mode, lines):
        if self.d is None or mode == self.mode:
            return
        self.mode = mode
        self.shown = {}
        self.queue = [("fill",)]
        for k, y, text, col, sc in lines:
            self.put(k, 4, y, text, col, sc)

    def put(self, key, x, y, text, col, scale):
        if self.d is None or self.shown.get(key) == text:
            return
        self.shown[key] = text
        self.queue = [q for q in self.queue if q[0] != key]
        width = (self.d.WIDTH - x) // (8 * scale + 2)
        self.queue.append((key, x, y, text[:width] + " " * (width - len(text)), col, scale))

    def step(self, silent):
        """Draw one chunk: up to 8 characters when silent, 2 while notes play."""
        if self.d is None or not self.queue:
            return
        q = self.queue[0]
        if q[0] == "fill":
            if silent:                           # a full-screen fill takes about 50 ms, longer than the audio buffer
                self.d.fill(BLACK)
                self.queue.pop(0)
            return
        key, x, y, text, col, scale = q
        n = 8 if silent else 2
        self.d.draw_text(x, y, text[:n], col, BLACK, scale=scale)
        if len(text) > n:
            self.queue[0] = (key, x + n * (8 * scale + 2), y, text[n:], col, scale)
        else:
            self.queue.pop(0)


def note_name(n):
    return "%s%d" % (NOTE_NAMES[n % 12], n // 12 - 1)


# ---------------------------------------------------------------- main
def main():
    if GROVE_5V:
        from m5 import m5_power
        m5_power.power_on_grove_5v()             # PMIC rails reset on every boot, so switch it on each run
        time.sleep_ms(150)
    synth = Synth()
    i2s = I2S(0, sck=Pin(PIN_BCLK), ws=Pin(PIN_LRC), sd=Pin(PIN_DIN), mode=I2S.TX, bits=16,
              format=I2S.MONO, rate=RATE, ibuf=2048)
    screen = Screen()
    screen.mode_set("wait", SCREEN_WAIT)
    midi = BleMidi(NAME)
    last = "--"
    try:
        from m5.m5_buttons import Buttons
        btns = Buttons()
    except Exception as e:
        print("no buttons:", e)
        btns = None
    was = (False, False)
    audition = 0
    print("Advertising as %r. I2S: DIN G%d, BCLK G%d, LRC G%d" % (NAME, PIN_DIN, PIN_BCLK, PIN_LRC))

    def play_blocks(ms):
        for _ in range(ms * RATE // 1000 // BLOCK + 1):
            i2s.write(synth.block())

    try:
        while screen.queue:                      # draw the opening screen before any audio
            screen.step(True)
        for n in (60, 64, 67, 72):               # start-up arpeggio: proves the amp and speaker work
            synth.note_on(n, 100)
            play_blocks(100)
            synth.note_off(n)
        while True:
            for status, d1, d2 in midi.messages():
                synth.handle(status, d1, d2)
                if status & 0xF0 == 0x90 and d2:
                    last = "DRUM" if status & 0x0F == 9 else note_name(d1)
            if btns is not None:
                a, b = btns.a.is_pressed(), btns.b.is_pressed()
                if (a and not was[0]) or (b and not was[1]):
                    synth.set_instrument(synth.inst + (1 if a else -1))
                    synth.all_off()
                    synth.note_on(60, 100)           # audition the new instrument with a middle C
                    audition = time.ticks_add(time.ticks_ms(), 400)
                was = (a, b)
            if audition and time.ticks_diff(time.ticks_ms(), audition) > 0:
                synth.note_off(60)
                audition = 0
            linked = bool(midi.conns)
            screen.mode_set("link" if linked else "wait", SCREEN_LINK if linked else SCREEN_WAIT)
            if linked:
                nv = sum(1 for n in synth.note if n >= 0)
                screen.put("n1", 4, 144, last, ORANGE, 3)
                screen.put("n2", 4, 176, "voices %d" % nv, WHITE, 1)
                screen.put("n3", 4, 190, "volume %d%%" % int(synth.volume * 100), WHITE, 1)
                screen.put("n4", 4, 206, INSTRUMENTS[synth.inst][0], CYAN, 2)
            screen.step(not any(synth.amps))
            i2s.write(synth.block())             # blocks until the I2S buffer has room, which paces the loop
    except KeyboardInterrupt:
        pass
    finally:
        i2s.deinit()
        midi.ble.gap_advertise(None)


if __name__ == "__main__":      # importable (the Pico W A2DP version reuses the synth)
    main()
