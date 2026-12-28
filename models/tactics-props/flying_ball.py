"""A steel ball that flies by itself: polished, two hooked blades spring out in front, a drill on its brow, a cluster of small lenses."""
from prop_kit import *
R = 5.0
C = np.array([0, 0, R])
lathe_ = At(C)
with lathe_:
    prof = [(R * math.sin(a), -R * math.cos(a)) for a in np.linspace(.03, 1.50, 14)] + [(R - .10, -.12), (R - .10, .12)] + [(R * math.sin(a), -R * math.cos(a)) for a in np.linspace(1.64, 3.11, 14)]
    lathe(prof, 'ball', 48, 30, True, True)
    for s in (-1, 1):                                                         # blades out of slots, low in front
        way = np.array([s * .78, -.55, -.28])
        way /= np.linalg.norm(way)
        side = np.cross((0, 0, 1.), way)
        side /= np.linalg.norm(side)
        up = np.cross(way, side)
        with At(way * (R - .4), np.stack([side, way, np.cross(side, way)], 1)):
            slab([rounded(2.6, 1.6, .35, 3, (0, 0))], -.75, .75, 'dark', .15) if False else None
            slab([np.array([(-.62, -.5), (.62, -.5), (.62, 3.0), (2.0, 2.0), (1.35, 4.2), (.95, 6.8), (0, 8.6), (-.95, 6.8), (-1.35, 4.2), (-2.0, 2.0), (-.62, 3.0)])], -.17, .17, 'blade', .15, crease=20)
        with At(way * (R - .18), upon(way)):
            lathe([(1.35, -.4), (1.35, .3), (1.05, .45), (.95, .2), (.02, .1)], 'dark', 18, 40, False, False)
    drill = np.array([.42, -.50, .78])
    with At(drill / np.linalg.norm(drill) * (R - .25), upon(drill)):
        lathe([(1.7, -.3), (1.7, .4), (1.35, .6)], 'steel', 24, 40, False, True)
        rows = []
        for k in range(23):
            u = k / 22
            a = np.linspace(0, 2 * np.pi, 19)[:-1]
            r = (1.3 * (1 - u) ** .85 + .03) * (1 + .20 * np.sin(3 * a - u * 9))
            rows.append(np.c_[np.cos(a) * r, np.sin(a) * r, np.full(18, .5 + 5.2 * u)])
        loft(rows, 'steel', False, True, 50)
    for k, (x, z, r) in enumerate(((-.38, .30, .85), (-.62, .02, .5), (-.12, .1, .42))):     # lenses
        way = np.array([x, -math.sqrt(1 - x * x - z * z), z])
        with At(way * (R - .1), upon(way)):
            lathe([(r + .22, -.3), (r + .22, .22), (r, .32), (r - .06, .12)], 'steel', 20, 40, False, False)
            lathe([(r - .04, .1), (r * .6, .26), (.02, .32)], 'lens', 18, 70, False, False)
    for k in range(6):                                                        # vents behind
        a = -.62 + k * .25
        way = np.array([math.sin(a), math.cos(a), .25])
        with At(way / np.linalg.norm(way) * (R + .0), upon(way)):
            slab([rounded(.45, 2.4, .2, 3)], -.3, .1, 'dark', .05)
    way = np.array([.1, .1, -1.])
    pipe([way * 4.6 + (0, -1.4, 0), (.4, -2.6, -4.7), (1.0, -4.0, -4.4)], .16, 'steel', 6, .6, 3)     # a small feeler below
STUFF = dict(ball=metal(rgb('b1aca4'), .14, .6, 1, .5), blade=metal(rgb('c0bfba'), .18, .5, 3, .4), steel=metal(rgb('8c857a'), .30, .7, 5), dark=metal(rgb('24211f'), .5, .7, 7), lens=glows(rgb('ff3a16'), 9, 0, 1.))
finish('flying_ball', STUFF, 1024, sight=(3., .7, .3))
photograph('flying_ball', {'a': ((-9, -32, 13), (.4, -1, 4.6), 38, SIZE), 'n': ((-5, -17, 9), (.4, -1, 5.4), 42, SIZE)})
