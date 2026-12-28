"""The driver's cab of the truck, seen from inside. Metres; the driver's eyes are at 0, 0, 0 and look along +Y.

The seat is on the left, the middle of the truck at x = MID_. The steering wheel is a group of its own, because it turns.
"""
import math, numpy as np
from hall import *
from hall import A, rnd, put_
from boss_kit import curve, rounded, put
from rooms import flat, mug
MID_, LEFT, RIGHT, FLOOR_, ROOF = .55, -.52, 1.62, -1.25, .40          # the walls, the floor and the roof as the driver sees them
SILL, HEAD = -.40, .27                                                 # lower and upper edge of the windows
HUB, LEAN = (0, .50, -.50), 62                                         # the steering wheel: its middle, and how far it lies back
FACE = turn('X', 90)                                                   # what is made lying down looks at the driver
eyes = [(x, y, z) for x in (-.25, 0, .25, .7, 1.1) for y in (-.25, 0, .22) for z in (-.22, 0, .16)]

def knob(r): return lathe([(r * math.sin(a) if 0 < a < math.pi else 0, -r * math.cos(a)) for a in np.linspace(0, math.pi, 13)], 22, 0, 1, full=True)
def panel_line(x0, x1, y, z, kind='chrome', g='cab'): A(beam((x0, y, z), (x1, y, z), .016, .010, .003), kind, g=g)
def screw(at, n=(0, -1, 0), g='cab'): A(rivet(at, n, .0055), 'rivet', g=g)

def dash():
    """A pressed steel board, rolled over at the top, with the instruments in a hood before the driver."""
    side = [(.98, -.30), (.90, -.315), (.76, -.335), (.700, -.355), (.672, -.385), (.668, -.42), (.690, -.60), (.700, -.70), (.74, -.745), (.86, -.76)]
    xs = np.linspace(LEFT + .02, RIGHT - .02, 30); soft = lambda x: .012 * math.cos((x - MID_) * 1.3)
    A(grid(np.array([[(x, y - soft(x), z) for x in xs] for y, z in curve(side, 26)])), 'board_teal', g='cab', way='none')
    pad = curve([(.93, -.300), (.80, -.312), (.705, -.336), (.662, -.366), (.655, -.392), (.668, -.402)], 14)          # cracked padding along the edge
    A(swept([[(x, y - soft(x), z + .010) for y, z in pad] + [(x, y - soft(x) + .012, z - .012) for y, z in pad[::-1]] for x in xs]), 'vinyl', g='cab', dense=1.3)
    # the hood with three dials, a big one between two small
    way = curve([(-.300, -.60), (-.305, -.47), (-.25, -.395), (0, -.352), (.25, -.395), (.305, -.47), (.300, -.60)], 34)
    A(swept([[(x, .655, z), (x, .575, z + .004), (x * .955, .575, z - .012), (x * .955, .665, z - .014)] for x, z in way]), 'board_cream', g='cab', dense=1.4)
    A(grid(np.array([[(x * t, .640, -.52 + (z + .52) * t) for x, z in way] for t in (.96, .5, 0)])), 'sheet', g='cab', way='none', dense=1.3)
    for x, z, r in ((0, -.475, .082), (-.185, -.500, .052), (.185, -.500, .052)):
        m = move(x, .632, z) @ FACE
        A(lathe([(r * .92, -.004), (r * 1.10, -.004), (r * 1.13, .008), (r * 1.05, .022), (r * .97, .020), (r * .93, .004)], 36, .003, 1, full=True), 'chrome', m, g='cab', way='none', dense=1.6)
        A(lathe([(r * .95, .002), (0, .002)], 36, 0, 1, full=True), 'dial', m, g='dials', way='none', dense=2.4)
        q = math.radians({0: 212, -.185: 118, .185: 74}[x]); d = np.array((math.cos(q), math.sin(q), 0)); A(beam(-d * r * .18 + (0, 0, .008), d * r * .80 + (0, 0, .008), .005, .002, .0005, (0, 0, 1)), 'knob_red', m, g='cab', way='none'); A(lathe([(0, .013), (r * .09, .012), (r * .10, .004)], 10, 0, 1), 'black', m, g='cab')
    for i, (x, kind) in enumerate(((-.105, 'jewel_red'), (.105, 'jewel_green'))): m = move(x, .630, -.415) @ FACE; A(lathe([(.010, 0), (.013, .004), (.011, .009)], 12, 0, 1), 'chrome', m, g='cab', way='none'); A(ball(.009, 10, 6, .5, 1.), kind, m @ move(0, 0, .003), g='glow')
    # the row of pulls and switches below
    for i, x in enumerate((-.235, -.165, -.095, .095, .165, .235)):
        m = move(x, .666, -.612) @ FACE; A(lathe([(.016, 0), (.018, .003), (.009, .006), (.0065, .030), (.015, .034), (.017, .044), (.010, .050), (0, .051)], 14, .001, 1, full=True), 'chrome' if i % 3 else 'knob_red', m, g='cab', dense=1.6)
    # the radio in the middle: a lit scale, a cloth speaker behind bars, two knobs
    x, z = .56, -.525; A(box(.36, .03, .185, .012, 2), 'chrome', move(x, .672, z), g='cab', dense=1.4); A(box(.325, .03, .150, .008), 'black', move(x, .663, z), g='cab')
    A(([(-.12, -.034, 0), (.12, -.034, 0), (.12, .034, 0), (-.12, .034, 0)], [(0, 1, 2, 3)]), 'radio_dial', move(x, .646, z + .036) @ FACE, g='glow', way='none'); A(beam((x + .035, .643, z + .010), (x + .035, .643, z + .064), .003, .002, .0005), 'jewel_red', g='glow')
    for s in (-1, 1): A(lathe([(.022, 0), (.024, .008), (.019, .026), (.017, .030), (0, .031)], 22, .002, 1, full=True), 'letter_cream', move(x + s * .142, .650, z + .036) @ FACE, g='cab', dense=1.6)
    for i in range(6): A(beam((x - .125, .646, z - .058 + i * .0095), (x + .125, .646, z - .058 + i * .0095), .0045, .006, .001), 'chrome', g='cab')
    # the glove box, its lid not quite shut
    m = move(1.17, .672, -.535) @ turn('X', -2.5); A(box(.48, .016, .20, .012, 2), 'board_teal', m, g='cab'); A(box(.07, .020, .022, .006), 'chrome', m @ move(0, -.014, .062), g='cab'); [screw(put(m, (i, -.009, j))) for i in (-.22, .22) for j in (-.085, .085)]
    panel_line(LEFT + .06, -.33, .671, -.44); panel_line(.33, RIGHT - .06, .671 - .006, -.415)
    for x in np.arange(LEFT + .10, RIGHT - .05, .19): screw((x, .690, -.672))
    A(box(1.9, .14, .02, .004), 'sheet', move(MID_, .80, -.77), g='cab')

