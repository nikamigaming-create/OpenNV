"""The committee's rubber stamp, and what is under it afterwards: blender -b -P stamp.py. Metres; read from -y. Parts: Stamp, Loser0 to Loser3, Print.
The stamp waits UP metres above the floor. The loser lies flat on the floor, head towards +x, and the boots stand where they stood.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
HERE = os.path.dirname(os.path.abspath(__file__))
WOOD, IRON, BRASS, RUBBER, RED, PAPER, LEATHER = (.42, .24, .12), (.20, .21, .22), (.64, .47, .18), (.22, .07, .06), (.56, .05, .04), (.86, .80, .64), (.17, .11, .07)
READ = Matrix.Rotation(math.radians(90), 4, 'X')
UP = 6.
fresh()

part('Stamp', (0, 0, UP))
box((1.70, .94, .07), RUBBER, (0, 0, UP + .035), .012, .2)
box((1.78, 1.02, .16), IRON, (0, 0, UP + .15), .025, .6)
box((1.60, .86, .12), WOOD, (0, 0, UP + .29), .035, .4)
box((1.10, .02, .15), PAPER, (0, -.512, UP + .155), .006, .3)
words('VERDICT', .115, RUBBER, (0, -.524, UP + .155), READ, .003)
rivets([(sx * .80, -.512, UP + .15) for sx in (-1, 1)] + [(sx * .66, -.512, UP + .15) for sx in (-1, 1)], .018, BRASS, (0, -1, 0))
turned([(.30, .34), (.32, .37), (.30, .41), (.17, .46), (.105, .56), (.085, .74), (.10, .92), (.16, 1.03), (.205, 1.14), (.205, 1.24), (.16, 1.33), (.08, 1.375), (.01, 1.385)], WOOD, (0, 0, UP), 48, .35)
for z, r in ((.47, .165), (.90, .099)): turned([(r, -.014), (r + .012, -.008), (r + .012, .008), (r, .014)], BRASS, (0, 0, UP + z), 40, .4)
pipe([(0, 0, UP + 1.38), (0, 0, UP + 4.6)], .035, IRON, 14, .5)
turned([(.035, 1.36), (.07, 1.37), (.07, 1.42), (.035, 1.44)], BRASS, (0, 0, UP), 24, .4)

def pressed(balls, colour, seed=0):
    thing = lump(balls, colour, .05, .030, 3)
    thing.scale = (1, 1, .11)
    bpy.context.view_layer.update()
    return thing
def limb(points, wide, colour):
    pressed([(*(Vector(points[k]) * (1 - t) + Vector(points[k + 1]) * t), .10, wide) for k in range(len(points) - 1) for t in (0, .25, .5, .75, 1)], colour)

def loser(number, skin, shirt, trousers, hair):
    """One of the four, as flat as a notice, in what they wear: see cast.py."""
    part(f'Loser{number}')
    pressed([(x, y, .10, .17) for x in (.02, .13, .24, .34) for y in (-.06, .06)], shirt)
    for s in (-1, 1):
        limb([(.36, s * .16), (.52, s * .30), (.72, s * .40)], .085, shirt)
        pressed([(.80, s * .43, .11, .075)] + [(.88, s * (.38 + .045 * k), .11, .034) for k in range(4)], skin)
        limb([(-.08, s * .09), (-.40, s * .15), (-.66, s * .17)], .115, trousers or skin)
    if not trousers: pressed([(-.08 - .13 * k, y * (.05 + .055 * k), .115, .15) for k in range(4) for y in (-1, 0, 1)], shirt)      # a skirt
    pressed([(.62, 0, .13, .15), (.70, 0, .13, .13)], skin)
    pressed([(.80, .08 * k, .15, .075) for k in (-1, 0, 1)] + [(.74, s * .13, .15, .05) for s in (-1, 1)], hair)
    # still surprised
    for s in (-1, 1):
        turned([(.030, 0), (.030, .004), (.004, .006)], (.92, .90, .84), (.645, s * .052, .028), 16, 0)
        turned([(.009, 0), (.009, .003), (.002, .004)], (.05, .05, .05), (.655, s * .040, .034), 10, 0)
    box((.012, .085, .004), (.30, .05, .05), (.575, 0, .030), .001, 0)
    for s in (-1, 1):
        x, y = -.80, s * .16
        pipe([(x, y, 0), (x, y, .10), (x - .01, y, .20), (x - .02, y, .28)], [.058, .056, .060, .068], LEATHER, 20, .4)
        lump([(x + .05, y, .045, .058), (x + .12, y, .040, .052), (x - .02, y, .045, .055)], LEATHER, .4, .012, 4)
        box((.25, .105, .018), (.07, .06, .05), (x + .045, y, .010), .006, .2)
for number, looks in enumerate(LOSERS): loser(number, *looks)

part('Print')                                                            # wet red ink, all over the loser
words('DENIED', .30, RED, (-.10, 0, .036), Matrix.Rotation(math.radians(-7), 4, 'Z'), .005)
turnd = Matrix.Rotation(math.radians(-7), 4, 'Z')
for size, at in (((1.10, .030, .010), (-.10, .190, .036)), ((1.10, .030, .010), (-.10, -.190, .036)), ((.030, .41, .010), (.45, 0, .036)), ((.030, .41, .010), (-.65, 0, .036))):
    box(size, RED, turnd @ Vector(at), .002, 0, turn=turnd)
luck = np.random.default_rng(8)
for _ in range(26):
    a, r = luck.uniform(0, 6.283), luck.uniform(.72, 1.25)
    s = luck.uniform(.008, .034)
    turned([(s, 0), (s * .8, .003), (s * .1, .004)], RED, (r * math.cos(a), r * .72 * math.sin(a), .001), 12, 0, squash=(1.5, 1))

every = dict(parts)
made = {}
for name in [name for name in every if name.startswith('Loser')]:        # one at a time, or they would shade each other
    for other in every: parts.pop(other, None)
    parts.update({kept: every[kept] for kept in ('Stamp', name, 'Print')})
    made |= gathered()
saved(os.path.join(HERE, 'stamp.npz'), made)
print('triangles', sum(len(rows[3]) for rows in made.values()), 'points', sum(len(rows[0]) for rows in made.values()))
lying = {name: (*made[name][:4], np.array((0, 1.35 * k - .6, 0))) for k, name in enumerate(f'Loser{n}' for n in range(4))} | {'Print': made['Print']}
beside = {'Stamp': (*made['Stamp'][:4], np.array((3, 1.6, 0)))}
seen(os.path.join(HERE, '../obj/stamp'), lying | beside, [((0, -2.5, 4.5), (0, 1.4, 0), 42), ((.4, -.9, 1.9), (.05, 0, 0), 38), ((.4, 2.1, 1.9), (.05, 3.0, 0), 38)])
