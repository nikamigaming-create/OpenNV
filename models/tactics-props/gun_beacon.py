"""A beacon that calls the guns: a small green box with a red and a green lamp on three legs, a rod and a loop of wire above it."""
from prop_kit import *
UNIT[0] = 1.                                                                  # .25 x .5 x .25 m
for k in range(3):
    a = k * 2.094 + .5
    c, s = math.cos(a), math.sin(a)
    tube([(c * 4.4, s * 4.4, 11.6), (c * 7.6, s * 7.6, 6.2), (c * 10.6, s * 10.6, .9)], .42, 'steel', 8)
    with At((c * 7.6, s * 7.6, 6.2), upon((c * .5, s * .5, -.9))):
        lathe([(.45, -.9), (.7, -.7), (.7, .7), (.45, .9)], 'dark', 12, 35, False, False)
    with At((c * 10.6, s * 10.6, 0)):
        lathe([(.02, 0), (1.3, 0), (1.3, .5), (.8, 1.0), (.5, 1.6)], 'rubber', 14, 35, False, True)
    block((c * 4.4, s * 4.4, 11.8), (1.0, .8, .9), 'dark', .2, 1, turned(z=math.degrees(a)))
slab([rounded(12.6, 9.6, .8, 3)], 11.6, 12.6, 'dark', .2)
slab([rounded(13.4, 10.4, 1.0, 4)], 12.4, 21.2, 'green', .5)
slab([rounded(13.8, 10.8, 1.0, 4)], 18.2, 18.8, 'dark', .15)
with At((0, -5.2, 15.4), FRONT):
    slab([rounded(11.2, 4.8, .5, 3), rounded(4.2, 2.4, .3, 2, (-2.6, .3))], -.2, .35, 'dark', .1)
    slab([rounded(4.4, 2.6, .3, 2, (-2.6, .3))], -.2, .05, 'glass', .03)
    PARTS[-1]['own'] = None
    for x, m in ((1.4, 'go'), (3.8, 'stop')):
        with At((x, .4, .3)):
            lathe([(.95, 0), (.95, .3), (.75, .45), (.7, .3)], 'steel', 16, 35, False, False)
            lathe([(.72, .25), (.6, .65), (.02, .85)], m, 14, 60, False, False)
    for x in (.9, 2.4, 3.9):
        with At((x, -1.5, .3)):
            lathe([(.35, 0), (.35, .3), (.14, .35), (.1, 1.0), (.17, 1.2), (.02, 1.3)], 'steel', 10, 40, False, False)
    for s in (-1, 1):
        for t in (-1, 1):
            screw((s * 5.1, t * 1.95, .35), r=.22, high=.12, material='rivet')
for s in (-1, 1):                                                             # clasps and a strap over it
    with At((s * 6.7, 0, 18.4), RIGHT if s > 0 else LEFT):
        slab([rounded(2.0, 2.8, .3, 2)], -.1, .4, 'steel', .08)
        block((0, 1.0, .55), (.8, .35, .3), 'steel', .08, 0)
with At((3.6, 1.8, 21.0)):                                                    # the rod
    lathe([(1.2, 0), (1.2, .7), (.8, 1.0), (.7, 2.6), (.95, 2.8), (.95, 3.4), (.4, 3.8), (.24, 4.0), (.16, 18), (.09, 27.6), (.3, 27.8), (.3, 28.5), (.02, 28.8)], 'steel', 12, 40, False, False)
with At((-3.2, .6, 21.0)):                                                    # the loop
    lathe([(1.5, 0), (1.5, .8), (1.0, 1.2), (.8, 3.4), (1.1, 3.6), (1.1, 4.8), (.02, 4.9)], 'dark', 14, 35, False, False)
    t = np.linspace(-1.35, 4.49, 34)
    tube(np.c_[np.cos(t) * 5.0, 0 * t, 10.0 + np.sin(t) * 5.6], .26, 'steel', 7)
    tube([(0, 0, 4.6), (0, 0, 15.6)], .14, 'steel', 6)
with At((0, 0, 21.2)):
    pipe([(-1.6, -3.4, 0), (-1.6, -3.4, 2.0), (3.2, -3.4, 2.0), (3.2, -3.4, 0)], .35, 'dark', 8, .8, 4)
    slab([rounded(3.4, 2.4, .3, 2, (.8, 0))], -.05, .3, 'stop_plate', .08)
pipe([(6.6, 2.4, 15), (8.4, 2.6, 14.4), (8.0, 2.8, 8), (5.6, 3.4, 9.4), (4.4, 3.4, 11.8)], .28, 'rubber', 7, 1.2, 4)
STUFF = dict(green=painted(rgb('48573a'), seed=1, gloss=.55), dark=steel_of(rgb('2b2e2a'), 3, .5, .8, big=3), steel=metal(rgb('8c8d88'), .34, .7, 5), rubber=rubber(seed=7), go=glows(rgb('30ff40'), 9, 0, 1.3), stop=glows(rgb('ff2414'), 11, 0, 1.3), glass=glows(rgb('2f8f3c'), 13, 0, .3), stop_plate=painted(rgb('a8842a'), seed=15), rivet=metal(rgb('a5a096'), .4, .6, 17))
finish('gun_beacon', STUFF, 1024, sight=(4., .9, .4), centre=False)
V = SIZE
photograph('gun_beacon', {'a': ((-46, -78, 48), (0, 0, 24), 38, V), 'n': ((-12, -34, 26), (0, 0, 17), 42, V)})
