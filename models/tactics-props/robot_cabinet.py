"""The robots' cabinet: tall and narrow, a shutter over four shelves in front, a panel and pipes on its end, a foot that swings out, two caps on top."""
from prop_kit import *
UNIT[0] = 5.                                                                  # 1.5 x 2.5 x .5 m is 30 x 50 x 10
# wide side in front, as the sprite shows it: the shutter looks forward, the panel with its lamps stands out at the right end behind
W, D = 17., 4.4                                                               # the body: half as wide as its foot
def bow(x, w): return -D - .9 * (1 - (x / w) ** 2)                            # it curves out in front
xs = np.linspace(-W / 2, W / 2, 9)
plan = np.array([(x, bow(x, W / 2)) for x in xs] + [(W / 2, D), (-W / 2, D)])
# the foot
foot = np.array([(-15, -4.0), (-12.5, -4.7), (-6, -5.0), (6, -5.0), (12.5, -4.7), (15, -4.0), (15, 4.4), (12, 5), (-12, 5), (-15, 4.4)])
slab([foot], 0, 1.3, 'brass', .3)
for s in (-1, 1):
    top = np.array([(-W / 2 + .4, 2.0), (-11.2, 2.0), (-13.8, 1.3), (-14.4, 1.3), (-14.4, 1.0), (-W / 2 + .4, 1.0)])
    with At((0, 0, 0), RIGHT @ turned(y=0) if False else FRONT):
        prof = np.array([(-8.3, 1.1), (-14.2, 1.1), (-14.2, 2.0), (-12.2, 3.0), (-9.6, 6.8), (-8.3, 9.4)])
        prof = prof * (s * -1, 1)
        slab([prof], -4.0, 4.0, 'brass', .45)
    for y in (-2.4, 0, 2.4):
        with At((s * 10.9, y, 4.7), upon((s * .83, 0, .55))):
            slab([rounded(1.0, 3.6, .45, 3)], -.3, .28, 'dark', .1)
    for y in (-3.2, 3.2):
        nut((s * 13.9, y, 1.9), r=.55, high=.45, material='rivet')
# body: a frame about an open front, back and sides of plate
def wall(p, q, z0, z1, thick, material):
    p, q = np.array(p, float), np.array(q, float)
    m, w = (p + q) / 2, np.linalg.norm(q - p)
    with At((m[0], m[1], (z0 + z1) / 2), along=(q[0] - p[0], q[1] - p[1], 0)):
        block((0, 0, 0), (w / 2, thick / 2, (z1 - z0) / 2), material, .25, 1)
wall((-W / 2, D - .4), (W / 2, D - .4), 1.2, 47, .8, 'body')
for s in (-1, 1):
    wall((s * (W / 2 - .45), -D - .1), (s * (W / 2 - .45), D), 1.2, 47, .9, 'body')
    pipe([(s * (W / 2 - .3), -D - .3, 1.3), (s * (W / 2 - .3), -D - .3, 47)], .75, 'edge', 10)
lintel = lambda z0, z1, m: slab([np.r_[plan[:9] + (0, -.1), plan[:9][::-1] + (0, 1.5)]], z0, z1, m, .2)
lintel(44.4, 47, 'edge')
lintel(1.2, 3.6, 'edge')
# the top, with two deep caps
cap = np.array([(x * 1.04, y * 1.05) for x, y in plan])
slab([cap], 46.8, 48.4, 'edge', .4)
for x in (-4.1, 4.1):
    with At((x, -.2, 48.3)):
        lathe([(3.7, 0), (3.8, .9), (3.45, 1.35), (3.05, 1.35), (2.9, .8), (2.8, .25)], 'bright', 32, 35, False, False)
        lathe([(2.85, .30), (2.2, .75), (1.2, 1.0), (.02, 1.05)], 'bright', 32, 60, False, False)
        for k in range(6):
            c, s = math.cos(k * 1.047), math.sin(k * 1.047)
            rivets([(3.25 * c, 3.25 * s, 1.35)], (0, 0, 1), .22)
