"""The Conflict Resolution Room and the committee's gallery behind its window: blender -b -P room.py. Metres, 70 of the game's units each.
Along x runs the line on which people fight, the back wall is at y = DEEP, and the committee looks in from -y through the long window.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import kit
HERE = os.path.dirname(os.path.abspath(__file__))
LONG, DEEP, HIGH, GALLERY, WALL = 300 / 70, 62 / 70, 270 / 70, 640 / 70, 14 / 70
SILL, LINTEL, FRAME = 14 / 70, 214 / 70, 262 / 70
PAD, SEAM, STEEL, PAINT, YELLOW, WOOD, TILE, TILE2, PAPER, INK, RED, TEAL, BRASS, DARK = (.47, .47, .37), (.17, .17, .14), (.33, .37, .37), (.50, .53, .47), (.78, .58, .16), (.36, .23, .13), (.40, .39, .34), (.30, .31, .29), (.86, .81, .66), (.13, .14, .15), (.62, .17, .11), (.15, .36, .37), (.62, .46, .18), (.13, .12, .11)
READ = Matrix.Rotation(math.radians(90), 4, 'X')                         # upright, read from -y
LIE = Matrix()                                                           # on the floor, read from -y
fresh()

def sheet(corner, along, up, colour, step=.16, wear=.2):
    """A flat piece in small squares, so that shade can lie on it."""
    a, u, c = Vector(along), Vector(up), Vector(corner)
    n, m = max(1, round(a.length / step)), max(1, round(u.length / step))
    v = [c + a * (i / n) + u * (j / m) for j in range(m + 1) for i in range(n + 1)]
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(m) for i in range(n)]
    mesh = bpy.data.meshes.new('sheet')
    mesh.from_pydata(v, [], f)
    mesh.update()
    return kit._keep(mesh, colour, wear, True, 0)

def pad(at, along, out, wide, tall, colour, seed):
    """A leather pad with a button in its middle, stuffed a little differently from its neighbours. ``at`` is its middle on the wall."""
    a, o, c = Vector(along), Vector(out), Vector(at)
    luck = np.random.default_rng(seed)
    fat = luck.uniform(.050, .066)
    n, m = 12, 10
    v = []
    sag = luck.uniform(-.12, .05)
    for j in range(m + 1):
        for i in range(n + 1):
            x, z = 2 * i / n - 1, 2 * j / m - 1
            x, z = math.sin(x * math.pi / 2), math.sin(z * math.pi / 2)
            far = math.hypot(x * wide, z * tall) / 2
            puff = ((1 - x ** 6) * (1 - z ** 6)) ** .5 * (1 + sag * z) - .62 * math.exp(-(far / .055) ** 2)
            v.append(c + a * (x * wide / 2) + Vector((0, 0, z * tall / 2)) + o * (fat * puff))
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(m) for i in range(n)]
    if a.cross(Vector((0, 0, 1))).dot(o) < 0: f = [tuple(reversed(k)) for k in f]
    mesh = bpy.data.meshes.new('pad')
    mesh.from_pydata(v, [], f)
    mesh.update()
    shade = luck.uniform(.90, 1.08)
    kit._keep(mesh, tuple(k * shade for k in colour), .05, True, 0)
    rivets([c + o * (fat * .40)], .013, BRASS, o)

def poster(x, z, title, lines, colour):
    """A framed notice on the pads."""
    y = DEEP - .075
    box((.66, .022, .90), WOOD, (x, y, z), .006, .5)
    box((.60, .012, .84), PAPER, (x, y - .010, z), .002, .12)
    box((.60, .006, .17), colour, (x, y - .018, z + .315), .001, .2)
    words(title, .072, PAPER, (x, y - .023, z + .315), READ, .002)
    for size, text, dz in lines: words(text, size, INK, (x, y - .018, z + dz), READ, .002)

# Behind the fighters: five bays between steel posts, each padded two wide and three high, a rail of wood, and painted wall above it.
BAY, TOP = 2 * LONG / 5, 2.16
for bay in range(5):
    part(f'Bay{bay}')
    left = -LONG + bay * BAY
    middle = left + BAY / 2
    wide = (BAY - .14) / 2
    sheet((left, DEEP - .004, 0), (BAY, 0, 0), (0, 0, TOP), SEAM, .22)
    sheet((left, DEEP, TOP), (BAY, 0, 0), (0, 0, HIGH - TOP), PAINT, .14, .3)
    for i in range(2):
        for j in range(3):
            pad((middle + (i - .5) * wide, DEEP - .01, .20 + .325 + j * .65), (1, 0, 0), (0, -1, 0), wide - .012, .638, PAD, bay * 10 + i * 3 + j)
    box((BAY - .10, .05, .11), WOOD, (middle, DEEP - .03, TOP + .03), .010, .45)
    box((BAY - .10, .030, .15), STEEL, (middle, DEEP - .02, .085), .006, .6)
    box((BAY, .006, .055), YELLOW, (middle, DEEP - .004, 2.44), .001, .55)
    for x in (left, left + BAY):
        box((.10, .10, HIGH), STEEL, (x, DEEP - .04, HIGH / 2), .012, .5)
        rivets([(x, DEEP - .092, z) for z in np.arange(.25, HIGH, .42)], .012, STEEL, (0, -1, 0))
part('Notices')
box((3.9, .03, .46), PAPER, (0, DEEP - .115, 2.66), .010, .35)
box((3.8, .006, .37), TEAL, (0, DEEP - .132, 2.66), .002, .25)
words('CONFLICT  RESOLUTION', .28, PAPER, (0, DEEP - .138, 2.66), READ, .002)
poster(-LONG + 1.5 * BAY, 1.42, 'THREE EASY STEPS', [(.050, '1.  HIT', .16), (.050, '2.  BE HIT', .05), (.050, '3.  SHAKE HANDS', -.06), (.032, 'STEP 3 IS NOT OPTIONAL', -.19), (.024, 'YOUR COMMITTEE', -.33)], TEAL)
poster(-LONG + 3.5 * BAY, 1.42, 'WORDS HURT', [(.040, 'WHICH IS WHY', .14), (.040, 'WE USE FISTS', .06), (.027, 'QUARRELS HEARD NINE TO FIVE', -.10), (.027, 'TEETH: LOST PROPERTY, LEVEL 2', -.17), (.024, 'YOUR COMMITTEE', -.33)], RED)
for x, text in ((-85 / 70, 'YOU'), (85 / 70, 'THE PROBLEM')):
    pipe([(x + .30 * math.cos(k * math.pi / 18), .215 * math.sin(k * math.pi / 18), -.008) for k in range(37)], .015, YELLOW, 8, .5)
    words(text, .085, YELLOW, (x, -.36, .004), LIE, .001)

part('Floor')
for i in range(20):
    for j in range(4):
        x, y = -LONG + (i + .5) * LONG / 10, -DEEP + (j + .5) * DEEP / 2
        sheet((x - LONG / 20, y - DEEP / 4, 0), (LONG / 10, 0, 0), (0, DEEP / 2, 0), TILE if (i + j) % 2 else TILE2, .15, .25)
box((2 * LONG, .035, .004), YELLOW, (0, 0, .001), .001, .6)                                      # the line nobody leaves
part('Ends')
for side in (-1, 1):
    x = side * LONG
    sheet((x, side * DEEP, 0), (0, -side * 2 * DEEP, 0), (0, 0, HIGH), PAINT, .16, .3)
    for i in range(2):
        for j in range(3): pad((x - side * .01, (i - .5) * .84, .525 + j * .65), (0, 1, 0), (-side, 0, 0), .828, .638, PAD, 80 + i * 3 + j + side)
    box((.05, 2 * DEEP - .1, .11), WOOD, (x - side * .03, 0, TOP + .03), .010, .45)
part('Ceiling')
sheet((-LONG, DEEP, HIGH), (2 * LONG, 0, 0), (0, -2 * DEEP, 0), PAINT, .3)
for x in (-190 / 70, 0, 190 / 70): box((1.8, .46, .07), STEEL, (x, 0, HIGH - .035), .012, .5)
part('Window')
y = -DEEP - WALL / 2
box((2 * LONG + .4, WALL, SILL), STEEL, (0, y, SILL / 2), .012, .55)
box((2 * LONG + .4, WALL, HIGH - LINTEL), STEEL, (0, y, (HIGH + LINTEL) / 2), .012, .5)
for side in (-1, 1): box((LONG - FRAME + .2, WALL, LINTEL - SILL), STEEL, (side * (LONG + FRAME + .2) / 2, y, (LINTEL + SILL) / 2), .012, .5)
words('PLEASE DO NOT FEED THE PARTICIPANTS', .10, YELLOW, (0, y - WALL / 2 - .002, LINTEL + .16), READ, .002)

# The gallery: dark panels, and at its far wall the committee's table on a step, five chairs and five names. The bell is bell.py.
part('Gallery')
back = -GALLERY
sheet((-LONG, back, 0), (2 * LONG, 0, 0), (0, -DEEP - WALL - back, 0), (.20, .17, .15), .35)
sheet((-LONG, -DEEP - WALL, HIGH), (2 * LONG, 0, 0), (0, back + DEEP + WALL, 0), DARK, .5)
sheet((LONG, back, 0), (-2 * LONG, 0, 0), (0, 0, HIGH), (.24, .18, .12), .3)
for side in (-1, 1):
    x = side * LONG
    sheet((x, side * -GALLERY if side < 0 else -DEEP - WALL, 0) if side > 0 else (x, back, 0), (0, back + DEEP + WALL, 0) if side > 0 else (0, -DEEP - WALL - back, 0), (0, 0, HIGH), (.24, .18, .12), .3)
for k in range(11): box((.06, .05, HIGH), WOOD, (-LONG + k * 2 * LONG / 10, back + .03, HIGH / 2), .008, .3)
part('Committee')
box((4.6, 1.5, .14), WOOD, (-1.2, back + .78, .07), .012, .5)
box((3.9, .62, .05), WOOD, (-1.2, back + 1.08, .92), .010, .35)
box((3.8, .04, .74), (.28, .17, .10), (-1.2, back + 1.36, .52), .006, .3)
for side in (-1, 1): box((.05, .54, .74), (.28, .17, .10), (-1.2 + side * 1.85, back + 1.08, .52), .006, .3)
for k, name in enumerate(('FAIRNESS', 'PATIENCE', 'KINDNESS', 'SNACKS', 'VACANT')):
    x = -2.72 + .76 * k
    box((.44, .42, .06), RED, (x, back + .52, .60), .022, .3)
    box((.44, .06, .62), RED, (x, back + .32, .98), .025, .3)
    for dx in (-.18, .18):
        for dy in (-.16, .16): pipe([(x + dx, back + .52 + dy, .14), (x + dx, back + .52 + dy, .58)], .014, STEEL, 10, .4)
    box((.30, .05, .085), BRASS, (x, back + 1.30, .985), .006, .25)
    words(name, .044, INK, (x, back + 1.328, .985), Matrix.Rotation(math.radians(180), 4, 'Z') @ READ, .002)
box((3.3, .03, .30), WOOD, (-1.2, back + .075, 2.35), .010, .3)
words('THE COMMITTEE HAS SEEN WORSE', .16, BRASS, (-1.2, back + .092, 2.35), Matrix.Rotation(math.radians(180), 4, 'Z') @ READ, .004)

made = gathered(rays=32, reach=.45)
saved(os.path.join(HERE, 'room.npz'), made)
print('triangles', sum(len(rows[3]) for rows in made.values()), 'points', sum(len(rows[0]) for rows in made.values()), {k: len(v[0]) for k, v in made.items()})
seen(os.path.join(HERE, '../obj/room'), made, [((0, -4.9, 1.46), (0, .5, 1.46), 28), ((1.6, -4.4, 1.6), (-1.4, back, 1.2), 26), ((-1.6, -3.4, 1.8), (-1.2, .8, 1.3), 38)], sun=(-.1, -.6, .8))
