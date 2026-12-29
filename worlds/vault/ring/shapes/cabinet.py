"""Mister Pleasant's filing cabinet: blender -b -P cabinet.py. Metres; it stands on z = 0 with its back at y = .86 and is read from -y.
Parts: Cabinet, Drawer (the deep one at the bottom, shut), Hand0 to Hand3 (what sticks out of it, for each of the four), Papers.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
HERE = os.path.dirname(os.path.abspath(__file__))
GREEN, DARK, INSIDE, BRASS, CARD, INK, PAPER, RED = (.27, .34, .27), (.17, .21, .17), (.07, .08, .07), (.66, .50, .20), (.88, .83, .68), (.13, .10, .09), (.84, .80, .70), (.46, .05, .04)
READ = Matrix.Rotation(math.radians(90), 4, 'X')
WIDE, DEEP, HIGH, BACK, LOW = .74, .60, 1.52, .86, .60                   # LOW: how high the deep drawer is
FRONT, MIDDLE = BACK - DEEP, BACK - DEEP / 2
fresh()

def face(z, high, name):
    """The front of a drawer with its card and its handle."""
    box((WIDE - .07, .030, high - .024), GREEN, (0, FRONT - .012, z + high / 2), .008, .75)
    middle = z + high * (.62 if high < .4 else .74)
    box((.30, .010, .082), BRASS, (0, FRONT - .030, middle), .004, .6)
    box((.27, .010, .058), CARD, (0, FRONT - .034, middle), .001, .05)
    words(name, .044, INK, (0, FRONT - .041, middle), READ, .001)
    pipe([(-.085, FRONT - .025, middle - .10), (-.085, FRONT - .062, middle - .105), (.085, FRONT - .062, middle - .105), (.085, FRONT - .025, middle - .10)], .010, BRASS, 12, .6)

part('Cabinet')
box((WIDE, DEEP, .045), GREEN, (0, MIDDLE, HIGH - .022), .012, .75)
box((WIDE, DEEP, .05), DARK, (0, MIDDLE, .025), .006, .5)
box((WIDE, .025, HIGH), GREEN, (0, BACK - .012, HIGH / 2), .006, .6)
for s in (-1, 1): box((.030, DEEP, HIGH), GREEN, (s * (WIDE / 2 - .015), MIDDLE, HIGH / 2), .008, .8)
box((WIDE - .05, DEEP - .04, .02), INSIDE, (0, MIDDLE + .01, LOW + .055), .002, 0)
for k, name in enumerate(('DISPUTED', 'PENDING', 'OPEN')): face(LOW + .07 + k * .272, .272, name)
# a card on top
box((.40, .012, .095), CARD, (0, FRONT - .004, HIGH + .062), .002, .05)
words('WE CARE', .062, INK, (0, FRONT - .012, HIGH + .062), READ, .001)
turned([(.075, 0), (.080, .010), (.050, .030), (.018, .040), (.018, .075), (.052, .095), (.060, .125), (.030, .150), (.004, .152)], BRASS, (-.27, MIDDLE - .1, HIGH), 28, .5)       # and the bell for service

part('Drawer')
face(.055, LOW, 'CLOSED')
high = LOW - .09
for s in (-1, 1): box((.016, DEEP - .08, high), DARK, (s * (WIDE / 2 - .060), MIDDLE - .01, .06 + high / 2), .003, .5)
box((WIDE - .11, .016, high), DARK, (0, BACK - .055, .06 + high / 2), .003, .5)
box((WIDE - .11, DEEP - .08, .014), INSIDE, (0, MIDDLE - .01, .068), .002, 0)

top = .055 + LOW - .012
for number, (skin, shirt, _, _) in enumerate(LOSERS):                    # over the edge of the drawer, and it waves no more
    part(f'Hand{number}', (.13, FRONT, top))
    pipe([(.13, FRONT + .10, top + .006), (.13, FRONT + .01, top + .014), (.13, FRONT - .045, top - .02), (.13, FRONT - .060, top - .09)], [.042, .044, .046, .050], shirt, 18, .1)
    lump([(.13, FRONT - .062, top - .125, .036), (.13, FRONT - .066, top - .165, .042)] + [(.13 + .021 * f, FRONT - .070 - .004 * abs(f), top - .200 - .020 * j + .006 * abs(f), .0145) for f in (-1.5, -.5, .5, 1.5) for j in range(4)] + [(.13 - .046, FRONT - .068, top - .165 - .016 * j, .016) for j in range(3)], skin, .04, .008, 4)

part('Papers')                                                           # the claim itself, in three copies, and what ran out
luck = np.random.default_rng(3)
for k in range(9):
    box((.21, .28, .003), PAPER, (luck.uniform(-.75, .75), luck.uniform(-.42, .10), .004 + .003 * k), .0005, .05, turn=Matrix.Rotation(luck.uniform(-1.2, 1.2), 4, 'Z'))
turned([(.24, 0), (.22, .004), (.02, .006)], RED, (.10, FRONT - .13, .002), 36, 0, squash=(1.35, .62))
turned([(.07, 0), (.06, .004), (.01, .005)], RED, (.42, FRONT - .20, .002), 24, 0)

every = dict(parts)
made = {}
for name in [name for name in every if name.startswith('Hand')]:         # one hand at a time, or they would shade each other
    parts.clear()
    parts.update({kept: every[kept] for kept in ('Cabinet', 'Drawer', name, 'Papers')})
    made |= gathered()
saved(os.path.join(HERE, 'cabinet.npz'), made)
print('triangles', sum(len(rows[3]) for rows in made.values()), 'points', sum(len(rows[0]) for rows in made.values()))
open_ = lambda rows, by: (*rows[:4], rows[4] + (0, -by, 0))
seen(os.path.join(HERE, '../obj/cabinet'), {name: made[name] for name in ('Cabinet', 'Drawer', 'Hand1', 'Papers')}, [((.5, -3.2, 1.5), (0, .3, .75), 48), ((.5, -.9, .95), (.08, .2, .55), 45)])
seen(os.path.join(HERE, '../obj/cabinet-open'), {'Cabinet': made['Cabinet'], 'Drawer': open_(made['Drawer'], .52), 'Papers': made['Papers']}, [((.7, -2.6, 2.1), (0, .2, .6), 45)])