def controls():
    # the column, its wrap of tape, the indicator lever
    foot, hub = np.array((0, .93, -1.12)), np.array(HUB) + (0, .055, -.03); A(rod(foot, hub, .026, 16), 'board_cream', g='cab'); d = (hub - foot) / np.linalg.norm(hub - foot)
    for t in (.62, .66, .70, .74): p = foot + (hub - foot) * t; A(rod(p, p + d * .024, .0285, 14), 'black', g='cab')
    p = foot + (hub - foot) * .90; A(rod(p, p + (-.15, -.04, .045), .006, 8), 'chrome', g='cab'); A(ball(.013, 10, 8), 'letter_cream', move(*(p + (-.152, -.041, .046))), g='cab')
    # gear lever with its boot, hand brake, pedals
    A(lathe([(.085, 0), (.080, .02), (.060, .035), (.064, .05), (.042, .066), (.045, .08), (.026, .10), (0, .102)], 20, .004, 1), 'rubber', move(.40, .42, FLOOR_ + .02), g='cab')
    A(tube([(.40, .42, FLOOR_ + .08), (.395, .40, -.95), (.36, .33, -.66), (.34, .28, -.52)], .0105, 10, 16), 'chrome', g='cab'); A(knob(.027), 'letter_cream', move(.338, .275, -.497), g='cab', dense=1.6)
    A(beam((.62, .60, FLOOR_), (.62, .42, -.82), .022, .010, .003), 'iron', g='cab'); A(rod((.62, .43, -.85), (.62, .385, -.735), .014, 12), 'black', g='cab')
    for x, w in ((-.17, .075), (0, .085), (.17, .065)): A(box(w, .012, .11, .006), 'rubber', move(x, .82, -1.06) @ turn('X', 28), g='cab'); A(rod((x, .83, -1.07), (x, .96, -.90), .009, 8), 'iron', g='cab')
    # the hand set of the radio on its hook, with a curled cord
    A(box(.055, .012, .050, .004), 'chrome', move(.352, .655, -.505), g='cab'); m = move(.352, .622, -.520) @ turn('X', -8); A(box(.058, .036, .092, .013, 2), 'black', m, g='cab', dense=1.6)
    for i in range(5): A(beam((-.018, -.0190, .010 + i * .006), (.018, -.0190, .010 + i * .006), .0024, .002, .0004), 'chrome', m, g='cab')
    A(box(.010, .030, .040, .003), 'knob_red', m @ move(-.032, 0, .012), g='cab')
    base = curve([(.352, .625, -.568), (.372, .600, -.74), (.455, .585, -.80), (.535, .640, -.70), (.548, .668, -.625)], 200); t = np.linspace(0, 1, 200); A(tube(base + np.c_[.010 * np.cos(t * 190), .010 * np.sin(t * 190), 0 * t] * np.clip(np.minimum(t, 1 - t) * 14, 0, 1)[:, None], .0028, 5, 380), 'black', g='cab', dense=.8)

