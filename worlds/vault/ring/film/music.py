"""The band: our own tune, played by strings of numbers. Drums, bass, a twanging guitar, five brass players and a music box."""
import re
import numpy as np

from sounds import RATE, band, boom, chance, driven, fades, far, full, glide, noise, ringing, seconds, swells
from story import BEAT, BEATEN, PIECES, STAMPED, WHOLE, moment

STEPS = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
TUNE = ('E4:.5 A4:.5 B4:.5 C5:1 B4:.5 A4:1', 'E5:1.5 D#5:.5 E5:1 C5:1', 'F5:.5 E5:.5 D5:.5 C5:1 A4:.5 F4:1', 'G#4:.5 B4:.5 D5:.5 F5:.5 E5:2')
ANSWER = ('A5:1.5 G5:.5 F5:.5 E5:.5 D5:1', 'G5:1.5 F5:.5 E5:.5 D5:.5 C5:1', 'F5:.5 D5:.5 B4:.5 A4:.5 G#4:.5 B4:.5 D5:.5 F5:.5', 'E5:1 E4:.5 E4:.5 E4:2')
WALK = dict(Am='A1 C2 D2 D#2 E2 D2 C2 E2', F='F1 A1 C2 D2 F2 D2 C2 A1', E='E1 G#1 B1 D2 E2 D2 B1 G#1', Dm='D2 F2 A2 F2 D2 C2 B1 A1', G='G1 B1 D2 F2 C2 E2 G2 C2')
CHORDS = dict(Am='A3 C4 E4 A4', F='F3 A3 C4 F4', E='E3 G#3 D4 E4', Dm='D3 F3 A3 D4', G='G3 B3 D4 G4')


def pitch(name, up=0):
    letter, sharp, octave = re.fullmatch('([A-G])(#?)([0-9])', name).groups()
    return 440 * 2 ** ((STEPS[letter] + bool(sharp) + 12 * int(octave) - 57 + up) / 12)


