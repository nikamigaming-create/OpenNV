"""What fills the back of the vat hall: a control gallery along a wall, and a girder that carries the roof.

    blender -b -t 3 --python gallery.py -- final renders

gallery: 6 m wide, its deck at 0, the wall at its back at the origin, 1.7 m deep toward the front. truss: 22 m along X, its middle at the origin.
"""
import sys
sys.path.insert(0, 'D:/code/OpenNV/local/people-models')
from steel_kit import *                                                       # noqa: E402,F403

TITLE = 'film_vat_gallery'
bpy.ops.wm.read_factory_settings(use_empty=True)
COLOURS.update({'window_glow': (.80, .55, .28), 'screen_glow': (.20, .60, .22), 'lamp_glow.red': (.80, .03, .02), 'vat_fluid': (.16, .42, .04)})
HALF, DEEP, HIGH = 3., 1.7, 2.7
LEVEL[0] = 1


def frame():
    box((0, -DEEP / 2, -.06), (HALF, DEEP / 2, .05), 'steel_dark', chamfer=.01)
    box((0, -DEEP, -.10), (HALF, .05, .13), 'steel_rusty', chamfer=.012)
    for k in range(12):                                                       # its edge is marked, as all edges here are
        x = -HALF + .25 + k * .5
        put([(x - .12, -DEEP - .052, -.21), (x + .06, -DEEP - .052, -.21), (x + .18, -DEEP - .052, .01), (x, -DEEP - .052, .01)], [(0, 1, 2, 3)], 'paint_yellow', toward=(0, -99, 0))
    for x in (-2.7, 0, 2.7):                                                  # brackets that carry it
        tube([(x, -.02, -1.5), (x, -DEEP + .2, -.15)], .045, 'steel_rusty', 8)
        box((x, -.05, -.8), (.07, .05, .8), 'steel_dark', chamfer=.01)
    for z in (.52, 1.02):
        tube([(-HALF, -.1, z), (-HALF, -DEEP + .04, z), (HALF, -DEEP + .04, z), (HALF, -.1, z)], .022, 'paint_yellow', 8)
    for x in np.linspace(-HALF, HALF, 6):
        tube([(x, -DEEP + .04, 0), (x, -DEEP + .04, 1.02)], .020, 'paint_yellow', 8)


def window(x, wide, low, high):
    """A lit room behind panes of glass, with somebody's shelves in it."""
    box((x, -.03, (low + high) / 2), (wide / 2 + .09, .03, (high - low) / 2 + .09), 'gunmetal', chamfer=.01)
    panes = 4
    each = wide / panes
    for k in range(panes):
        a, b = x - wide / 2 + k * each + .035, x - wide / 2 + (k + 1) * each - .035
        put([(a, -.064, low), (b, -.064, low), (b, -.064, high), (a, -.064, high)], [(0, 1, 2, 3)], 'window_glow', toward=(0, -99, 0))
    for k in range(5):                                                        # what stands before the light in that room
        a = x - wide / 2 + .15 + CHANCE.random() * (wide - .4)
        box((a, -.070, low + .10 + .10 * CHANCE.random()), (.05 + .12 * CHANCE.random(), .004, .10 + .16 * CHANCE.random()), 'gun_dark', chamfer=.001)
    for z in np.linspace(low + .12, high - .05, 6)[2:]:
        box((x, -.074, z), (wide / 2, .006, .008), 'steel_dark', chamfer=.001)


def cabinet(x, wide, high, screens):
    box((x, -.32, high / 2), (wide / 2, .28, high / 2), 'gun_grey', chamfer=.02)
    front = -.605
    for k in range(screens):
        sx = x - wide / 2 + wide * (k + .5) / screens
        box((sx, front, high * .74), (.17, .015, .13), 'gun_dark', chamfer=.02)
        put([(sx - .13, front - .017, high * .74 - .09), (sx + .13, front - .017, high * .74 - .09), (sx + .13, front - .017, high * .74 + .09), (sx - .13, front - .017, high * .74 + .09)], [(0, 1, 2, 3)], 'screen_glow', toward=(0, -99, 0))
    for row in range(3):
        for k in range(int(wide / .09) - 1):
            lit = CHANCE.random()
            box((x - wide / 2 + .09 + k * .09, front, high * (.50 - .07 * row)), (.018, .012, .012), 'window_glow' if lit > .72 else 'lamp_glow.red' if lit > .55 else 'gun_plastic', chamfer=.002)
    box((x, front, high * .16), (wide / 2 - .06, .008, high * .11), 'steel_dark', chamfer=.006)


def desk(x, wide):
    """A console at the rail, from where the crane is driven."""
    box((x, -DEEP + .42, .42), (wide / 2, .20, .42), 'gun_grey', chamfer=.02)
    tilt = np.array([[1, 0, 0], [0, math.cos(.5), -math.sin(.5)], [0, math.sin(.5), math.cos(.5)]])
    box((x, -DEEP + .42, .90), (wide / 2, .26, .05), 'gunmetal', tilt, chamfer=.01)
    for k in range(10):
        a = x - wide / 2 + .08 + k * (wide - .16) / 9
        tube([(a, -DEEP + .40, .92), (a, -DEEP + .37, 1.03)], .010, 'paint_red' if k % 4 == 0 else 'steel', 6)


