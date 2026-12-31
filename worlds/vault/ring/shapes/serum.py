"""The committee's youth serum: blender -b -P serum.py. A lever on the wall at either side, a tank, a pipe, a big shower rose, and the drops. All of it comes down
from the ceiling when the committee has decided.
Metres. The wall is behind it at y = 0, the floor at z = 0; the rose hangs at y = -.80 over whoever stands on the line. Parts that move: the levers and the drops.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
HERE = os.path.dirname(os.path.abspath(__file__))
STEEL, BRASS, ENAMEL, RED, SERUM, SOOT, BONE = (.40, .43, .43), (.62, .45, .16), (.80, .76, .62), (.60, .12, .08), (.45, .95, .62), (.08, .08, .085), (.88, .84, .72)
OUT = Matrix.Rotation(math.radians(90), 4, 'X')
ROSE = (0, -.80, 3.18)
DROPS = 40
fresh()

part('Works')
for side in (-1, 1):
    x = side * .62
    box((.34, .03, .52), ENAMEL, (x, -.02, 1.34), .010, .5)
    words('YOUTH', .062, (.12, .30, .26), (x, -.036, 1.53), OUT, .003)
    words('FOR DESERVING MEMBERS ONLY', .0150, SOOT, (x, -.036, 1.49), OUT, .002)
    box((.060, .012, .27), SOOT, (x, -.036, 1.30), .006, .3)
    for dx, z in ((-.14, 1.11), (.14, 1.11), (-.14, 1.57), (.14, 1.57)): ball(.011, BRASS, (x + dx, -.036, z), (1, .6, 1), .4, 12, 8)
turned([(.085, 0), (.085, .30), (.080, .33), (.060, .37), (.030, .39)], (.25, .52, .40), (-.62, -.12, 1.86), 30, .35)                # the tank with the serum
for z in (1.87, 2.02, 2.16): turned([(.086, -.012), (.092, -.008), (.092, .008), (.086, .012)], BRASS, (-.62, -.12, z), 30, .5)
turned([(.045, 0), (.048, .004), (.048, .016), (.040, .020)], BRASS, (-.62, -.205, 1.95), 24, .4, turn=OUT)
turned([(.038, .012), (.038, .018)], BONE, (-.62, -.205, 1.95), 24, .1, turn=OUT)
box((.005, .003, .032), RED, (-.612, -.225, 1.958), .001, 0, turn=Matrix.Rotation(math.radians(40), 4, 'Y'))
pipe([(-.62, -.12, 2.24), (-.62, -.12, 2.95), (-.60, -.13, 3.08), (-.50, -.20, 3.30), (-.16, -.60, 3.38), (-.04, -.76, 3.37), (0, -.80, 3.32), (0, -.80, 3.20)], .026, STEEL, 16, .6)
for z in (2.42, 2.86):
    box((.10, .10, .025), STEEL, (-.62, -.06, z), .004, .5)
    turned([(.030, -.016), (.036, -.012), (.036, .012), (.030, .016)], BRASS, (-.62, -.12, z), 18, .5)
turned([(.030, .10), (.040, .09), (.075, .060), (.150, .030), (.165, .012), (.165, 0), (.155, -.006), (.02, -.012)], BRASS, ROSE, 36, .45)
for ring_, many in ((.05, 8), (.095, 14), (.135, 20)):
    rivets([(ring_ * math.cos(2 * math.pi * k / many), ROSE[1] + ring_ * math.sin(2 * math.pi * k / many), ROSE[2] - .010) for k in range(many)], .007, SOOT, (0, 0, -1))

for name, x in (('LeverLeft', -.62), ('LeverRight', .62)):
    part(name, (x, -.035, 1.30))
    pipe([(x, -.03, 1.30), (x, -.12, 1.38), (x, -.18, 1.44)], [.014, .012, .012], STEEL, 14, .4)
    ball(.036, RED, (x, -.205, 1.462), wear=.35)
for k in range(DROPS):
    part(f'Drop{k}')
    turned([(.0004, -.018), (.0075, -.012), (.0095, -.004), (.0070, .006), (.0030, .018), (.0004, .030)], SERUM, (0, 0, 0), 8, 0)

made = gathered()
saved(os.path.join(HERE, 'serum.npz'), made)
print('triangles', sum(len(rows[3]) for rows in made.values()), 'points', sum(len(rows[0]) for rows in made.values()))
seen(os.path.join(HERE, '../obj/serum'), {k: v for k, v in made.items() if 'Drop' not in k}, [((1.6, -3.8, 1.9), (-.3, -.3, 2.2), 40), ((-.2, -1.3, 1.6), (-.62, 0, 1.55), 50), ((.5, -2.4, 2.4), (-.1, -.7, 3.15), 45)])