def steering():
    """Drawn about its own middle, lying flat with its face up. The game leans it back and turns it."""
    r = .235; a = np.arange(56) * 2 * math.pi / 56
    A(ring(np.c_[r * np.cos(a), r * np.sin(a), 0 * a], .0125, 12), 'black', np.eye(4), g='wheel', dense=1.5)
    for k in range(36): q = k * math.pi / 18; A(ball(.0065, 6, 4), 'black', move((r - .008) * math.cos(q), (r - .008) * math.sin(q), -.008), g='wheel')      # finger grips below
    for deg in (270, 22, 158):                                                   # the dials stay clear between the upper two
        c = turn('Z', deg)
        for s in (-1, 1): A(tube([(.030, s * .012, -.034), (.11, s * .014, -.030), (r - .004, s * .020, -.002)], .0052, 8, 12), 'chrome', c, g='wheel', dense=1.3)
    A(lathe([(0, -.075), (.034, -.072), (.040, -.05), (.052, -.040), (.056, -.028), (.046, -.016), (.030, -.010), (0, -.008)], 28, .003, 2, full=True), 'chrome', np.eye(4), g='wheel', dense=1.4); A(lathe([(0, -.002), (.020, -.003), (.029, -.009), (.030, -.013)], 24, .001, 1, full=True), 'letter_red', np.eye(4), g='wheel', way='none', dense=1.8)

def windows():
    """The frame of the windscreen in two halves, with rubber, wipers and the visor."""
    y = lambda z: .985 - (z - SILL) * .42                                       # the glass leans back
    def bar(a, b, w=.055, d=.05, kind='board_teal'): A(beam((a[0], y(a[1]), a[1]), (b[0], y(b[1]), b[1]), w, d, .010, (0, -1, .42)), kind, g='cab')
    x0, x1, xm = LEFT + .05, RIGHT - .05, MID_; bar((x0, SILL - .02), (x0, HEAD + .04), .085); bar((x1, SILL - .02), (x1, HEAD + .04), .085); bar((xm, SILL - .02), (xm, HEAD + .04), .042, .035, 'chrome'); bar((x0, HEAD + .03), (x1, HEAD + .03), .10); bar((x0, SILL - .01), (x1, SILL - .01), .05)
    for a, b in ((x0 + .045, xm - .024), (xm + .024, x1 - .045)):
        c = .05; loop = [(a + c, SILL + .015), (b - c, SILL + .015), (b, SILL + .015 + c), (b, HEAD - .02 - c), (b - c, HEAD - .02), (a + c, HEAD - .02), (a, HEAD - .02 - c), (a, SILL + .015 + c)]
        line = rounded(loop, .03, 4, closed=True); line = [(p[0], y(p[1]) - .012, p[1]) for p in line]; A(ring(line, .0105, 8), 'rubber', g='cab', dense=1.2)
        px = a + (b - a) * .30; A(rod((px, y(SILL) + .03, SILL + .005), (px, y(SILL) + .055, SILL + .012), .013, 10), 'chrome', g='cab'); tip = (px + .30, SILL + .235)
        A(beam((px, y(SILL) + .050, SILL + .012), (tip[0] - .10, y(tip[1] - .09) + .030, tip[1] - .09), .010, .005, .001), 'iron', g='cab'); A(beam((px + .02, y(SILL + .05) + .022, SILL + .045), (tip[0], y(tip[1]) + .022, tip[1]), .008, .014, .002), 'rubber', g='cab')
    m = move(.02, .60, .245) @ turn('X', 28); A(box(.56, .018, .15, .009, 2), 'vinyl', m, g='cab', dense=1.2); [A(rod((x, .64, .33), (x, .60, .31), .006, 8), 'chrome', g='cab') for x in (-.2, .24)]
    A(box(.105, .002, .078, .0005), 'paper', m @ move(.13, -.011, .012) @ turn('Y', -5), g='cab', dense=2.); A(beam((-.27, -.014, -.022), (.27, -.014, -.022), .012, .003, .001), 'black', m, g='cab')          # a photograph under a strap
    A(tube([(MID_, .66, .335), (MID_, .60, .29), (MID_, .585, .255)], .006, 8, 8), 'chrome', g='cab'); A(box(.24, .022, .062, .010, 2), 'black', move(MID_, .575, .228) @ turn('Z', 14), g='cab'); A(flat(-.108, -.024, .108, .024, -.0125), 'steel', move(MID_, .575, .228) @ turn('Z', 14), g='cab', way='none')

