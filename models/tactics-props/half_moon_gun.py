"""An old light machine gun with a half round magazine below: a long bare barrel in a slotted jacket, plain wooden grips and butt, two thin legs."""
from gun_parts_kit import *
along(6, 7.4, [(1.75, -26), (1.9, -25.6), (1.9, 24), (1.7, 24.4), (1.7, 25)], 'steel', 28, start=True, end=False)     # receiver tube
along(31, 7.4, [(1.55, -.4), (1.55, 24.6), (1.75, 24.9), (1.75, 26.2), (1.2, 26.6), (.95, 26.8), (.95, 39), (1.35, 39.3), (1.5, 41.4), (1.1, 43.4), (.62, 43.6), (.55, 41)], 'steel', 24, end=True)
for k in range(9):                                                            # cooling slots
    for s in (-1, 1):
        with At((33.5 + k * 2.4, s * 1.5, 7.4), FRONT if s < 0 else BACK):
            slab([rounded(1.7, .75, .35, 4)], -.2, .10, 'dark', .03)
cut([(-16, 4.4), (22, 4.4), (22, 6.4), (24, 7.0), (24, 8.0), (-19, 8.0), (-19, 5.6)], 1.45, 'steel', .15)
for x in np.linspace(-14, 20, 7):
    screws([(x, 5.4)], 1.45, .28)
body([(-19.5, 7.0, 1.4, 1.9, .5), (-22, 6.2, 1.5, 2.5, .7), (-29, 4.0, 1.7, 3.9, .8), (-36.6, 1.5, 1.8, 5.6, .8), (-37.0, 1.4, 1.7, 5.4, .7)], 'wood')    # butt
body([(-37.0, 1.4, 1.75, 5.6, .7), (-37.7, 1.3, 1.75, 5.6, .7)], 'steel', crease=35)
for x, z in ((-21.4, 8.1), (-25, 7.2)):
    screws([(x, z - 2)], 1.55, .3)
cut([(-4.4, 4.6), (2.4, 4.6), (2.0, 2.4), (1.7, -4.6), (1.2, -5.4), (-2.6, -5.4), (-3.0, -4.6), (-2.4, 1.0), (-3.4, 3.2)], 1.5, 'wood', .55, crease=50)       # rear grip
screws([(-.6, -3.2), (-.4, 2.6)], 1.5, .3)
guard(2.2, 8.4, 4.5, 1.0)
trigger(5.2, 4.4)
with At((13.5, 0, 0)):                                                        # front grip, a wooden stick
    lathe([(.02, -5.6), (1.3, -5.4), (1.6, -4.6), (1.35, -2), (1.45, 1), (1.3, 2.6), (1.7, 3.2), (1.7, 4.5)], 'wood', 18, 50, False, False)
    lathe([(1.75, 3.0), (1.95, 3.2), (1.95, 3.8), (1.75, 4.0)], 'steel', 18, 40, False, False)
with Node('magazine', (24.5, 0, 5)):                                          # the half moon
    t = np.linspace(math.pi * 1.02, math.pi * 2.02, 25)
    q = np.r_[np.c_[24.5 + np.cos(t) * 9.4, 4.6 + np.sin(t) * 9.4], np.c_[24.5 + np.cos(t[::-1]) * 4.0, 4.6 + np.sin(t[::-1]) * 4.0]]
    cut(q, 1.15, 'mag', .25, crease=28)
    for s in (-1, 1):
        t2 = np.linspace(math.pi * 1.08, math.pi * 1.95, 21)
        for r in (5.4, 7.9):
            tube(np.c_[24.5 + np.cos(t2) * r, np.full(21, s * 1.15), 4.6 + np.sin(t2) * r], .2, 'mag', 6)
        for k in range(7):                                                    # open windows show the rounds
            u = math.pi * (1.14 + k * .122)
            with At((24.5 + math.cos(u) * 6.65, s * 1.17, 4.6 + math.sin(u) * 6.65), (FRONT if s < 0 else BACK) @ turned(z=math.degrees(u) * (-s) + (90 if s < 0 else 90))):
                slab([rounded(1.0, 1.9, .4, 3)], -.2, .06, 'dark', .02)
                tube([(-.45 + .0, 0, .05), (.45, 0, .05)], .28, 'brass', 7)
with Node('bolt', (10, -1.7, 8.0)):
    tube([(9.6, -1.5, 8.2), (9.6, -3.2, 8.6), (9.6, -4.4, 8.9)], .38, 'steel', 9)
    with At((9.6, -4.8, 9.0)):
        lathe([(.02, -.75), (.6, -.55), (.75, 0), (.6, .55), (.02, .75)], 'steel', 14, 60, False, False)
cut([(6, 9.0), (18, 9.0), (18, 9.5), (6, 9.5)], .35, 'steel', .08)
cut([(-13.6, 8.8), (-11.0, 8.8), (-11.4, 10.8), (-12.6, 10.8)], .5, 'steel', .1, holes=[ring_(.35, 10, (-12.0, 10.1))])
cut([(69.0, 8.4), (72.0, 8.4), (71.0, 11.2), (70.0, 11.2)], .3, 'steel', .08)
along(70, 7.4, [(1.0, -.8), (1.45, -.7), (1.45, .7), (1.0, .8)], 'steel', 20)
along(56, 7.4, [(1.8, -.9), (2.2, -.7), (2.2, .7), (1.8, .9)], 'steel', 24)       # legs
block((56, 0, 5.2), (.7, 1.0, .5), 'steel', .15, 1)
for s in (-1, 1):
    a, b = np.array([56, s * .8, 5.0]), np.array([58.6, s * 9.0, -16.4])
    tube([a, b], .42, 'steel', 9)
    for u in (.15, .55):
        with At(a + (b - a) * u, upon(b - a)):
            lathe([(.42, -.6), (.65, -.5), (.65, .5), (.42, .6)], 'steel', 12, 40, False, False)
    with At(b):
        lathe([(.02, -.5), (1.2, -.4), (1.2, .0), (.6, .5), (.4, 1.0)], 'steel', 14, 40, False, False)
STUFF = dict(steel=metal(rgb('55564a'), .40, .7, 1, .9), mag=metal(rgb('45453a'), .44, .8, 3, .9), dark=plastic(rgb('0b0b0a'), .7, 5), brass=metal(rgb('a98a4a'), .3, .6, 7), wood=wood(rgb('8f6a35'), 9, (1, 9, 9), .45, .7, rgb('4b3216')))
finish('half_moon_gun', STUFF, 2048, sight=(3., .7, .3), lower=False, centre=False)
photograph('half_moon_gun', {'a': ((-6, -150, 40), (17, 0, 1), 42, SIZE), 'n': ((4, -52, 18), (12, 0, 4), 42, SIZE), 'b': ((90, 90, 40), (17, 0, 1), 42, SIZE)})
