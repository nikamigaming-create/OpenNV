"""Builds the control box beside the vault's door: a yellow case, chipped and dented, with a small watching screen, three
rocker switches, two knobs and the lever that moves the door, on a stand of bent pipe with a lamp over it.

    blender -b --python film_door_panel.py -- [deliver] [renders [film,near,stand]]

It is drawn four times as large as it is. The origin lies in the middle of the case; its face looks along +Z in the game,
and the stand reaches 1.2 metres down to the floor.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vault_kit import *                                                       # noqa: E402,F403

TITLE, LARGE = 'film_door_panel', 4.
GLASS, AT = (1.12, .84), (-.52, .36)                                          # the watching screen: wide and high, and its middle
WIDE, HIGH = 2.5, 2.0                                                        # the case
PAINT, INK = 'yellow_faded', 'ad_black'
FLOOR_ = -4.8


def case():
    hole = rounded(GLASS[0] + .06, GLASS[1] + .06, .12, 6, AT)
    slots = [rounded(.10, .62, .045, 6, (x, -.36)) for x in (.80, 1.10)]
    body = lambda i, z: np.c_[rounded(WIDE - 2 * i, HIGH - 2 * i, .09 - i * .5, 6), np.full(28, z)]
    loft([body(.02, -.62), body(0, -.60), body(0, -.02), body(.018, .0)], PAINT, True, False, crease=35)
    sheet([body(.018, 0)[:, :2], hole, *slots], -.02, .0, PAINT)
    box((0, 0, -.30), (WIDE / 2 - .03, HIGH / 2 - .03, .02), 'gun_dark', chamfer=.004)
    chips(150, (-1.23, -.98), (1.23, .98), .0, 'gun_grey', .070, True, 3)
    for k, (low, high) in enumerate((((-1.2, -.95), (1.2, -.28)), ((.20, -.2), (1.2, .95)))):   # not over the screen
        chips(46, low, high, .0, 'gun_grey', .050, False, 5 + k)
        scratches(20, low, high, .0, 'gun_plate', .5, seed=6 + k)
    for x, y, along in ((-.90, .985, 1), (-.10, .985, 1), (.80, .985, 1), (-1.25, .25, 0), (-1.25, -.55, 0), (1.25, .30, 0)):
        half = (.13, .045, .035) if along else (.045, .13, .035)
        box((x, y, .015), half, 'gun_black', chamfer=.012)
        for k in (-1, 0, 1):
            bolt((x + k * .075 * along, y + k * .075 * (1 - along)), .016, .010, 'gun_steel', base=.050)


def screen_frame():
    ring = lambda i, z: np.c_[rounded(GLASS[0] + .24 - 2 * i, GLASS[1] + .24 - 2 * i, .20 - i * .6, 7, AT), np.full(32, z)]
    hoop([ring(0, 0), ring(0, .055), ring(.014, .075), ring(.045, .078), ring(.080, .055), ring(.098, .0), ring(.104, -.05)], 'gun_black')
    chips(40, (AT[0] - .66, AT[1] - .52), (AT[0] + .66, AT[1] + .52), .078, 'gun_rust', .02, True, 9)
    for q in rounded(GLASS[0] + .165, GLASS[1] + .165, .16, 1, AT):
        bolt(q, .020, .014, 'gun_steel', base=.076)


def glass():
    n, m = 24, 20
    points = [(AT[0] + u * GLASS[0], AT[1] + v * GLASS[1], .030 - .10 * (u * u + v * v)) for v in np.linspace(-.5, .5, m) for u in np.linspace(-.5, .5, n)]
    faces = [(i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k) for i in range(m - 1) for k in range(n - 1)]
    put(points, faces, 'screen', toward=(*AT, 60), crease=80)


def switches():
    """Three rockers: the first is pressed, and so the first eye is the one that is seen."""
    for k in range(3):
        x, y = .42 + k * .27, .60
        pressed((x, y), .19, .34, ((0, 0), (.004, .020), (.018, .020), (.022, .008)), 'gun_black', .02)
        s = 1 if k == 0 else -1
        side = [(-.140, .006), (-.135, .045 + .035 * s), (0, .052), (.135, .045 - .035 * s), (.140, .006)]
        loft([[(u, y + a, b) for a, b in side] for u in (x - .070, x + .070)], 'gun_white', crease=18)
        lettering(f'EYE {k + 1}', (x, y + .200), .058, .0, INK, middle=True)
    for a, b in (((.33, .36), (1.05, .36)),):
        box(((a[0] + b[0]) / 2, a[1], .0008), ((b[0] - a[0]) / 2, .005, .0008), INK, chamfer=.0002)
    lettering('WATCH', (.69, .265), .062, .0, INK, middle=True)


def lever():
    """A fork through two slots with a grip across, thrown to OPEN."""
    lettering('OPEN', (.95, .05), .125, .0, INK, middle=True, weight=.17)
    lettering('SHUT', (.95, -.83), .105, .0, INK, middle=True, weight=.17)
    sheet([np.array([(.905, -.30), (.995, -.30), (.995, -.16), (1.04, -.16), (.95, -.055), (.86, -.16), (.905, -.16)])], .0008, .0022, 'paint_red')
    for x in (.80, 1.10):
        tube([(x, -.36, -.27), (x, -.27, .10), (x, -.19, .27)], .026, 'gun_steel', 10)
    with On((.70, -.18, .285), (0, 1, 0), (0, 0, 1)):
        turned_shaft((0, 0), [(.040, 0), (.052, .012), (.055, .05), (.050, .25), (.055, .45), (.052, .488), (.040, .50)], 20, 'gun_plastic', start=True, crease=40)


def knobs():
    for x, words, turn in ((-.86, 'SCAN', 142), (-.30, 'NEAR', 88)):
        y = -.71
        turned_shaft((x, y), [(.135, .0), (.135, .02), (.118, .035), (.112, .10), (.09, .125), (.0, .13)], 30, 'gun_plastic', crease=35)
        a = math.radians(turn)
        with On((x, y, .10), (math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0)):
            loft([[(-.10, u, 0), (.0, u, .0), (.165, u * .7, .0)] + [(.165, u * .7, .035), (.0, u, .075), (-.10, u, .055)] for u in (-.030, .030)], 'gun_black', crease=25)
        for k in range(5):
            b = math.radians(30 + 30 * k)
            box((x + .185 * math.cos(b), y + .185 * math.sin(b), .0008), (.016, .005, .0008), INK, turned(z=math.degrees(b)), .0002)
        lettering(words, (x, y + .225), .058, .0, INK, middle=True)
    lettering('DOOR 13', (-1.10, -.365), .115, .0, INK, weight=.17)
    lettering('OUTER GEAR', (-.50, -.355), .070, .0, 'paint_red', weight=.17)
    turned_shaft((.16, -.70), [(.060, 0), (.060, .02), (.048, .028), (.046, .022)], 20, 'gun_steel')


def light():
    turned_shaft((.16, -.70), [(.045, .020), (.040, .045), (.024, .062), (.0, .066)], 18, 'lamp_glow', crease=80)


def stand():
    """Two bent pipes hold the case, a third carries the lamp over it; the cables hang down between them."""
    for s in (-1, 1):
        x = s * 1.42
        pipe([(x, FLOOR_, -.32), (x, 1.05, -.32), (s * .95, 1.95, -.32), (0, 2.15, -.32)], .075, 'gun_black', 12, .5, 8)
        for y in (-.35, .45):
            box((s * 1.33, y, -.32), (.14, .10, .13), 'gun_black', chamfer=.02)
            bolt((s * 1.33, y), .030, .022, 'gun_steel', base=-.19)
        for y in (-2.0, -2.9):
            box((x, y, -.32), (.16, .13, .16), 'gun_plate', chamfer=.03)
        with On((x, FLOOR_, -.32), (1, 0, 0), (0, 0, -1)):
            turned_shaft((0, 0), [(.42, 0), (.40, .05), (.16, .12), (.13, .50), (.09, .56)], 20, 'gun_black', crease=35)
    for k in range(7):
        x = -.62 + k * .20
        sway = CHANCE.uniform(-.16, .16, 3)
        t = np.linspace(0, 1, 14)
        tube(np.c_[x * (1 - .35 * t) + sway[0] * np.sin(np.pi * t), -.98 + (FLOOR_ + .98) * t, -.36 + sway[1] * np.sin(np.pi * t) + .1 * t], (.035, .05, .042)[k % 3], ('gun_rubber', 'gun_plastic', 'gun_rubber', 'gun_red')[k % 4], 8)
    pipe([(0, 2.13, -.32), (0, 2.75, -.32), (0, 2.92, .10), (0, 2.62, .30)], .045, 'gun_black', 10, .22, 7)
    with On((0, 2.66, .30), (1, 0, 0), (0, 0, 1)):
        rings = [np.c_[r * np.cos(np.linspace(0, 2 * np.pi, 24, endpoint=False)), np.full(24, y), r * np.sin(np.linspace(0, 2 * np.pi, 24, endpoint=False))] for r, y in ((.05, .06), (.09, .03), (.13, -.06), (.27, -.24), (.28, -.27))]
        put(np.concatenate(rings), [(i * 24 + k, i * 24 + (k + 1) % 24, (i + 1) * 24 + (k + 1) % 24, (i + 1) * 24 + k) for i in range(4) for k in range(24)], 'gun_black', away=(0, -.18, 0))
        put(np.concatenate([q * (.96, 1, .96) - (0, .012, 0) for q in rings]), [(i * 24 + k, i * 24 + (k + 1) % 24, (i + 1) * 24 + (k + 1) % 24, (i + 1) * 24 + k) for i in range(4) for k in range(24)], 'ad_cream', toward=(0, -.30, 0))


def bulb_glow():
    with On((0, 2.48, .30), (1, 0, 0), (0, 0, 1)):
        a = np.linspace(0, 2 * np.pi, 14, endpoint=False)
        rings = [np.c_[r * np.cos(a), np.full(14, y), r * np.sin(a)] for r, y in ((.03, .07), (.065, .02), (.07, -.02), (.045, -.06), (.004, -.075))]
        put(np.concatenate(rings), [(i * 14 + k, i * 14 + (k + 1) % 14, (i + 1) * 14 + (k + 1) % 14, (i + 1) * 14 + k) for i in range(4) for k in range(14)], 'lamp_glow', away=(0, 0, 0), crease=80)


def worn(corners, n, kind, shade, rubbed, light_):
    """Grease in the corners, and the paint gone where hands and sleeves pass."""
    run = np.clip(ruinkit.noise3(corners * (1, 1, .2) + 30, .14) * 1.6 - .1, 0, 1)
    cloud = np.clip(ruinkit.noise3(corners + 7, .45) * 1.6, 0, 1)
    return shade * (1 - .34 * run) * (1 - .38 * cloud), rubbed + .45 * np.clip(ruinkit.noise3(corners + 60, .16) * 1.6 - .35, 0, 1)


def main():
    begin()
    flat = lambda: On((0, 0, 50.), (1, 0, 0), (0, 0, 1))
    for name, pieces, tint in (('panel', (case, screen_frame, switches, lever, knobs), None), ('stand', (stand,), None), ('eye', (glass,), None),
                               ('pilot', (light,), (1., .10, .04)), ('bulb', (bulb_glow,), (1., .86, .62))):
        with flat():
            for piece in pieces:
                piece()
        keep(name, (0, 0, 50), tint=tint and (lambda p, c=tint: np.broadcast_to(np.array(c), p.shape)))
    finish(TITLE, .8, [(0, -6, 50), (-2, -5, 51), (2, -5, 49)], ((-1.2, 1.2), (-.2, .2), (49.2, 50.8)), .010, worn, 1 / LARGE, (0, 0, 50))
    low = [(AT[k] - GLASS[k] / 2) / LARGE for k in (0, 1)]
    lay_picture('eye', 'screen', low, [low[k] + GLASS[k] / LARGE for k in (0, 1)])
    deliver(TITLE)
    GLOWS.update({'lamp_glow': ((1., .8, .5), 5.), 'screen': ((.5, .6, .52), .8)})
    lights = [((-.35, .62, .45), 11, (1, .92, .78), .05), ((.8, .1, .5), 3, (.6, .75, 1), .1)]
    photograph(TITLE, {'film': ((.05, -.02, .72), (.0, .0, 0), 42, HD), 'near': ((-.12, .05, .36), (-.12, .05, 0), 38, HD), 'stand': ((.9, .2, 2.0), (0, -.35, 0), 50, HD)}, lights, (.16, .18, .2), .15)


main()