def column(x):
    """A glass column of the fluid, for looking at it against the light."""
    turned_shaft((x, -.62), [(.30, 0), (.30, .16), (.25, .20)], 20, 'steel_dark', start=True)
    turned_shaft((x, -.62), [(.22, .20), (.22, 2.0)], 20, 'vat_fluid')
    turned_shaft((x, -.62), [(.25, 2.0), (.30, 2.04), (.30, 2.22), (.10, 2.34), (.10, HIGH + .6)], 20, 'steel_dark', start=True)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        tube([(x + .25 * math.cos(a), -.62 + .25 * math.sin(a), .16), (x + .25 * math.cos(a), -.62 + .25 * math.sin(a), 2.06)], .017, 'gunmetal', 6)


def gallery():
    frame()
    window(-1.0, 2.6, 1.35, 2.35)
    cabinet(-2.35, .9, 1.25, 2)
    cabinet(1.15, 1.3, 2.0, 3)
    desk(-.5, 1.7)
    column(2.45)
    pipe([(-HALF, -.16, HIGH), (2.1, -.16, HIGH), (2.1, -.16, HIGH + 1.4)], .07, 'copper_worn', 10, .2, 4)
    for z in (HIGH + .22, HIGH + .32):
        tube([(-HALF, -.08, z), (HALF, -.08, z)], .025, 'steel_dark', 6)
    keep('gallery', (0, 0, 0))


def truss(z):
    LEVEL[0] = 2
    for low in (-.45, .45):
        box((0, 0, z + low), (11, .11, .05), 'steel_rusty', chamfer=.01)
        box((0, 0, z + low - .08 * np.sign(low)), (11, .016, .06), 'steel_dark', chamfer=.005)
    count = 22
    for k in range(count):
        a, b = -11 + k, -10 + k
        way = 1 if k % 2 else -1
        tube([(a, 0, z - .42 * way), (b, 0, z + .42 * way)], .038, 'steel_rusty', 6)
        box((a, 0, z), (.03, .03, .42), 'steel_dark', chamfer=.004)
        box((a, 0, z - .42 * way), (.13, .125, .09), 'steel_dark', chamfer=.004)
    keep('truss', (0, 0, z))



def podium(z):
    """The platform at the end of the catwalk: six sides, a marked edge, a light top."""
    LEVEL[0] = 1
    across = 2.0
    turned_shaft((0, 0), [(.35, z - 3.0), (.35, z - .75), (across - .35, z - .34)], 6, 'steel_dark', start=True)
    turned_shaft((0, 0), [(across - .10, z - .34), (across, z - .30), (across, z - .02), (across - .04, z)], 6, 'gunmetal', start=True)
    turned_shaft((0, 0), [(across - .04, z), (across - .34, z + .004)], 6, 'steel_dark')
    turned_shaft((0, 0), [(across - .34, z + .02), (.02, z + .02)], 6, 'steel')
    corners = [np.array([math.cos(math.radians(60 * k)), math.sin(math.radians(60 * k)), 0]) * (across + .006) for k in range(6)]
    for k in range(6):
        a, b = corners[k], corners[(k + 1) % 6]
        out = (a + b) / 2
        stripes = 9
        for n in range(stripes):
            low, high = (n + .10) / stripes, (n + .60) / stripes
            lean = .30 / stripes
            put([a + (b - a) * low + (0, 0, z - .27), a + (b - a) * high + (0, 0, z - .27), a + (b - a) * min(high + lean, 1) + (0, 0, z - .05), a + (b - a) * (low + lean) + (0, 0, z - .05)], [(0, 1, 2, 3)], 'paint_yellow', toward=tuple(out * 99))
        tube([tuple(a * .99 + (0, 0, z - .1)), tuple(a * .99 + (0, 0, z + .22))], .035, 'steel_dark', 8)
    keep('podium', (0, 0, z))


gallery()
truss(-30)
podium(-60)
finish(TITLE, 1.2, narrow=.02)
hd = (1300, 800)
photograph(TITLE, {'gallery': ((1.6, 2.4, 7.5), (0, 1.2, 0), 45, hd), 'desk': ((-2.6, 1.9, 4.0), (0, 1.0, 0), 50, hd), 'truss': ((3, -29, 9), (0, -30, 0), 50, hd), 'podium': ((2, -57.8, 5), (0, -60.3, 0), 50, hd)}, [((2, 4, 4), 320, (1., .92, .8), .4), ((0, -27, 5), 500, (1., .92, .8), .4), ((1, -56, 3), 400, (1., .92, .8), .4)], (.4, .5, .5), .1)
