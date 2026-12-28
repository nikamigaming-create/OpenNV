"""Builds the console with the map of the country above: a thick rounded tube in a worn iron face, a column of name strips
with their lamps, dials under it and a crank at its side.

    blender -b --python film_map_console.py -- [deliver] [renders [film,left]]

It is drawn four times as large as it is. The origin lies in the middle of what is seen; the front looks along +Z in the game.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vault_kit import *                                                       # noqa: E402,F403

TITLE, LARGE = 'film_map_console', 4.
GLASS, AT = (2.32, 1.74), (-.42, .10)                                         # the picture tube: wide and high, and its middle
COLUMN = 1.30                                                                 # the middle of the name strips


def face_plate():
    hole = rounded(GLASS[0] + .10, GLASS[1] + .10, .24, 8, AT)
    outline = rounded(3.90, 2.60, .10, 3, (.02, .02))
    sheet([outline, hole], -.10, .0, 'iron_brown')
    sheet([outline * 1.35, outline], -.30, -.24, 'steel_dark')
    # the tube's frame: a cast ring, a rubber lip and the glass
    ring = lambda i, z, m=.26: np.c_[rounded(GLASS[0] + .34 - 2 * i, GLASS[1] + .34 - 2 * i, m + .10 - i * .6, 8, AT), np.full(36, z)]
    hoop([ring(0, 0), ring(0, .07), ring(.018, .095), ring(.060, .100), ring(.095, .080), ring(.125, .02), ring(.130, -.04)], 'steel_dark')
    lip = lambda i, z: np.c_[rounded(GLASS[0] + .09 - 2 * i, GLASS[1] + .09 - 2 * i, .25 - i * .6, 8, AT), np.full(36, z)]
    hoop([lip(0, .035), lip(.012, .045), lip(.030, .040), lip(.045, .0), lip(.050, -.04)], 'rubber')
    for q in rounded(GLASS[0] + .25, GLASS[1] + .25, .30, 2, AT):
        bolt(q, .026, .018, 'steel', base=.098)
    chips(80, (-1.9, -1.24), (1.94, 1.28), .0, 'steel_rusty', .05, True, 3)
    chips(30, (-1.9, -1.24), (1.94, -1.0), .0, 'steel_rusty', .035, False, 6)
    for x in (-1.84, 1.88):
        for y in (-1.18, 1.22):
            bolt((x, y), .036, .026, 'steel')


def glass():
    """The bulging front of the tube, with even squares so that the picture lies on it without bending."""
    n, m = 28, 22
    rows = []
    for v in np.linspace(-.5, .5, m):
        rows.append([(AT[0] + u * GLASS[0], AT[1] + v * GLASS[1], .045 - .16 * (u * u + v * v)) for u in np.linspace(-.5, .5, n)])
    p = np.array(rows)
    faces = [(i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k) for i in range(m - 1) for k in range(n - 1)]
    put(p.reshape(-1, 3), faces, 'screen', toward=(*AT, 60), crease=80)


def strips():
    """Names of places on a drum of strips, each with a lamp: two are known, the others are blank."""
    pressed((COLUMN, .28), .86, 1.78, ((0, 0), (0, .040), (.014, .056), (.04, .056), (.05, .046)), 'steel_dark', .05)
    for q in rounded(.79, 1.71, .03, 1, (COLUMN, .28)):
        bolt(q, .018, .012, 'steel', base=.055)
    for k in range(9):
        y = 1.03 - k * .185
        turned_shaft((COLUMN - .32, y), [(.040, .045), (.040, .066), (.030, .074), (.030, .068)], 16, 'gun_brass')
        turned_shaft((COLUMN - .32, y), [(.029, .066), (.024, .090), (.012, .101), (.0, .103)], 14, 'lamp_glow' if k < 2 else 'glove_red', crease=80)
        pressed((COLUMN + .07, y), .58, .125, ((0, .046), (.0, .060), (.008, .066), (.016, .066), (.020, .054)), 'gun_dark', .015)
        if k < 2:
            box((COLUMN + .07, y, .0545), (.262, .044, .0012), 'gun_bluepaint', chamfer=.0005)
            lettering(('VAULT 13', 'VAULT 15')[k], (COLUMN + .07, y - .028), .064, .0560, 'ad_cream', middle=True)


def under():
    """What one sets it with."""
    for x, turn in ((-1.38, 30), (-1.02, 100), (-.66, 160)):
        turned_shaft((x, -1.10), [(.105, 0), (.105, .02), (.09, .028), (.0, .028)], 26, 'steel_dark', crease=30)
        turned_shaft((x, -1.10), [(.065, .028), (.062, .11), (.05, .125), (.0, .125)], 18, 'gun_plastic', crease=30)
        a = math.radians(turn)
        box((x + .03 * math.cos(a), -1.10 + .03 * math.sin(a), .126), (.026, .005, .002), 'ad_cream', turned(z=turn), .001)
    pressed((.18, -1.10), .92, .17, ((0, 0), (.005, .016), (.02, .016), (.025, .010)), 'brass_dark', .02)
    lettering('THE LAND ABOVE', (.18, -1.137), .078, .0105, 'ad_black', middle=True)
    pressed((COLUMN, -.94), .62, .36, ((0, 0), (0, .04), (.014, .056)), 'steel_dark', .04)
    turned_shaft((COLUMN - .15, -.94), [(.090, .055), (.090, .075), (.075, .082), (.072, .070), (.0, .070)], 22, 'steel')
    turned_shaft((COLUMN - .15, -.94), [(.066, .070), (.066, .125), (.055, .138), (.0, .142)], 22, 'glove_red', crease=40)
    lettering('NEAR', (COLUMN + .13, -.91), .062, .056, 'yellow_faded', middle=True)
    lettering('FAR', (COLUMN + .13, -1.02), .062, .056, 'yellow_faded', middle=True)


def rusted(corners, n, kind, shade, worn, light):
    run = np.clip(ruinkit.noise3(corners * (1, 1, .16) + 30, .16) * 1.6 - .1, 0, 1)
    cloud = np.clip(ruinkit.noise3(corners + 7, .5) * 1.5, 0, 1)
    return shade * (1 - .35 * run) * (1 - .30 * cloud), worn + .35 * np.clip(ruinkit.noise3(corners + 60, .22) * 1.5 - .3, 0, 1)


def main():
    begin()
    with On((0, 0, 50.), (1, 0, 0), (0, 0, 1)):
        face_plate()
        strips()
        under()
    keep('console', (0, 0, 50), tint=lambda p: np.broadcast_to(np.array([1., .42, .12]), p.shape))
    with On((0, 0, 50.), (1, 0, 0), (0, 0, 1)):
        glass()
    keep('tube', (0, 0, 50))
    finish(TITLE, .9, [(0, -6, 50), (-2, -5, 51), (2, -5, 49)], ((-1.6, 1.6), (-.2, .2), (48.9, 51.2)), .012, rusted, 1 / LARGE, (0, 0, 50))
    low = [(AT[k] - GLASS[k] / 2) / LARGE for k in (0, 1)]
    lay_picture('tube', 'screen', low, [low[k] + GLASS[k] / LARGE for k in (0, 1)])
    deliver(TITLE)
    show_picture('screen', 'desert_map.png')
    GLOWS['lamp_glow'] = ((1., .42, .12), 5.)
    lights = [((-.5, .6, .5), 14, (1, .90, .74), .05), ((-.1, .02, .30), 1.2, (.4, 1, .55), .2), ((.8, .1, .5), 4, (.6, .75, 1), .1)]
    photograph(TITLE, {'film': ((.02, .0, .96), (.0, .0, 0), 38, HD), 'left': ((-.42, .1, .6), (.05, 0, 0), 40, HD)}, lights, (.16, .18, .2), .15)


main()