def doors():
    for s, x in ((-1, LEFT), (1, RIGHT)):
        inner = lambda z: x - s * (.0 + .025 * math.sin((z - FLOOR_) / (SILL - FLOOR_) * math.pi))
        ys, zs = np.linspace(-.42, .93, 12), np.linspace(FLOOR_, SILL, 10); A(grid(np.array([[(inner(z), y, z) for y in ys] for z in zs])), 'board_teal', g='cab', way='none')
        A(grid(np.array([[(inner(z) - s * (.012 + .004 * math.cos(y * 40)), y, z) for y in np.linspace(-.32, .60, 30)] for z in np.linspace(-1.02, -.62, 6)])), 'vinyl', g='cab', way='none')
        for z in (-1.03, -.61): A(beam((inner(z) - s * .012, -.33, z), (inner(z) - s * .012, .61, z), .014, .010, .003, (-s, 0, 0)), 'chrome', g='cab')
        A(beam((x, -.45, SILL - .012), (x, .97, SILL - .012), .085, .035, .012, (-s, 0, 0)), 'board_cream', g='cab'); A(beam((x, .70, SILL), (x, .745, HEAD + .05), .055, .05, .010, (-s, 0, 0)), 'board_teal', g='cab')
        A(beam((x, -.42, SILL), (x, -.42, HEAD + .05), .07, .07, .010, (-s, 0, 0)), 'board_teal', g='cab'); A(beam((x, -.46, HEAD + .035), (x, .80, HEAD + .035), .06, .07, .010, (-s, 0, 0)), 'board_teal', g='cab')
        A(box(.05, .30, .035, .012, 2), 'vinyl', move(x - s * .045, .10, -.56), g='cab', dense=1.2)
        m = move(x - s * .030, .40, -.72) @ turn('Y', -s * 90); A(lathe([(.020, 0), (.022, .006), (.012, .016), (0, .017)], 14, .001, 1), 'chrome', m, g='cab'); A(beam((0, 0, .012), (.085, .035, .016), .012, .006, .002, (0, 0, 1)), 'chrome', m, g='cab'); A(lathe([(0, .014), (.010, .015), (.013, .035), (0, .046)], 12, .002, 1), 'letter_cream', m @ move(.085, .035, 0), g='cab')
        # the mirror stands out on its arm
        arm = (x + s * .30, .93, -.02); A(tube([(x + s * .02, .90, -.34), (x + s * .24, .95, -.30), arm], .009, 8, 14), 'chrome', g='cab'); A(tube([(x + s * .02, .86, .20), (x + s * .22, .94, .18), arm], .009, 8, 14), 'chrome', g='cab')
        m = move(*arm) @ turn('Z', -s * 24); A(box(.16, .035, .30, .014, 2), 'chrome', m, g='cab'); A(flat(-.066, -.135, .066, .135, -.0185), 'steel', m, g='cab', way='none')