# inside: a dark lining, four shelves with a lip, and what is left on them
wall((-W / 2 + 1, D - 1.0), (W / 2 - 1, D - 1.0), 3.4, 44.6, .3, 'inside')
for s in (-1, 1):
    wall((s * (W / 2 - 1.05), -D + .5), (s * (W / 2 - 1.05), D - 1), 3.4, 44.6, .3, 'inside')
SHELF = (4.0, 13.8, 23.6, 33.4)
for z in SHELF:
    slab([np.array([(-7.4, -2.6), (7.4, -2.6), (7.4, 3.3), (-7.4, 3.3)])], z, z + .5, 'shelf', .1)
    pipe([(-7.3, -2.6, z + .5), (7.3, -2.6, z + .5)], .32, 'bright', 8)
    for s in (-1, 1):
        for y in (-2.4, 2.0):
            block((s * 7.1, y, z - .4), (.35, .6, .5), 'edge', .1, 1)
for x, y, z, r, h in ((-4.9, .6, 1, 1.1, 5.4), (-2.3, 1.2, 1, 1.1, 5.4), (4.6, .4, 2, 1.7, 3.4), (.4, 1.0, 3, 1.0, 6.0), (3.0, .4, 3, 1.0, 6.0), (-5.2, .8, 0, 1.6, 4.2)):
    with At((x, y, SHELF[z] + .5)):
        lathe([(r * .9, 0), (r, .25), (r, h * .78), (r * .62, h * .88), (r * .62, h), (.02, h)], 'can', 18, 35, False, False)
        lathe([(r * 1.03, h * .3), (r * 1.03, h * .42)], 'bright', 18, 35, False, False)
for x, z, w in ((3.8, 1, 2.2), (-3.4, 2, 2.8), (3.6, 0, 2.6)):
    block((x, .6, SHELF[z] + 2.1), (w, 2.0, 1.6), 'box', .2, 1)
    block((x, -1.45, SHELF[z] + 2.2), (w * .45, .15, .5), 'bright', .1, 1)
# the shutter: one bowed curtain of slats that runs up behind the lintel
with Node('door', (0, 0, 44.0)):
    n, rows = 40, []
    for k in range(n):
        z = 44.0 - k * 1.012
        for dz, out in ((0, .05), (-.18, .46), (-.62, .46), (-.86, .10)):
            rows.append([(x, bow(x, 8.0) + 1.05 - out, z + dz) for x in np.linspace(-7.6, 7.6, 7)])
    loft(np.array(rows) , 'slat', False, False, 28, around=False)
    if np.cross(*[PARTS[-1]['v'][list(PARTS[-1]['f'][20])][i] - PARTS[-1]['v'][list(PARTS[-1]['f'][20])][0] for i in (1, 2)])[1] > 0:
        PARTS[-1]['f'] = [f[::-1] for f in PARTS[-1]['f']]
        PARTS[-1]['chart'] = [c[::-1] for c in PARTS[-1]['chart']]
    back = [[(x, bow(x, 8.0) + 1.25, z) for x in np.linspace(-7.6, 7.6, 7)] for z in (44.0, 3.65)]
    loft(np.array(back), 'inside', False, False, 40, around=False)
    if np.cross(*[PARTS[-1]['v'][list(PARTS[-1]['f'][2])][i] - PARTS[-1]['v'][list(PARTS[-1]['f'][2])][0] for i in (1, 2)])[1] < 0:
        PARTS[-1]['f'] = [f[::-1] for f in PARTS[-1]['f']]
        PARTS[-1]['chart'] = [c[::-1] for c in PARTS[-1]['chart']]
    pipe([(x, bow(x, 8.0) + .75, 3.9) for x in np.linspace(-7.6, 7.6, 7)], .5, 'bright', 8, .1, 1)
