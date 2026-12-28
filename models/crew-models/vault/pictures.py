"""Draws the flat things of the overseer's film: the note, the sheet behind the water chip, the map and the terminal's text.

    python pictures.py [note] [sheet] [map] [terminal]
"""
import os
import sys

from pen import *

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')


def paper(wide, high, tone, seed, stain=.5):
    """Old paper: cloudy, freckled, browner toward its edges, with creases where it was folded."""
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    edge = np.minimum(np.minimum(x, wide - x), np.minimum(y, high - y)) / min(wide, high)
    broad, fine = cloud(wide, high, wide / 3, seed), cloud(wide, high, 9, seed + 1, 3)
    base = np.ones((high, wide, 3), np.float32) * np.array(tone, np.float32)
    base *= (1 + .035 * broad + .018 * fine)[..., None]
    brown = np.clip(.55 * np.exp(-edge / .035) + stain * np.clip(broad * .5 - .35, 0, 1) + .25 * np.exp(-edge / .15), 0, 1)
    base = mix(base, np.array(tone) * (.70, .56, .38), brown)
    freckles = np.clip(cloud(wide, high, 14, seed + 2, 2) - 3.0, 0, 1)
    return mix(base, np.array(tone) * (.55, .40, .25), freckles)


def crease(picture, at, along, seed):
    """A fold: a dark thread beside a light one."""
    high, wide = picture.shape[:2]
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    far = (y if along == 'x' else x) - at - 2.5 * cloud(wide, high, 160, seed, 2)
    picture *= (1 - .16 * np.exp(-(far / 2.2) ** 2) + .10 * np.exp(-((far - 5) / 3) ** 2) - .05 * np.exp(-(far / 30) ** 2))[..., None]


