"""Builds the hall inside a vault before its great door: a wide wall of concrete and steel, a wheel with teeth that stands
in it, the rail along which it rolls, three small lights at its foot and two hooded lamps.

    blender -b --python film_gear_hall.py -- [deliver] [renders]

Metres. The floor is at 0, the wall's face at y = 0 and the hall lies before it, toward -Y (+Z in the game). The door's
middle is at (0, 2.35); its own origin lies there, so it can turn and roll.
"""
import os
import sys

PLACE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(PLACE), 'vault'))
import vault_kit                                                              # noqa: E402
from vault_kit import *                                                       # noqa: E402,F403

vault_kit.OUT = os.path.join(PLACE, 'out')
steel_kit.PICTURES = os.path.join(PLACE, 'renders')
TITLE = 'film_gear_hall'
HIGH, HOLE, ROOT, TIP, TEETH = 2.35, 1.72, 1.92, 2.28, 10
GOES = 4.7                                                                    # how far the door rolls to the right
WALL, PLATE, IRON, RIM = 'stone_dark', 'gun_steel', 'gun_dark', 'steel_dark'


def toothed(root, tip, wide=.55, turn=0.):
    """The outline of a wheel with broad teeth that narrow a little toward their ends."""
    out = []
    pitch = 2 * math.pi / TEETH
    for k in range(TEETH):
        a = turn + k * pitch
        half = pitch * wide / 2
        for t in np.linspace(a + half - pitch, a - half, 6):                  # the root between two teeth
            out.append((root * math.cos(t), root * math.sin(t)))
        for t, r in ((a - half * .72, tip), (a, tip * 1.004), (a + half * .72, tip)):
            out.append((r * math.cos(t), r * math.sin(t)))
    return np.array(out)


def ring_of(r, count=72):
    a = np.linspace(0, 2 * math.pi, count, endpoint=False)
    return np.c_[r * np.cos(a), r * np.sin(a)]


def door():
    """A solid wheel: a heavy rim with its teeth, a dished face, the number raised on it, bolts all round."""
    with On((0, 0, HIGH), (1, 0, 0), (0, 0, 1)):                              # u to the right, v up, out of the wall
        layer = lambda i, z: np.c_[toothed(ROOT - i, TIP - i), np.full(TEETH * 9, z)]
        loft([layer(.04, -.30), layer(0, -.26), layer(0, .24), layer(.035, .28)], PLATE, True, True, crease=28)
        turned_shaft((0, 0), [(1.78, .27), (1.78, .33), (1.74, .36), (1.50, .36), (1.45, .32), (1.42, .29), (.0, .30)], 72, PLATE, crease=26)
        turned_shaft((0, 0), [(1.30, .28), (1.30, .325), (1.27, .34), (1.20, .34), (1.17, .30)], 72, IRON, end=False, crease=26)
        for k in range(TEETH * 2):
            a = 2 * math.pi * (k + .5) / (TEETH * 2)
            bolt((1.62 * math.cos(a), 1.62 * math.sin(a)), .052, .045, IRON, 6, .36)
        for k in range(TEETH):
            a = 2 * math.pi * k / TEETH
            c, s = math.cos(a), math.sin(a)
            with On((0, 0, 0), (1, 0, 0), (0, 1, 0)):
                box((c * 2.06, s * 2.06, .285), (.11, .15, .02), IRON, turned(z=math.degrees(a)), chamfer=.012)
        for digit, x in (('1', -.52), ('3', .32)):                            # raised, with an edge that catches light
            for shape in numeral(digit, 1.72):
                sheet([shape + (x, 0)], .27, .385, PLATE, crease=20)
        for q in ((-1.0, .62), (-1.0, -.62), (1.0, .62), (1.0, -.62)):
            bolt(q, .045, .03, IRON, 6, .30)
        chips(120, (-1.6, -1.6), (1.6, 1.6), .30, 'gun_rust', .05, False, 4)
        scratches(60, (-1.3, -1.3), (1.3, 1.3), .30, 'gun_chrome', .5, seed=3)
    keep('door')