CLIPS['open'] = {'door': [(0, (0, 0, 0), (0, 0, 0), 1), (1.0, (0, 0, 0), (0, 0, 0), (1, 1, .03))]}
LOOSE.add('door')
# the left end, as the sprite shows it: a panel with a slot and a keypad, three polished pipes below
with At((-W / 2 - .05, 0, 0), LEFT):
    slab([rounded(4.6, 11, .6, 3, (0, 35))], -.2, .6, 'bright', .2)
    slab([rounded(3.2, 1.3, .3, 3, (0, 38.4))], .55, .75, 'black', .05)
    for j in range(5):
        for i in range(3):
            block(((i - 1) * 1.15, 35.8 - j * 1.15, .7), (.42, .40, .22), 'key', .1, 1)
    rivets([(s * 1.9, y, .6) for s in (-1, 1) for y in (30.2, 39.8)], (0, 0, 1), .25)
    slab([rounded(6.0, 17.5, .6, 3, (0, 18.6))], -.2, .35, 'dark', .15)
    for x in (-1.7, 0, 1.7):
        pipe([(x, 27.4, .2), (x, 26.2, 1.5), (x, 11.4, 1.5), (x, 10.0, .2)], .55, 'bright', 12, 1.2, 4)
    for y in (13.4, 24.0):
        block((0, y, 1.1), (2.7, .45, 1.0), 'edge', .2, 1)
# the lamps on their bracket behind the right end
with At((W / 2 + 2.0, D - .8, 37.0), FRONT):
    slab([rounded(4.0, 9.6, .5, 3)], -.8, .8, 'body', .2)
    for y, m in ((2.9, 'green'), (0, 'yellow'), (-2.9, 'red')):
        with At((.2, y, .8)):
            lathe([(1.25, -.1), (1.25, .4), (1.0, .6), (.95, .4)], 'edge', 20, 35, False, False)
            lathe([(.95, .35), (.82, .75), (.5, 1.0), (.02, 1.08)], m, 20, 60, False, False)
    rivets([(x, y, .8) for x in (-1.5, 1.5) for y in (-4.3, 4.3)], (0, 0, 1), .22)
    pipe([(0, -4.4, -.2), (0, -7.0, -.2), (-2.6, -9.0, -.2)], .4, 'cable', 8)
for z in range(6, 46, 5):                                                     # rivets down the back and round the sides
    rivets([(s * 7.6, D + .05, z) for s in (-1, 1)], (0, 1, 0), .3)
for z in (12.5, 24, 35.5):
    block((0, D + .1, z), (7.0, .35, .7), 'edge', .2, 1)
rivets([(W / 2, y, z) for y in (-3.2, 2.6) for z in range(11, 46, 6)], (1, 0, 0), .28)
with At((W / 2, -.2, 21), RIGHT):
    slab([rounded(4.6, 16, .8, 3)], -.2, .45, 'edge', .2)
    for y in np.linspace(-6, 6, 7):
        slab([rounded(3.4, .7, .3, 2, (0, y))], .4, .7, 'dark', .1)
rust = rgb('6b3a1d')
STUFF = dict(body=steel_of(rgb('625a42'), 1, .46, .8, rust, .12), edge=steel_of(rgb('75674c'), 3, .40, .75, rust, .10), brass=steel_of(rgb('8b7a56'), 5, .42, .85, rust, .12), dark=steel_of(rgb('33302b'), 7, .5, .8, worn=2.),
             slat=steel_of(rgb('a5a695'), 9, .40, .8, rust, .05, plates=0), inside=steel_of(rgb('2d2b27'), 11, .6, .9), shelf=steel_of(rgb('7f8079'), 13, .42, .8), bright=steel_of(rgb('b9b5aa'), 15, .26, .6),
             rivet=metal(rgb('8d857a'), .4, .7, 17), key=plastic(rgb('8a877b'), .5, 19, .7), black=glows(rgb('0b2a10'), 21), can=painted(rgb('5b6a52'), seed=23), box=painted(rgb('6d4a34'), seed=25), cable=rubber(seed=27),
             green=glows(rgb('123c14'), 29), yellow=glows(rgb('3c3410'), 31), red=glows(rgb('ff3a2a'), 33))
finish('robot_cabinet', STUFF, 2048, sight=(6., .9, .4), centre=False)
V = SIZE
photograph('robot_cabinet', {'a': ((-62, -96, 66), (0, 0, 24), 32, V), 'b': ((70, 80, 50), (0, 0, 24), 34, V), 'c': ((60, -96, 40), (0, 0, 24), 32, V), 'n': ((-14, -32, 58), (-1, 0, 42), 42, V)})
bpy.data.objects['door'].scale = (1, 1, .03)
photograph('robot_cabinet', {'o': ((-46, -90, 56), (0, 0, 24), 32, V)})