def shell():
    xs = np.linspace(LEFT, RIGHT, 14); rise = lambda x: ROOF + .055 * (1 - ((x - MID_) / 1.07) ** 2)
    A(grid(np.array([[(x, y, rise(x) - (.06 * max(0, (y - .55) / .3) ** 2)) for x in xs] for y in np.linspace(-.62, .78, 12)])), 'canvas', g='cab', way='none')
    for y in (-.30, .05, .40): A(swept([[(x, y - .012, rise(x) - .001), (x, y, rise(x) - .010), (x, y + .012, rise(x) - .001)] for x in xs], closed=False), 'black', g='cab', way='none')
    A(lathe([(.060, 0), (.062, -.010), (.050, -.014)], 22, .002, 1), 'chrome', move(MID_, .05, rise(MID_) - .012), g='cab', way='none'); A(ball(.050, 18, 8, 0, .5), 'glassy', move(MID_, .05, rise(MID_) - .012) @ np.diag((1, 1, .5, 1)), g='cab')
    A(grid(np.array([[(x, y, FLOOR_ + .006 * math.cos(x * 90)) for x in np.linspace(LEFT, RIGHT, 70)] for y in (-.62, .15, .92)])), 'rubber', g='cab', way='none')
    A(grid(np.array([[(x, .92 + (z - FLOOR_) * .10, z) for x in xs] for z in np.linspace(FLOOR_, -.72, 5)])), 'sheet', g='cab', way='none')
    A(grid(np.array([[(x, -.62, z) for x in xs] for z in np.linspace(FLOOR_, ROOF + .06, 6)])), 'sheet', g='cab', way='none')
    # the bench: seams across, a blanket over the far half, stuffing where it has burst
    cut = lambda x: .012 * abs(math.sin((x - LEFT) * math.pi / .152)) ** .5; wide = np.linspace(LEFT + .06, RIGHT - .06, 92)
    seat = curve([(.14, -.92), (.165, -.84), (.13, -.765), (-.05, -.745), (-.28, -.765), (-.36, -.79)], 14); back = curve([(-.33, -.80), (-.335, -.60), (-.375, -.30), (-.405, -.08), (-.44, -.045), (-.50, -.06)], 14)
    for shape, n in ((seat, (0, 1)), (back, (1, 0))): A(grid(np.array([[(x, y + n[0] * cut(x), z + n[1] * cut(x)) for x in wide] for y, z in shape])), 'vinyl', g='cab', way='none')
    far = np.linspace(.86, 1.50, 26); drape = lambda x, y: .012 + .007 * math.sin(x * 23 + y * 6) + .005 * math.sin(y * 31 - x * 9)
    A(grid(np.array([[(x + .02 * math.sin(y * 9), y, z + cut(x) + drape(x, y)) for x in far] for y, z in curve([(.185, -.93), (.185, -.83), (.13, -.755), (-.05, -.735), (-.25, -.75), (-.335, -.755)], 18)])), 'blanket', g='cab', way='none')