def plucked(high, length, bright=.5, half=.4):
    """A string: a short burst of noise that runs in a circle and loses its edge."""
    around = max(2, int(RATE / high))
    string = chance.uniform(-1, 1, around)
    string = bright * string + (1 - bright) * np.convolve(np.tile(string, 3), np.ones(9) / 9, 'same')[around:2 * around]
    rounds = []
    for _ in range(int(length * RATE) // around + 1):
        rounds.append(string)
        string = .5 * (string + np.roll(string, 1))
    whole = np.concatenate(rounds)[:int(length * RATE)]
    ends = np.minimum(1, (length - seconds(length)[:len(whole)]) / .02)
    return whole * fades(length, half)[:len(whole)] * ends


def guitar(high, length):
    long = length + .25
    clean = plucked(high, long, .9, .5)
    return driven(band(clean, 180, 5200) * (1 + .22 * np.sin(2 * np.pi * 7.5 * seconds(long))), 1.6)


def brass(high, length, soft=False):
    """Three players who do not quite agree on the note."""
    t = seconds(length + .06)
    shake = 1 + .006 * np.sin(2 * np.pi * 5.6 * t) * np.clip((t - .22) * 4, 0, 1)
    lip = 1 - .035 * np.exp(-t * 45)
    whole = sum(np.cumsum(high * d * shake * lip) / RATE % 1 * 2 - 1 for d in (.9955, 1, 1.0048))
    dark, open_ = band(whole, 90, 900), band(whole, 90, 1700 if soft else 4800)
    opens = np.clip(t / .045, 0, 1) * (.55 + .45 * np.exp(-t * 3))
    return (dark * (1 - opens) + open_ * opens) * np.clip(t / .018, 0, 1) * np.clip((length + .06 - t) / .06, 0, 1) / 3


def bell(high, length=1.6):
    t = seconds(length)
    return (np.sin(2 * np.pi * high * t) + .35 * np.sin(2 * np.pi * high * 3.01 * t) * fades(length, .06)) * fades(length, .24)


class Band:
    def __init__(self):
        self.sides = np.zeros((int((WHOLE + 3) * RATE), 2))

    def put(self, at, sound, strength=1., side=0.):
        """side: -1 is left, 1 is right."""
        i = int(at * RATE)
        sound = sound[:len(self.sides) - i]
        turn = (side + 1) * np.pi / 4
        self.sides[i:i + len(sound), 0] += sound * strength * np.cos(turn) * 1.41
        self.sides[i:i + len(sound), 1] += sound * strength * np.sin(turn) * 1.41

    # The drummer
    def kick(self, at, strength=.6):
        self.put(at, driven(glide(.3, 130, 46, .02) * fades(.3, .07), 2), strength)

    def snare(self, at, strength=.4):
        self.put(at, band(noise(.22), 900, 8000) * fades(.22, .035) * .5 + glide(.22, 230, 175, .02) * fades(.22, .03), strength, .1)

    def ride(self, at, strength=.09):
        self.put(at, band(ringing(.5, [3110, 4270, 5330, 6890], .1) + .7 * noise(.5) * fades(.5, .03), 3000, 15000), strength, .45)

    def crash(self, at, strength=.3):
        self.put(at, band(noise(2.2), 2200, 15000) * fades(2.2, .3), strength, -.35)

    def drum(self, at, high, strength=.5, side=0.):
        self.put(at, driven(glide(.6, high * 1.5, high, .03) * fades(.6, .11), 1.6), strength, side)

    def roll(self, begins, ends, high=62, strength=.4):
        """Kettle drums that grow."""
        at = begins
        while at < ends:
            self.drum(at, high, strength * (.2 + .8 * (at - begins) / (ends - begins)) * chance.uniform(.85, 1), -.2)
            at += .062

    def snap(self, at, strength=.35):
        self.put(at, far(band(noise(.06), 1300, 4200) * fades(.06, .006), .5), strength, chance.uniform(-.3, .3))

    def swing(self, at, loud=1.):
        """One bar."""
        for beat in range(4):
            self.ride(at + beat * BEAT, .10 * loud)
            if beat % 2:
                self.ride(at + (beat + .66) * BEAT, .07 * loud)
                self.snare(at + beat * BEAT, .38 * loud)
            else:
                self.kick(at + beat * BEAT, .55 * loud)
        self.kick(at + 2.66 * BEAT, .3 * loud)

    def fill(self, at):
        for k in range(8):
            self.drum(at + k * BEAT / 2, (190, 190, 150, 150, 118, 118, 92, 92)[k], .5, .6 - k * .17)
            self.snare(at + k * BEAT / 2, .16 + k * .03)

    # The others
    def walk(self, at, chord, up=0, each=1., notes=4, first=0, strength=.62):
        for k, name in enumerate(WALK[chord].split()[first:first + notes]):
            note = plucked(pitch(name, up), each * BEAT * 1.1, .35, .3)
            self.put(at + k * each * BEAT, driven(band(note, 35, 1100), 2.2), strength)

    def tune(self, at, bar, play, strength, up=0, side=0.):
        for note in bar.split():
            name, beats = note.split(':')
            self.put(at, play(pitch(name, up), float(beats) * BEAT), strength, side)
            at += float(beats) * BEAT

    def stab(self, at, chord, beats=.4, up=0, strength=.22):
        for k, name in enumerate(CHORDS[chord].split()):
            self.put(at, brass(pitch(name, up), beats * BEAT), strength, -.6 + k * .4)


def opening(b, at):
    b.roll(at, at + 8 * BEAT)
    for k, (chord, beats) in enumerate((('Am', 1.5), ('F', .5), ('Dm', 2), ('E', 4))):
        b.stab(at + (0, 1.5, 2, 4)[k] * BEAT, chord, beats, strength=.26)
    b.crash(at)
    b.crash(at + 8 * BEAT)
    for bar in (2, 3):
        b.walk(at + bar * 4 * BEAT, 'Am', first=4 * (bar % 2))
        for beat in range(4):
            b.ride(at + (bar * 4 + beat) * BEAT)
        b.snap(at + (bar * 4 + 1) * BEAT)
        b.snap(at + (bar * 4 + 3) * BEAT)
    b.fill(at + 12 * BEAT)


def contestants(b, at):
    """Everybody gets one stroke of the whole band and then only drums and bass, so that one hears the name."""
    for k, chord in enumerate(('Am', 'F', 'Dm', 'E')):
        here = at + 20 * k * BEAT
        b.crash(here, .22)
        b.stab(here, chord, .5, strength=.28)
        b.stab(here + .75 * BEAT, chord, .3, strength=.24)
        for bar in range(5):
            b.swing(here + bar * 4 * BEAT, .8)
            b.walk(here + bar * 4 * BEAT, chord, first=4 * (bar % 2))
        b.stab(here + 18.5 * BEAT, chord, .4, strength=.2)
        b.stab(here + 19.25 * BEAT, chord, .4, strength=.24)


def fight(b, at):
    chords = ('Am', 'Am', 'F', 'E', 'Dm', 'G', 'Dm', 'E')
    bars = int((BEATEN - PIECES['fight'].begins) / BEAT / 4)
    b.crash(at)
    for bar in range(bars):
        here, chord = at + bar * 4 * BEAT, chords[bar % 8]
        up = 3 if bar >= 16 else 0
        b.swing(here)
        b.walk(here, chord, up, first=4 * (bar % 2) if chord in ('Am',) else 0)
        if bar % 8 == 7:
            b.fill(here)
        if bar >= 2:
            lead = (TUNE + ANSWER)[(bar - 2) % 8]
            b.tune(here, lead, guitar, .42, up, -.25)
            if bar >= 10:
                b.tune(here, lead, brass, .17, up - 12, .35)
        chord_now = chord
        for beat in ((1.5, 3) if bar % 2 else (0, 2.5)):
            b.stab(here + beat * BEAT, chord_now, .35, up, .13 if bar < 10 else .18)
    down = moment('fight', BEATEN)
    b.stab(down, 'E', 3, 3, .3)
    b.crash(down, .4)
    blow = moment('fight', STAMPED)
    b.roll(down + 1.2, blow - .06, 55, .5)
    beat = down + 1.2
    while beat < blow - 1.2:
        b.put(beat, plucked(pitch('E2', 3), .5, .3, .2), .5)
        b.put(beat, brass(pitch('E3', 3), .09, True), .14)
        beat += BEAT
    for k in range(5):                                                      # they climb while the stamp comes down
        b.stab(blow - 1.0 + k * .19, 'E', .4, k, .1 + .03 * k)
    grave = blow + 2.4
    for k, name in enumerate(('A2', 'E2', 'F2', 'E2', 'A1')):               # a very small funeral
        b.put(grave + k * 2 * BEAT, brass(pitch(name), 1.7 * BEAT, True), .3, .2)
        b.put(grave + k * 2 * BEAT, plucked(pitch(name) / 2, 1.8 * BEAT, .3, .4), .5)


def creeps(b, at, bars, up=0):
    """On tiptoe: a slow bass, snapping fingers and one muted trumpet that knows more than we do."""
    for bar in range(bars):
        here = at + bar * 4 * BEAT
        b.walk(here, ('Am', 'F', 'Dm', 'E')[bar % 4], up, each=2, notes=2, strength=.6)
        b.put(here + 3.5 * BEAT, plucked(pitch('E2', up), .4, .3, .2), .35)
        b.snap(here + 1 * BEAT)
        b.snap(here + 3 * BEAT)
        for beat in (0, 1, 1.66, 2, 3, 3.66):
            b.ride(here + beat * BEAT, .05)
    for bar, notes in ((1, 'C5:.5 B4:.5 A4:1'), (3, 'G#4:.5 B4:.5 E4:1')):
        b.tune(at + (bar * 4 + 1.5) * BEAT, notes, lambda high, long: brass(high, long, True), .2, up, .4)


def nursery(b, at, wakes):
    creeps(b, at, 2, 1)
    for k, bar in enumerate(TUNE[:3]):                                      # the same tune, for somebody much younger
        b.tune(wakes + k * 4 * BEAT, bar, lambda high, long: bell(high), .26, 12, .2 - .2 * k)
        b.put(wakes + k * 4 * BEAT, bell(pitch(('A4', 'C5', 'F4')[k])), .2)
        b.put(wakes + (k * 4 + 2) * BEAT, bell(pitch(('E5', 'A4', 'C5')[k])), .14)


def goodbye(b, at):
    for bar in range(4):
        b.swing(at + bar * 4 * BEAT)
        b.walk(at + bar * 4 * BEAT, ('Am', 'Am', 'F', 'E')[bar])
        b.tune(at + bar * 4 * BEAT, TUNE[bar], brass, .2, 0, .3)
        b.tune(at + bar * 4 * BEAT, TUNE[bar], guitar, .36, 0, -.3)
    b.crash(at)
    b.stab(at + 16 * BEAT, 'E', 1.5, strength=.24)
    for name in ('A1', 'E2', 'A2', 'C3', 'B3'):                             # the last word belongs to the guitar
        b.put(at + 21.5 * BEAT, plucked(pitch(name), 3, .8, .9), .32)
    b.put(at + 21.5 * BEAT, boom(2.4), .35)


def play():
    b = Band()
    opening(b, PIECES['opening'].at)
    contestants(b, PIECES['agnes'].at)
    fight(b, PIECES['fight'].at)
    creeps(b, PIECES['hotwater'].at, 6)
    creeps(b, PIECES['claim'].at, 6, 2)
    nursery(b, PIECES['childhood'].at, moment('childhood', 7.3))
    goodbye(b, PIECES['goodbye'].at)
    room = np.stack([far(b.sides[:, side], .22, .9)[:len(b.sides)] for side in (0, 1)], 1)
    return np.tanh(room * .9)
