"""An old light machine gun with a flat drum on top: a fat air jacket all along the barrel, a wooden butt and pistol grip, a ring sight on a post."""
from gun_parts_kit import *
along(24, 7.0, [(2.0, -.6), (3.3, -.4), (3.7, .4), (3.7, 40), (3.9, 40.3), (3.9, 41.6), (3.4, 42), (3.4, 47), (3.0, 47.4), (3.0, 45)], 'jacket', 36, start=True, end=True)
along(24, 7.0, [(1.1, 44), (1.1, 48.4), (.7, 48.6), (.5, 47)], 'steel', 18, end=True)
for k in range(5):                                                            # clamps round the jacket
    along(25.5 + k * 9.6, 7.0, [(3.7, -.55), (3.95, -.4), (3.95, .4), (3.7, .55)], 'steel', 36)
for k in range(8):                                                            # cooling fins seen at the front end
    a = k * math.pi / 4 + .2
    block((69.0, math.cos(a) * 2.1, 7 + math.sin(a) * 2.1), (2.2, .12, .95), 'steel', .03, 0, turned(x=math.degrees(a) + 90))
cut([(-13, 3.6), (22, 3.6), (24.6, 4.8), (24.6, 9.2), (22, 9.8), (-12, 9.8), (-14.6, 8.6), (-14.6, 5)], 2.1, 'steel', .3)
cut([(-10, 5.2), (20, 5.2), (20, 8.4), (-10, 8.4)], 2.3, 'steel', .15)
screws([(x, z) for x in (-9, -2, 6, 13, 19.4) for z in (5.6, 8.0)], 2.3, .28)
cut([(-14, 9.6), (-4, 9.6), (-4, 10.6), (-13, 10.6)], 1.2, 'steel', .2)
with Node('magazine', (13, 0, 10)):                                           # the drum lies flat on top
    with At((13, 0, 10.0)):
        lathe([(8.6, 0), (9.6, .25), (9.8, .7), (9.8, 3.6), (9.4, 4.2), (8.4, 4.4), (8.0, 4.1), (3.2, 4.9), (2.8, 5.5), (2.0, 5.7), (1.9, 5.2), (.02, 5.2)], 'mag', 48, 28, True, False)
        for k in range(24):                                                   # pressed ribs like the spokes of a pan
            a = k * math.pi / 12
            block((math.cos(a) * 5.7, math.sin(a) * 5.7, 4.65), (2.0, .22, .16), 'mag', .08, 0, turned(z=math.degrees(a)) @ turned(y=8))
        for k in range(32):
            a = k * math.pi / 16
            block((math.cos(a) * 9.8, math.sin(a) * 9.8, 2.1), (.12, .32, 1.25), 'mag', .05, 0, turned(z=math.degrees(a)))
        pipe([(-1.5, 0, 5.3), (-1.5, 0, 7.0), (1.5, 0, 7.0), (1.5, 0, 5.3)], .24, 'steel', 7, .6, 3)
body([(-14.2, 6.6, 1.9, 2.7, .7), (-17, 6.0, 1.8, 2.6, .8), (-22, 4.6, 1.8, 2.9, .9), (-30, 2.4, 2.0, 4.4, .9), (-39.6, .1, 2.1, 6.0, .9), (-40.2, .0, 2.0, 5.8, .8)], 'wood')
body([(-40.2, 0, 2.05, 6.0, .8), (-41.0, -.1, 2.05, 6.0, .8)], 'steel', crease=35)
screws([(-16.6, 6.2), (-24, 4.0)], 1.85, .32)
cut([(-3.4, 3.8), (2.2, 3.8), (1.7, 1.6), (2.0, -4.4), (1.3, -5.6), (-3.0, -5.6), (-3.7, -4.4), (-2.6, 0), (-3.4, 2)], 1.55, 'wood', .6, crease=50)
screws([(-1.0, -3.4), (-.6, 1.8)], 1.55, .3)
guard(2.0, 8.0, 3.7, .2)
trigger(4.8, 3.6)
with Node('bolt', (-4, -2.3, 7)):
    block((-4, -2.5, 6.8), (1.3, .3, .5), 'steel', .12, 1)
    tube([(-4.4, -2.6, 6.8), (-4.8, -4.6, 6.6)], .42, 'steel', 9)
    with At((-4.8, -4.8, 6.6), upon((-.2, -1, 0))):
        lathe([(.7, -.5), (.8, 0), (.7, .8), (.02, .9)], 'steel', 14, 50, False, False)
with At((64, 0, 10.6)):                                                       # ring sight on its post
    lathe([(.6, 0), (.5, .6), (.24, 1.0), (.2, 5.4)], 'steel', 10, 40, False, True)
    a = np.linspace(0, 2 * np.pi, 25)[:-1]
    for r in (.9, 2.0):
        tube(np.c_[0 * a, np.cos(a) * r, 7.2 + np.sin(a) * r], .13, 'steel', 6, closed=True)
    for u in (0, 1.571):
        tube([(0, math.cos(u) * 2, 7.2 + math.sin(u) * 2), (0, -math.cos(u) * 2, 7.2 - math.sin(u) * 2)], .09, 'steel', 5)
cut([(-9.0, 10.4), (-7.6, 10.4), (-7.8, 14.6), (-8.8, 14.6)], .9, 'steel', .12, holes=[ring_(.32, 10, (-8.3, 13.6))])
for x in (58, 30):                                                            # sling and leg fittings below
    cut([(x - 1.2, 3.5), (x + 1.2, 3.5), (x + .7, 1.4), (x - .7, 1.4)], .4, 'steel', .1, holes=[ring_(.4, 10, (x, 2.3))])
STUFF = dict(jacket=metal(rgb('4b4c49'), .38, .7, 1, .9), steel=metal(rgb('3f403e'), .36, .7, 3, .9), mag=metal(rgb('2f302d'), .42, .8, 5, .9), wood=wood(rgb('a5713f'), 7, (1, 9, 9), .42, .6, rgb('5b3416')))
finish('drum_gun', STUFF, 2048, sight=(3., .7, .3), lower=False, centre=False)
photograph('drum_gun', {'a': ((-6, -150, 46), (16, 0, 4), 42, SIZE), 'n': ((4, -56, 26), (10, 0, 6), 42, SIZE), 'b': ((90, 90, 40), (16, 0, 4), 42, SIZE)})