def nose():
    """The long nose before the glass, with the lamps on its wings. Its paint is what the lamps of the road throw back."""
    def top(x, y): t = (x - MID_) / .62; return -.47 - .10 * (y - 1.1) - .16 * abs(t) ** 2.6 - .05 * max(0, y - 2.1) ** 2
    xs = np.linspace(MID_ - .62, MID_ + .62, 25); ys = np.linspace(1.02, 2.45, 16); A(grid(np.array([[(x, y, top(x, y)) for x in xs] for y in ys])), 'board_red', g='cab', way='none', dense=.7)
    A(beam((MID_, 1.03, top(MID_, 1.03) + .006), (MID_, 2.40, top(MID_, 2.40) + .006), .022, .014, .005, (0, 0, 1)), 'chrome', g='cab')
    for s in (-1, 1):
        A(beam((MID_ + s * .36, 1.25, top(MID_ + .36, 1.25) + .004), (MID_ + s * .33, 1.95, top(MID_ + .33, 1.95) + .004), .05, .012, .004, (0, 0, 1)), 'black', g='cab')
        for y in np.linspace(1.28, 1.92, 9): A(beam((MID_ + s * .335, y, top(MID_ + .35, y) + .012), (MID_ + s * .385, y + .012, top(MID_ + .35, y) + .012), .02, .006, .002, (0, 0, 1)), 'board_red', g='cab')
        wing = [[(MID_ + s * (.60 + u * .50), y, -.80 + .20 * math.sin(max(0, min(1, (y - 1.05) / 1.45)) * math.pi) ** .7 - .26 * u ** 2.4) for u in np.linspace(0, 1, 9)] for y in np.linspace(1.05, 2.5, 14)]; A(grid(np.array(wing)), 'board_red', g='cab', way='none', dense=.7)
        lamp_ = move(MID_ + s * .86, 2.12, -.50); A(lathe([(0, -.17), (.05, -.16), (.10, -.10), (.118, -.02), (.122, .04), (.108, .05)], 26, .004, 1), 'chrome', lamp_ @ turn('X', -90), g='cab', way='out'); A(rod((MID_ + s * .86, 2.10, -.76), (MID_ + s * .86, 2.10, -.58), .022, 10), 'iron', g='cab')
    # the dog that rides on the end of the nose
    m = move(MID_, 2.36, top(MID_, 2.36) + .012); A(box(.05, .11, .014, .005), 'chrome', m, g='cab'); A(tube([(0, -.045, .012), (0, -.03, .055), (0, .035, .066), (0, .075, .098)], np.array([.012, .017, .019, .013]), 10, 16), 'chrome', m, g='cab'); A(tube([(0, .070, .100), (0, .100, .108), (0, .128, .098)], np.array([.015, .013, .007]), 8, 8), 'chrome', m, g='cab')
    for s in (-1, 1): A(tube([(s * .008, .03, .060), (s * .010, .060, .030), (s * .010, .085, .018)], .006, 6, 8), 'chrome', m, g='cab'); A(tube([(s * .008, -.03, .05), (s * .010, -.055, .03), (s * .010, -.080, .016)], .006, 6, 8), 'chrome', m, g='cab'); A(box(.004, .012, .022, .001), 'chrome', m @ move(s * .009, .078, .116), g='cab')

def things():
    """What somebody who lives in a truck has lying about."""
    mug(move(.80, .78, -.312) @ turn('Z', 40), 'enamel', 'cab')
    m = move(1.10, .82, -.300) @ turn('Z', 24) @ turn('X', 90); A(lathe([(0, 0), (.036, 0), (.038, .01), (.038, .20), (.030, .215), (.030, .245), (0, .248)], 20, .003, 1), 'tin_teal', m, g='cab'); A(lathe([(.0385, .05), (.040, .052), (.040, .062), (.0385, .064)], 20, 0, 1), 'chrome', m, g='cab', way='none')
    A(grid(np.array([[(1.32 + u * .20, .70 + v * .22, -.318 + .010 * abs(math.sin(u * 6.28)) + .006 * math.sin(v * 7)) for u in np.linspace(0, 1, 13)] for v in np.linspace(0, 1, 5)])), 'paper', g='cab', way='none', dense=1.4)       # the road map, folded and folded again
    A(tube([(MID_ - .02, .580, .200), (MID_ - .021, .580, .12), (MID_ - .020, .580, .075)], .0012, 4, 6), 'black', g='cab'); A(lathe([(0, -.002), (.016, -.002), (.017, 0), (.016, .002), (0, .002)], 18, 0, 1), 'brass', move(MID_ - .020, .580, .058) @ FACE, g='cab', dense=2.)      # a tag from a dog's collar

def cab(): A.at = np.eye(4); dash(); controls(); windows(); doors(); shell(); nose(); things(); steering()

def stage(L, plane, plain):
    """Night outside, a little light from the dials, and the road in the lamps. Only for looking."""
    plane([(-9, 0, -2.3), (10, 0, -2.3), (10, 40, -2.3), (-9, 40, -2.3)], plain('land', '6d5c40', .95)); L('AREA', (MID_, 2.6, -.3), 'ffe2b2', 260, .5, (MID_, 14, -2.3))
    L('POINT', (0, .50, -.40), 'ffb060', .55, .05); L('POINT', (.56, .55, -.45), 'ffc070', .4, .04); L('AREA', (2.6, -.6, 2.0), '8fb0e0', 26, 1.4, (MID_, .6, -.4)); L('AREA', (MID_, .0, .36), 'ffdcb0', 2.2, .2, (MID_, .5, -.6))
