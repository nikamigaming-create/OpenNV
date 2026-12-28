"""A thread knife: a ribbed grey handle, a bow of thin steel from its collar, and one thread that is almost not there from the bow's end back to the hilt."""
from prop_kit import *
lathe([(.02, -6.6), (1.2, -6.5), (1.45, -6.2), (1.45, -5.0), (1.3, -4.8), (1.28, -4.6)], 'steel', 24, 40, False, False)
prof = [(1.22, -4.8)]
for k in range(11):
    prof += [(1.22 + .03 * math.sin(k * .6), -4.6 + k * .78), (1.38 + .05 * math.sin(k * .3), -4.45 + k * .78), (1.38 + .05 * math.sin(k * .3), -4.1 + k * .78), (1.22 + .03 * math.sin(k * .6), -3.95 + k * .78)]
lathe(prof + [(1.22, 4.2)], 'grip', 28, 40, False, False)
lathe([(1.25, 4.0), (1.55, 4.2), (1.6, 5.2), (1.75, 5.5), (1.75, 6.5), (1.4, 6.9), (.6, 7.1), (.02, 7.1)], 'steel', 28, 40, False, False)
with At((1.5, 0, 6.0), upon((1, 0, 0))):
    lathe([(.7, -.3), (.7, .4), (.45, .6), (.02, .62)], 'steel', 14, 40, False, False)
bow = curve([(1.5, 0, 6.2), (3.6, 0, 7.0), (6.0, 0, 10.2), (7.4, 0, 16.0), (7.0, 0, 23.0), (4.4, 0, 29.0), (1.2, 0, 31.6), (-.6, 0, 31.4)], .8)
n = len(bow)
d = np.gradient(bow, axis=0)
strap(bow, .5, .24, 'steel', np.c_[d[:, 2], 0 * d[:, 0], -d[:, 0]])
with At((-.6, 0, 31.3)):
    lathe([(.02, -.6), (.34, -.5), (.34, .5), (.02, .6)], 'steel', 12, 40, False, False)
with At((0, 0, 7.0)):
    lathe([(.4, 0), (.4, .5), (.2, .8), (.02, .85)], 'brass', 12, 40, False, False)
tube([(-.55, 0, 31.0), (0, 0, 7.6)], .028, 'thread', 4)
block((-1.45, 0, 2.6), (.22, .34, .8), 'brass', .1, 1)                        # a slide that winds the thread
STUFF = dict(grip=rubber(rgb('6f6b62'), 1), steel=metal(rgb('b2b3b6'), .18, .5, 3, .4), brass=metal(rgb('a88a4c'), .3, .7, 5), thread=glows(rgb('cfe2ff'), 7, 0, .35))
finish('thread_knife', STUFF, 1024, sight=(2., .7, .25), lower=False, centre=False)
photograph('thread_knife', {'a': ((-16, -54, 18), (2, 0, 12), 42, SIZE), 'n': ((-7, -20, 6), (1, 0, 3), 40, SIZE)})
