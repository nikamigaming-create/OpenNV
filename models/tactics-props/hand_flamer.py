"""A flamer as small as a pistol: a cast body with a round gas valve, cooling fins, a pilot burner below its nozzle, two grips."""
from gun_parts_kit import *
cut([(-7.6, 3.4), (9.6, 3.4), (10.4, 2.6), (19.4, 2.6), (20.2, 3.6), (20.2, 11.6), (9.4, 11.6), (8.6, 11.0), (-4.6, 11.6), (-7.6, 10.4)], 2.3, 'cast', .55, crease=30)
cut([(-8.6, 3.0), (-6.4, 3.0), (-6.4, 11.4), (-8.6, 10.2)], 1.9, 'steel', .3)
for s in (-1, 1):                                                             # the valve, a drum on both sides
    with At((-1.8, s * 2.2, 7.4), upon((0, s, 0))):
        lathe([(4.0, -.3), (4.0, .5), (3.6, .9), (3.1, .8), (2.9, .4), (2.3, .3), (2.2, .9), (1.8, 1.1), (.7, 1.1), (.6, 1.5), (.02, 1.55)], 'cast', 36, 32, False, False)
        for k in range(6):
            a = k * 1.047
            tube([(math.cos(a) * .7, math.sin(a) * .7, 1.0), (math.cos(a) * 2.5, math.sin(a) * 2.5, .75)], .22, 'steel', 6)
        rivets([(math.cos(a) * 3.45, math.sin(a) * 3.45, .85) for a in np.arange(8) * .785], (0, 0, 1), .22, 'steel')
for k in range(10):                                                           # fins
    x = 9.4 + k * 1.05
    cut([(x - .26, 3.2), (x + .26, 3.2), (x + .26, 12.1), (x - .26, 12.1)], 2.75, 'cast', .12)
cut([(3.8, 5.6), (8.2, 5.6), (8.2, 9.6), (3.8, 9.6)], 2.6, 'cast', .25)
screws([(4.5, 6.2), (7.5, 6.2), (4.5, 9.0), (7.5, 9.0)], 2.6, .25)
along(19.6, 9.8, [(1.5, 0), (1.7, .4), (1.7, 5.0), (1.45, 5.3), (1.05, 5.3), (1.0, 4.8), (1.0, 2), (.02, 1.8)], 'steel', 24)
for a in np.arange(6) * 1.047:
    for x in (21.4, 23.2):
        with At((x, math.cos(a) * 1.68, 9.8 + math.sin(a) * 1.68), upon((0, math.cos(a), math.sin(a)))):
            lathe([(.36, .06), (.02, .06)], 'dark', 8, 40, False, False)
pipe([(19.0, 0, 3.6), (20.4, 0, 3.8), (24.2, 0, 7.0)], .62, 'copper', 10, .8, 3)       # pilot burner with its flame
with At((24.0, 0, 6.8), upon((.77, 0, .64))):
    lathe([(.65, -1.6), (.95, -1.3), (.95, .2), (.75, .4), (.6, .1), (.02, 0)], 'copper', 16, 40, False, False)
    lathe([(.42, .1), (.62, .8), (.5, 2.0), (.24, 3.4), (.02, 4.6)], 'flame', 12, 70, False, False)
    lathe([(.24, .2), (.32, .7), (.2, 1.5), (.02, 2.3)], 'core', 10, 70, False, False)
with Node('tank', (3.5, 0, 12)):                                              # a small bottle on top
    along(-3.6, 13.3, [(.02, -.8), (.9, -.7), (1.6, -.1), (1.8, .8), (1.8, 8.2), (1.6, 9.2), (.9, 9.8), (.6, 9.9), (.6, 11.0), (.02, 11.1)], 'bottle', 26, crease=50)
    for x in (-1.6, 3.2):
        along(x, 13.3, [(1.8, -.45), (2.0, -.35), (2.0, .35), (1.8, .45)], 'steel', 26)
pipe([(7.0, 0, 13.3), (9.0, 0, 13.3), (9.4, 0, 11.4)], .42, 'copper', 8, 1.2, 4)
for x in (-1.6, 3.2):
    block((x, 0, 11.6), (.5, 1.2, .5), 'steel', .12, 1)
cut([(-3.2, 3.8), (2.2, 3.8), (1.4, 2.0), (1.6, -6.4), (1.0, -7.4), (-3.4, -7.4), (-4.2, -6.4), (-3.2, -1.0), (-3.4, 2.0)], 1.7, 'grip', .55, crease=50)
for k in range(8):
    for s in (-1, 1):
        block((-1.2 - k * .08, s * 1.72, 1.2 - k * 1.0), (1.7, .12, .22), 'grip', .06, 0)
cut([(-3.6, 3.8), (-3.4, 2.0), (-3.3, -1.0), (-4.4, -6.6), (-3.6, -7.6), (1.2, -7.6), (1.8, -6.4), (1.5, 2), (2.4, 3.8)], .9, 'steel', .15)
guard(1.8, 8.4, 3.4, -.2)
trigger(4.6, 3.3)
with At((13.6, 0, 0)):                                                        # the front grip
    lathe([(.02, -6.6), (1.3, -6.5), (1.6, -6.0), (1.6, -5.2), (1.35, -4.9)] + [(1.35 + (.18 if k % 2 else 0), -4.6 + k * .62) for k in range(10)] + [(1.35, 1.6), (1.9, 2.0), (1.9, 2.8)], 'grip', 22, 40, False, False)
STUFF = dict(cast=metal(rgb('8a6c4c'), .42, .85, 1, .9), steel=metal(rgb('a19b8e'), .32, .75, 3, .8), copper=metal(rgb('a8693c'), .32, .8, 5, .8), bottle=painted(rgb('7a2a1c'), seed=7, gloss=.4), grip=rubber(rgb('2b2420'), 9), dark=plastic(rgb('080706'), .8, 11), flame=glows(rgb('24c8e8'), 13, 0, 1.3), core=glows(rgb('ff7a3a'), 15, 0, 1.4))
CLEAR['flame'] = (rgb('30c4e6'), .45, .3, 0, 2.2)
finish('hand_flamer', {k: v for k, v in STUFF.items() if k != 'flame'}, 1024, sight=(2.5, .7, .3), lower=False, centre=False)
photograph('hand_flamer', {'a': ((4, -62, 16), (8, 0, 3), 40, SIZE), 'n': ((-10, -30, 18), (2, 0, 6), 42, SIZE)})
