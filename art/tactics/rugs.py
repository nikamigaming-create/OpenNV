"""The woven rugs of Fallout Tactics. Each is a grid of stitches, and a figure says which yarn every stitch has."""
import math

from mathutils import Vector, noise

from scenery import model
from shapes import METRES

STITCH = .25
GROUND, DARK, WARM = 'rug_tan', 'rug_brown', 'rug_rust'


def border(x, y, wide, deep, thick=.75):
    edge = min(x, y, wide - x, deep - y)
    return DARK if edge < thick and not .5 < edge < .62 + .1 * math.sin(x * 5 + y * 5) else None


def blossom(x, y, wide, deep):
    """A rust red flower of eight petals in a dark border."""
    across, along = x - wide / 2, (y - deep / 2) * .8
    far, angle = math.hypot(across, along), math.atan2(along, across)
    petal = 1.7 * abs(math.cos(angle * 4)) ** .5
    if far < petal:
        return DARK if far < .4 or petal - far < .28 else WARM
    return border(x, y, wide, deep)


def beasts(x, y, wide, deep):
    """Water at one end, a snake in the middle and a curled beast at the other."""
    if .9 < x < wide - .9:
        if y < 3.4 and 1 < y and (y - 1.1 - .25 * math.sin(x * 2.4)) % .8 < .27:
            return DARK
        if 4.2 < y < 7 and abs(x - wide / 2 - 1.5 * math.sin(y * 2.2)) < .42:
            return DARK if y < 6.5 else WARM
    across, along = x - wide / 2, y - 9.8
    far, angle = math.hypot(across, along), math.atan2(along, across)
    if far < 2.2 and abs(far - .5 - (angle + math.pi) * .27) < .24:
        return DARK
    return border(x, y, wide, deep, .5)


def curl(x, y, wide, deep):
    """A dark beast curled into a ring, with leaves in the corners."""
    far = math.hypot(x - wide / 2, y - deep / 2)
    if .75 < far < 1.75 + .25 * math.sin(math.atan2(y - deep / 2, x - wide / 2) * 3):
        return DARK
    if far < .35 or math.hypot(min(x, wide - x) - 1.4, min(y, deep - y) - 1.4) < .42:
        return WARM
    return border(x, y, wide, deep)


def bands(x, y, wide, deep):
    """Two broad bands across, near its ends."""
    end = min(y, deep - y)
    return DARK if .9 < end < 1.6 or end < .25 else WARM if 1.85 < end < 2.1 else None


def stripes(x, y, wide, deep):
    """Thin stripes across a pale rug."""
    return DARK if (y + .4) % 1.25 < .25 else None


@model(('rug_blossom', 8, 10, blossom), ('rug_beasts', 7, 13, beasts), ('rug_bands', 6, 7, bands), ('rug_curl', 6, 8, curl),
       ('rug_striped', 4, 6, stripes, 'rug_cream', True), ('rug_striped_torn', 4, 4, stripes, 'rug_cream', True, True))
def rug(s, wide, deep, figure, ground=GROUND, fringed=False, torn=False):
    """A woven rug that lies a little uneven on the floor."""
    s.foot = (wide / 2, deep / 2)
    seed, columns, rows = s.chance.random() * 40, round(wide / STITCH) - 1, round(deep / STITCH) - 1
    left, near = (wide - columns * STITCH) / 2, (deep - rows * STITCH) / 2

    def lies(x, y):
        rise = max(0, noise.noise(Vector((x * .55 + seed, y * .55, 0)))) * .16
        return Vector((x + noise.noise(Vector((y * .6, seed, 1))) * .1, y + noise.noise(Vector((x * .6, seed, 2))) * .1, .07 + rise))

    def worn_away(c, r):
        return torn and noise.noise(Vector((c * .22 + seed, r * .22, 5))) > .34

    first = s.add([lies(left + c * STITCH, near + r * STITCH) for r in range(rows + 1) for c in range(columns + 1)])
    for r in range(rows):
        for c in range(columns):
            if worn_away(c, r):
                continue
            a = first + r * (columns + 1) + c
            yarn = figure((c + .5) * STITCH + left, (r + .5) * STITCH + near, wide, deep) or ground
            s.face((a, a + 1, a + columns + 2, a + columns + 1), yarn, [(u * STITCH * METRES, v * STITCH * METRES) for u, v in ((c, r), (c + 1, r), (c + 1, r + 1), (c, r + 1))])
    # Its edge, down to the floor.
    rim = [first + c for c in range(columns)] + [first + r * (columns + 1) + columns for r in range(rows)] + [first + rows * (columns + 1) + c for c in range(columns, 0, -1)] + [first + r * (columns + 1) for r in range(rows, 0, -1)]
    floor = s.add([Vector((s.points[i].x, s.points[i].y, 0)) for i in rim])
    for i in range(len(rim)):
        t = (i + 1) % len(rim)
        s.face((floor + i, floor + t, rim[t], rim[i]), ground, [(0, 0), (.06, 0), (.06, .02), (0, .02)])
    if fringed:
        for y, out in ((near, -1), (deep - near, 1)):
            for at in range(round(wide / .3)):
                start = lies(left + (at + .5) * .3, y)
                s.rod([start, Vector((start.x + s.chance.uniform(-.08, .08), y + out * s.chance.uniform(.2, .34), .03))], .035, ground, 3)