def wall():
    with On((0, 0, 0), (1, 0, 0), (0, 0, 1)):
        plate_of = [np.array([(-13, -.4), (13, -.4), (13, 9), (-13, 9)], float), ring_of(HOLE) + (0, HIGH)]
        sheet(plate_of, -.9, -.32, WALL)
        # A steel frame that the wheel sits in, and panels beside it.
        turned_shaft((0, HIGH), [(HOLE, -.9), (HOLE, -.34), (HOLE + .10, -.30), (HOLE + .55, -.30), (HOLE + .60, -.33)], 72, RIM, end=False, crease=30)
        for x0, x1, z0, z1 in ((2.95, 7.4, 1.35, 3.35), (-7.6, -3.0, .5, 2.0), (-7.6, -3.0, 2.15, 4.9), (3.6, 7.4, 3.55, 5.2), (2.6, 7.4, .35, 1.2)):
            pressed(((x0 + x1) / 2, (z0 + z1) / 2), x1 - x0, z1 - z0, ((0, -.33), (0, -.25), (.02, -.23)), IRON, .04)
            for x in np.arange(x0 + .12, x1, .52):
                for z in (z0 + .09, z1 - .09):
                    bolt((x, z), .022, .016, PLATE, 6, -.23)
            chips(26, (x0, z0), (x1, z1), -.23, 'gun_rust', .06, True, int(x0 * 10))
        for z in (2.35, 2.62):                                                # the slot that the wheel rolls into
            box((5.2, z, -.20), (2.2, .035, .03), PLATE, chamfer=.01)
        for z in (.15, 5.6, 7.2):
            box((0, z, -.27), (13, .10, .06), RIM, chamfer=.02)
        for x in (-10.4, -8.1, 8.1, 10.4):
            box((x, 4.3, -.18), (.20, 4.7, .16), RIM, chamfer=.03)
        pressed((3.9, 4.55), .78, .78, ((0, -.24), (0, -.19), (.01, -.18)), 'gun_yellow', .03)   # beware of rays
        sheet([ring_of(.055, 20) + (3.9, 4.55)], -.185, -.170, 'ad_black')
        for k in range(3):
            a = np.radians(np.linspace(-28, 28, 8) + 90 + 120 * k)
            sheet([np.r_[np.c_[.30 * np.cos(a), .30 * np.sin(a)], np.c_[.10 * np.cos(a[::-1]), .10 * np.sin(a[::-1])]] + (3.9, 4.55)], -.185, -.170, 'ad_black')
    for x, r in ((-8.8, .10), (-8.55, .07), (8.8, .12), (9.15, .07), (-2.75, .05)):
        pipe([(x, -.05, 0), (x, -.05, 7.4), (x, -2, 7.4)], r, IRON, 10)
        for z in (1.1, 3.4, 5.9):
            ring_on((x, -.05, z), (0, 0, 1), r, r * 1.5, .08, RIM)


def floor():
    box((0, -6, -.2), (13, 6.6, .2), 'stone_dark', chamfer=.01)
    box((GOES / 2, -.02, .02), (GOES / 2 + 2.6, .10, .045), PLATE, chamfer=.012)   # the rail
    box((0, -1.05, .05), (13, .16, .07), RIM, chamfer=.02)                    # the step that holds the lights
    for x in np.arange(-3.6, 3.8, .9):
        box((x, -2.6, .012), (.40, 1.2, .012), IRON, chamfer=.004)
    for x in range(-4, 9):
        box((x * 1.05 + .3, -.45, .03), (.09, .42, .03), IRON, chamfer=.01)
    for _ in range(420):                                                      # what has come down in all the years
        x, y = CHANCE.uniform(-9, 9), -1.2 - 4.8 * CHANCE.random() ** .7
        half = np.array([.12, .10, .05]) * CHANCE.uniform(.12, 1.) ** 1.5 * CHANCE.uniform(.6, 1.4, 3)
        box((x, y, half[2] * .6), half, ('stone', 'stone_dark')[CHANCE.random() < .6], turned(*CHANCE.uniform(-40, 40, 3)), chamfer=.004)
    keep('hall')


def lights():
    for k, x in enumerate((-2.55, 0., 2.55)):
        with On((x, -1.05, .12), (1, 0, 0), (0, 1, 0)):
            turned_shaft((0, 0), [(.12, 0), (.12, .03), (.10, .045)], 16, IRON)
        turned_shaft_dome = [(.085 * math.cos(t), .165 + .085 * math.sin(t)) for t in np.linspace(0, math.pi / 2 - .05, 6)]
        turned_shaft((x, -1.05), turned_shaft_dome, 16, 'lamp_glow', crease=70)
        for a in (0, math.pi / 2):
            t = np.linspace(0, math.pi, 12)
            tube(np.c_[x + .105 * np.cos(t) * math.cos(a), np.full(12, -1.05) + .105 * np.cos(t) * math.sin(a), .165 + .105 * np.sin(t)], .008, IRON, 5)
        keep('light_%d' % (k + 1))
    for k, x in enumerate((-2.1, 2.1)):
        z = 5.05
        turned_shaft((x, -1.35), [(.46, z), (.45, z + .02), (.20, z + .20), (.09, z + .24), (.09, z + .38), (.0, z + .39)], 28, IRON, crease=30)
        turned_shaft((x, -1.35), [(.44, z + .015), (.18, z + .185)], 28, 'gun_white', crease=60)
        turned_shaft((x, -1.35), [(.0, z - .03), (.07, z - .01), (.10, z + .06), (.05, z + .14)], 14, 'lamp_glow', crease=80)
        pipe([(x, -1.35, z + .36), (x, -1.35, z + .75), (x, 0, z + .75)], .035, IRON, 8)
        keep('hood_%d' % (k + 1))


begin()
door()
wall()
floor()
lights()
finish(TITLE, 2., [(0, -7, 1.9), (-1, -3, 2), (.2, -2.4, 2.35)], ((-4, 4), (0, 0), (.5, 4)), .02)
GLOWS['lamp_glow'] = ((1., .85, .6), 6.)
deliver(TITLE)
bpy.data.objects['door'].location.x += 0
photograph(TITLE, {'far': ((-.1, 2.0, 7.6), (-.1, 2.4, 0), 44, HD), 'near': ((.3, 2.3, 2.6), (.2, 2.4, 0), 50, HD)},
           [((-2.1, 2.0, 5.0), 160, (1, .85, .6), .3), ((2.1, 1.5, 5.0), 160, (1, .85, .6), .3)], (.4, .45, .5), .10)
