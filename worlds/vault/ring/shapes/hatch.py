"""The hatch of Wick's boiler, and the pipe that says how warm the water is: blender -b -P hatch.py. Metres; read from -y, the wall is at y = .84.
Parts: Rim, Fire (what one sees down there), LidLeft and LidRight (shut, about their hinges), Gauge, Needle (pointing at COLD), Spout, Boots, Puff.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
HERE = os.path.dirname(os.path.abspath(__file__))
IRON, STEEL, COPPER, BRASS, CREAM, INK, RED, BLUE, STEAM, YELLOW = (.19, .19, .20), (.40, .40, .39), (.62, .33, .17), (.68, .50, .20), (.88, .84, .72), (.10, .09, .09), (.66, .10, .06), (.18, .34, .56), (.90, .90, .88), (.78, .58, .10)
READ, FLOOR = Matrix.Rotation(math.radians(90), 4, 'X'), Matrix()
HALF, WALL = .46, .84
fresh()

part('Rim')
for s in (-1, 1):
    box((HALF * 2 + .16, .08, .035), IRON, (0, s * (HALF + .04), .018), .008, .7)
    box((.08, HALF * 2, .035), IRON, (s * (HALF + .04), 0, .018), .008, .7)
    for y in (-.28, .28):
        turned([(.026, -.075), (.026, .075)], STEEL, (s * (HALF + .015), y, .042), 16, .6, turn=Matrix.Rotation(math.radians(90), 4, 'X'))
rivets([(x, s * (HALF + .04), .035) for s in (-1, 1) for x in np.linspace(-.42, .42, 7)], .012, STEEL)
words('MIND YOUR HEAD', .050, YELLOW, (0, -HALF - .040, .037), FLOOR, .001)

part('Fire')                                                             # a bed of coals, white in the middle
luck = np.random.default_rng(6)
box((HALF * 1.99, HALF * 1.99, .001), (.05, .01, .01), (0, 0, .003), 0, 0)
for x in np.linspace(-.41, .41, 11):
    for y in np.linspace(-.41, .41, 11):
        px, py = x + luck.uniform(-.025, .025), y + luck.uniform(-.025, .025)
        hot = np.clip(1.15 - math.hypot(px, py) / .50 + luck.uniform(-.25, .25), 0, 1)
        ball(luck.uniform(.054, .070), [float(np.interp(hot, (0, .35, .7, 1), glow)) for glow in ((.08, .62, .98, 1.), (.02, .10, .46, .90), (.01, .02, .06, .50))], (px, py, 0), (1, 1, luck.uniform(.4, .7)), wear=0, sides=9, rows=6)

for s, name, text in ((-1, 'LidLeft', 'LEVEL'), (1, 'LidRight', 'NINE')):
    part(name, (s * HALF, 0, .045))
    box((HALF - .004, HALF * 2 - .01, .022), IRON, (s * HALF / 2, 0, .030), .006, .8)
    for x in (.10, .23, .36):
        for y in np.linspace(-.38, .38, 9):
            box((.075, .012, .005), STEEL, (s * x, y, .043), .002, .6, turn=Matrix.Rotation(math.radians(45 if round(y * 100) % 2 else -45), 4, 'Z'))
    box((.34, .13, .006), YELLOW, (s * HALF / 2, 0, .046), .002, .6)
    words(text, .085, INK, (s * HALF / 2, 0, .050), FLOOR, .001)

part('Gauge')
x, z = .86, 1.36
pipe([(x, WALL - .09, 0), (x, WALL - .09, z - .20)], .045, COPPER, 20, .5)
pipe([(x, WALL - .09, z + .20), (x, WALL - .09, 2.9)], .045, COPPER, 20, .5)
for h in (.35, .80, z - .24, z + .24, 2.2): turned([(.045, -.03), (.062, -.026), (.062, .026), (.045, .03)], BRASS, (x, WALL - .09, h), 24, .5)
turned([(.005, -.09), (.19, -.09), (.23, -.07), (.235, 0), (.225, .025), (.205, .03), (.200, .012), (.005, .012)], BRASS, (x, WALL - .16, z), 56, .5, turn=READ)
turned([(.198, .012), (.198, .016), (.005, .016)], CREAM, (x, WALL - .16, z), 56, .05, turn=READ, smooth=False)
for k in range(13):
    a = math.radians(210 - 20 * k)
    box((.030, .004, .008 if k % 3 else .014), RED if k > 9 else INK, (x + .172 * math.cos(a), WALL - .180, z + .172 * math.sin(a)), .001, 0, turn=Matrix.Rotation(-a, 4, 'Y'))
words('COLD', .038, BLUE, (x - .092, WALL - .180, z - .012), READ, .001)
words('BATH', .038, INK, (x, WALL - .180, z + .105), READ, .001)
words('SOUP', .038, RED, (x + .092, WALL - .180, z - .012), READ, .001)
words('HOT WATER', .026, INK, (x, WALL - .180, z - .125), READ, .001)

part('Needle', (x, WALL - .190, z))
a = math.radians(210)
along = Matrix.Rotation(-a, 4, 'Y')
box((.150, .004, .012), RED, Vector((x, WALL - .190, z)) + along @ Vector((.062, 0, 0)), .002, 0, turn=along)
turned([(.018, -.006), (.018, .008), (.004, .012)], BRASS, (x, WALL - .190, z), 20, .3, turn=READ)

part('Spout')
pipe([(-.86, WALL - .09, 2.9), (-.86, WALL - .09, 2.05), (-.86, WALL - .12, 1.93), (-.86, WALL - .24, 1.86), (-.86, WALL - .36, 1.80)], [.085, .085, .085, .088, .092], COPPER, 24, .5)
turned([(.092, -.02), (.115, -.015), (.115, .015), (.092, .02)], BRASS, (-.86, WALL - .345, 1.809), 28, .5, turn=Vector((0, 0, 1)).rotation_difference(Vector((0, -.12, -.06))).to_matrix().to_4x4())
turned([(.086, 0), (.004, .001)], INK, (-.86, WALL - .372, 1.794), 24, 0, turn=Vector((0, 0, 1)).rotation_difference(Vector((0, -.12, -.06))).to_matrix().to_4x4())
part('Boots', (-.86, .20, 0))
boot(-.96, .20)
boot(-.77, .16)
part('Puff', (0, 0, .2))
lump([(0, 0, .20, .16), (.14, .03, .24, .11), (-.13, -.02, .25, .12), (.04, -.06, .33, .12), (-.05, .06, .32, .11), (.09, -.08, .16, .09), (-.10, -.09, .17, .09)], STEAM, 0, .02, 4)

every = dict(parts)
alone = lambda *names: (parts.clear(), parts.update({name: every[name] for name in names}), gathered())[2]
made = {name: rows for name, rows in (alone('Rim', 'LidLeft', 'LidRight', 'Gauge', 'Needle', 'Spout') | alone('Fire') | alone('Boots') | alone('Puff')).items()}
saved(os.path.join(HERE, 'hatch.npz'), made)
print('triangles', sum(len(rows[3]) for rows in made.values()), 'points', sum(len(rows[0]) for rows in made.values()))
seen(os.path.join(HERE, '../obj/hatch'), {name: rows for name, rows in made.items() if name not in ('Fire', 'Puff')}, [((0, -3.4, 1.9), (0, .3, 1.0), 40), ((.9, -.5, 1.5), (.86, .7, 1.36), 45)])
seen(os.path.join(HERE, '../obj/hatch-open'), {name: made[name] for name in ('Rim', 'Fire')} | {'Puff': (*made['Puff'][:4], np.array((.9, 0, .5)))}, [((.3, -1.8, 1.5), (.2, 0, .1), 42)])