def note():
    wide, high = 1024, 1360
    page = paper(wide, high, (.86, .80, .64), 11, .55)
    for k, at in enumerate((452, 905)):
        crease(page, at, 'x', 30 + k)
    print_, rules = Sheet(wide, high, 2), Sheet(wide, high, 3)
    print_.write('VAULT 13', (92, 158), 54, 10, gap=.34)
    print_.write('OFFICE OF THE OVERSEER', (92, 212), 24, 4, gap=.36)
    print_.line([(92, 240), (932, 240)], 6)
    print_.line([(92, 251), (932, 251)], 2)
    print_.write('KEEP DRY. PAPER IS RATIONED.', (92, 1296), 19, 3, gap=.36)
    for y in range(372, 1230, 118):
        rules.line([(92, y), (932, y)], 1.6)
    hand = Sheet(wide, high, 8)
    pen = dict(wide=9.5, hurry=1., slant=.16, press=.55, gap=.27)
    hand.write('BRING US A', (128, 482), 92, climb=.03, **pen)
    hand.write('WATER CHIP.', (120, 610), 98, climb=.045, **pen)
    hand.write('THE TANKS LAST', (112, 786), 76, climb=.03, **{**pen, 'wide': 8.5})
    end = hand.write('150 DAYS', (196, 950), 118, climb=.035, **{**pen, 'wide': 12})
    for k in range(2):
        hand.line([(184 + 20 * k, 1000 + 20 * k), (430, 984 + 17 * k), (end - 20 - 46 * k, 966 + 24 * k)], 9 - 2 * k, 255, True, .5)
    hand.write('NOT ONE MORE.', (300, 1148), 66, climb=.05, **{**pen, 'wide': 7.5})
    page = mix(page, (.42, .50, .55), rules.done() * .45)
    page = mix(page, (.13, .19, .30), print_.done() * np.clip(.80 + .10 * cloud(wide, high, 7, 5, 2), .4, .95))
    ink = hand.done()
    soaked = np.asarray(Image.fromarray(ink).resize((wide // 3, high // 3), Image.BILINEAR).resize((wide, high), Image.BICUBIC))
    page = mix(page, (.30, .27, .24), np.clip(soaked * .5, 0, 1))
    page = mix(page, (.045, .045, .075), ink * np.clip(.90 + .06 * cloud(wide, high, 24, 6, 3), .6, 1))
    # The rim is torn and worn, so it carries its own transparency.
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    ragged = cloud(wide, high, 60, 40, 5) * 3.2
    top = y - 16 - ragged * 1.8 - 5 * np.abs(np.sin(x / 13))
    rim = np.minimum(np.minimum(x - 8 - ragged, wide - 8 - x - ragged), np.minimum(top, high - 10 - y - ragged))
    corner = (x + y * .8 - (wide + high * .8 - 118) + ragged * 5) * -1
    alpha = np.clip(np.minimum(rim, corner) / 2, 0, 1)
    page = mix(page, (.93, .90, .80), np.exp(-np.clip(np.minimum(rim, corner), 0, 99) / 4) * .5)
    store(np.dstack([page, alpha]), f'{OUT}/overseer_note.png')


class Plan(Sheet):
    """The signs of a circuit drawing."""

    def wire(self, *points, wide=3.2):
        self.line(points, wide)

    def joint(self, at):
        self.dot(at, 6.5)

    def label(self, words, at, high=21, **more):
        self.write(words, at, high, 2.6, slant=.12, gap=.27, hurry=.25, **more)

    def coil(self, at, turns, r=11, side=1):
        """A winding that runs down from a place."""
        for k in range(turns):
            a = np.linspace(-np.pi / 2, np.pi / 2, 12)
            self.line(np.c_[at[0] + side * r * 1.25 * np.cos(a), at[1] + r + 2 * r * k + r * np.sin(a)], 3)
        return at[0], at[1] + 2 * r * turns

    def resistor(self, a, b):
        a, b = np.array(a, float), np.array(b, float)
        way = (b - a) / np.hypot(*(b - a))
        side, m = np.array([-way[1], way[0]]), (a + b) / 2
        self.line([a, m - way * 28], 3.2)
        self.line([m - way * 28] + [m + way * (-24 + 9.6 * k) + side * (11 if k % 2 else -11) for k in range(6)] + [m + way * 28], 3)
        self.line([m + way * 28, b], 3.2)

    def plates(self, a, b):
        """A condenser between two places."""
        a, b = np.array(a, float), np.array(b, float)
        way = (b - a) / np.hypot(*(b - a))
        side, m = np.array([-way[1], way[0]]), (a + b) / 2
        self.line([a, m - way * 6], 3.2)
        self.line([m + way * 6, b], 3.2)
        self.line([m - way * 6 - side * 19, m - way * 6 + side * 19], 4)
        self.line([m + way * 13 - side * 19, m + way * 6, m + way * 13 + side * 19], 4, smooth=True)

    def ground(self, at):
        x, y = at
        self.line([(x, y), (x, y + 16)], 3.2)
        for k in range(4):
            self.line([(x - 19 + 5.5 * k, y + 16 + 7 * k), (x + 19 - 5.5 * k, y + 16 + 7 * k)], 3)

    def valve(self, at, name, r=66):
        """A valve with its plate, two grids, cathode and heater. Gives where its wires leave."""
        x, y = at
        self.ring(at, r, 6.5)
        self.line([(x - 26, y - 34), (x + 26, y - 34)], 5)
        self.line([(x, y - 34), (x, y - r - 22)], 3.2)
        for row in (-12, 8):
            for k in range(-2, 3):
                self.line([(x + 13 * k - 4, y + row), (x + 13 * k + 4, y + row)], 3.4)
        self.line([(x - 26, y - 12), (x - r - 24, y - 12)], 3.2)
        self.line([(x + 26, y + 8), (x + r + 24, y + 8)], 3.2)
        self.line([(x - 24, y + 36), (x - 24, y + 28), (x + 24, y + 28), (x + 24, y + 36)], 4)
        self.line([(x - 24, y + 36), (x - 24, y + r + 22)], 3.2)
        self.line([(x - 2, y + r - 4), (x + 5, y + 42), (x + 12, y + r - 6)], 3)
        self.label(name, (x + r * .72, y - r * .86))
        return dict(plate=(x, y - r - 22), grid=(x - r - 24, y - 12), screen=(x + r + 24, y + 8), cathode=(x - 24, y + r + 22))


def stage(p, x, y, number):
    """One step of the amplifier: a valve with what feeds it, between two rails."""
    v = p.valve((x, y), f'V{number}')
    top, foot = y - 250, y + 236
    p.wire(v['plate'], (x, top + 122))
    p.resistor((x, top + 122), (x, top))
    p.label(f'R{number * 3}', (x + 20, top + 70))
    p.joint((x, top))
    p.joint((x, y - 100))
    g = v['grid']
    p.wire(g, (g[0] - 40, g[1]), (g[0] - 40, g[1] + 60))
    p.resistor((g[0] - 40, g[1] + 60), (g[0] - 40, g[1] + 160))
    p.wire((g[0] - 40, g[1] + 160), (g[0] - 40, foot))
    p.label(f'R{number * 3 + 1}', (g[0] - 92, g[1] + 118))
    c = v['cathode']
    p.resistor(c, (c[0], c[1] + 96))
    p.wire((c[0], c[1] + 96), (c[0], foot))
    p.wire(c, (c[0] + 62, c[1]))
    p.plates((c[0] + 62, c[1]), (c[0] + 62, c[1] + 96))
    p.wire((c[0] + 62, c[1] + 96), (c[0], c[1] + 96))
    p.joint((c[0], c[1] + 96))
    p.joint((c[0], foot))
    p.label(f'C{number * 2}', (c[0] + 88, c[1] + 56))
    s = v['screen']
    p.wire(s, (s[0], y - 100), (x, y - 100))
    return dict(grid=(g[0] - 40, g[1]), plate=(x, y - 100), top=(x, top), foot=foot)


def sheet():
    wide, high = 2400, 1500
    page = paper(wide, high, (.80, .775, .70), 21, .32)
    for k, at in enumerate((600, 1200, 1800)):
        crease(page, at, 'y', 60 + k)
    crease(page, 760, 'x', 70)
    p = Plan(wide, high, 5)
    for inset, w in ((36, 6), (52, 2)):
        p.line([(inset, inset), (wide - inset, inset), (wide - inset, high - inset), (inset, high - inset), (inset, inset)], w)
    rows = [(430, 1), (1110, 4)]
    for y, first in rows:
        steps = [stage(p, x, y, first + k) for k, x in enumerate((640, 1140, 1640))]
        top, foot = steps[0]['top'][1], steps[0]['foot']
        p.wire((250, top), (2150, top), wide=4)
        p.wire((190, foot), (2150, foot), wide=4)
        for a, b in zip(steps[:-1], steps[1:]):
            m = b['grid']
            p.wire(a['plate'], (a['plate'][0] + 170, a['plate'][1]), (a['plate'][0] + 170, m[1]))
            p.plates((a['plate'][0] + 170, m[1]), m)
            p.joint(m)
            p.label('.05', (m[0] - 62, m[1] - 30), 17)
        # What comes in on the left: a transformer with its core.
        x, g = 300, steps[0]['grid']
        p.coil((x - 40, g[1] - 60), 8, side=1)
        p.coil((x + 40, g[1] - 60), 8, side=-1)
        for d in (-5, 5):
            p.line([(x + d, g[1] - 66), (x + d, g[1] + 122)], 3.4)
        p.wire((x + 40, g[1] - 60), (x + 40, g[1] - 84), (g[0], g[1] - 84), g)
        p.wire((x + 40, g[1] + 116), (x + 40, foot))
        p.wire((x - 40, g[1] - 60), (x - 110, g[1] - 60))
        p.wire((x - 40, g[1] + 116), (x - 110, g[1] + 116))
        for q in (g[1] - 60, g[1] + 116):
            p.ring((x - 118, q), 8, 3)
        p.label(f'T{first}', (x - 14, g[1] - 88))
        p.ground((250, foot))
        # What goes out on the right: a second transformer and the thing it moves.
        o = steps[-1]['plate']
        p.wire(o, (o[0] + 250, o[1]), (o[0] + 250, o[1] + 30))
        p.coil((o[0] + 250, o[1] + 30), 7, side=1)
        p.wire((o[0] + 250, o[1] + 184), (o[0] + 250, foot))
        for d in (28, 38):
            p.line([(o[0] + 250 + d, o[1] + 24), (o[0] + 250 + d, o[1] + 190)], 3.4)
        p.coil((o[0] + 316, o[1] + 30), 7, side=-1)
        for q in (30, 184):
            p.wire((o[0] + 316, o[1] + q), (o[0] + 384, o[1] + q))
        name = 'PUMP' if first == 1 else 'VALVES'
        p.line([(o[0] + 384, o[1] + 14), (o[0] + 500, o[1] + 14), (o[0] + 500, o[1] + 200), (o[0] + 384, o[1] + 200), (o[0] + 384, o[1] + 14)], 4.5)
        p.label(name, (o[0] + 442, o[1] + 116), 22, middle=True)
        p.label('+250 V' if first == 1 else '+130 V', (2010, top - 14))
    p.wire((2150, rows[0][0] + 236), (2220, rows[0][0] + 236), (2220, rows[1][0] - 250), (2150, rows[1][0] - 250), wide=4)
    p.resistor((2220, 716), (2220, 812))
    p.label('6 W', (2244, 770))
    parts = ['R3 R6 R9  47000 OHM', 'R4 R7 R10  1 MEG', 'C2 C4 C6  25 MFD', 'V1 TO V6  PENTODE', 'J1  18 PINS']
    for k, words in enumerate(parts):
        p.label(words, (400 + 372 * k, 1424), 18)
    p.write('WATER CONTROL CHIP', (1210, 112), 46, 6.5, middle=True, gap=.36)
    p.write('VAULT 13    SHEET 3 OF 7', (1210, 152), 22, 3, middle=True, gap=.34)
    ink = p.done() * np.clip(.86 + .09 * cloud(wide, high, 11, 77, 3), .45, 1)
    page = mix(page, (.085, .085, .10), ink)
    # Where a cup has stood.
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    ring = np.exp(-((np.hypot(x - 2060, y - 1180) - 118 - 3 * cloud(wide, high, 200, 9, 2)) / 6) ** 2) * np.clip(.5 + .4 * cloud(wide, high, 130, 12, 3), 0, 1)
    page = mix(page, (.42, .29, .16), ring * .55)
    store(page, f'{OUT}/chip_drawing.png')


def map_():
    """Red: the land. Green: what is written on it. Blue: when the way from 13 to 15 has come this far, from .1 to 1."""
    wide, high = 1440, 1080
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    land = .62 * cloud(wide, high, 420, 90, 6) + 3.4 * np.tanh((x + .34 * y - 760) / 420) + .9 - .9 * np.exp(-((x - 900) / 260) ** 2 - ((y - 860) / 200) ** 2)
    sea = np.asarray(Image.fromarray(land).resize((wide // 6, high // 6), Image.BICUBIC).resize((wide, high), Image.BICUBIC))
    slope = np.hypot(*np.gradient(sea)) + 1e-5
    lines = np.zeros((high, wide), np.float32)
    for k, level in enumerate(np.arange(-.2, 6, .42)):
        far = np.abs(sea - level) / slope
        lines = np.maximum(lines, np.clip(2.1 - far, 0, 1) * (.95 if k == 0 else .52 if k % 3 == 0 else .30))
    water = sea < -.2
    lines = np.maximum(lines, water * (np.mod(y + 5 * np.sin(x / 40), 22) < 2) * .26)
    grid = ((np.mod(x, 144) < 1.6) | (np.mod(y, 144) < 1.6)) * .20
    lines = np.maximum(lines, grid)
    words, way = Sheet(wide, high, 6), Sheet(wide, high, 7)
    home, there = np.array([770., 300.]), np.array([1170., 352.])
    # Roads that nobody drives any more.
    for road in ([(560, 0), (610, 180), (720, 420), (690, 640), (820, 830), (860, 1080)], [(720, 420), (930, 470), (1180, 560), (1440, 540)], [(690, 640), (560, 760), (520, 900)]):
        q = bend(road, 24)
        for a, b in zip(q[::3], q[2::3]):
            words.line([a, b], 3.4, 120)
    for name, at, side in (('VAULT 13', home, -1), ('VAULT 15', there, 1)):
        for r in (25,):
            words.ring(at, r, 5)
        words.dot(at, 9)
        words.write(name, (at[0] - 78, at[1] - 52), 34, 5.5, gap=.30)
    words.write('N', (102, 150), 38, 5)
    words.line([(116, 240), (116, 168), (102, 192)], 4.5)
    words.line([(116, 168), (130, 192)], 4.5)
    words.write('100 KM', (108, 1010), 26, 4, gap=.3)
    words.line([(108, 1030), (108, 1042), (396, 1042), (396, 1030)], 4)
    words.write('HIGH DESERT', (980, 720), 24, 3.4, 150, gap=.75)
    words.write('OCEAN', (150, 700), 26, 3.4, 150, gap=.9)
    route = bend([home + (34, 4), (870, 330), (960, 286), (1050, 340), there - (34, 4)], 30)
    steps = np.r_[0, np.cumsum(np.hypot(*np.diff(route, axis=0).T))]
    for a, b in ((s, s + 13) for s in np.arange(0, steps[-1] - 13, 24)):
        q = np.array([[np.interp(t, steps, route[:, k]) for k in (0, 1)] for t in (a, b)])
        way.line(q, 6, int(255 * (.1 + .9 * a / steps[-1])))
    store(np.dstack([lines, words.done(), way.done()]), f'{OUT}/desert_map.png')


def terminal():
    """What scrolls by on the terminal at the door. White on black: the scene gives it its colour."""
    lines = ['VAULT 13 DOOR CONTROL', '', 'ORDER BY  OVERSEER', 'ONE PERSON TO LEAVE', '', 'PRESSURE .......... EVEN', 'RADIATION OUTSIDE . LOW', 'OUTER CAVE ........ CLEAR', 'POWER TO MOTORS ... OK',
             'LOCK PINS 1 TO 6 .. FREE', 'LOCK PINS 7 TO 12 . FREE', '', 'WARNING', 'STAND CLEAR OF THE GEAR', '', 'OPEN THE DOOR   Y/N', 'Y', '', 'DOOR OPENS']
    s = Sheet(1024, 1024, 9)
    for k, words in enumerate(lines):
        s.write(words, (56, 74 + 51 * k), 27, 4.4, gap=.30)
    store(np.repeat(s.done()[..., None], 3, 2), f'{OUT}/door_terminal.png')


for wish in sys.argv[1:] or ('note', 'sheet', 'map', 'terminal'):
    {'note': note, 'sheet': sheet, 'map': map_, 'terminal': terminal}[wish]()
