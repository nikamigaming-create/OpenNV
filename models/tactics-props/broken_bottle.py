"""A bottle broken off in a slant below its shoulder, held by the neck: thick green glass with one long splinter."""
from prop_kit import *
SIDES = 60
a = np.arange(SIDES) * 2 * np.pi / SIDES
pick = np.random.default_rng(21)
c = np.c_[np.cos(a), np.sin(a)]
# the break: it slants, and between a few corners of its own the glass broke straight or hollow
corner = np.sort(np.r_[.02, .35, .62, 1.05, 1.28, 1.9, 2.15, 2.9, 3.2, 3.95, 4.2, 4.65, 5.3, 5.55, 6.0])
tall = np.array([.4, 2.6, .9, 4.3, 5.9, 2.2, 2.9, .1, .9, -.6, .8, -.3, -.8, .7, -.2])
rim = np.interp(a, np.r_[corner - 2 * np.pi, corner, corner + 2 * np.pi], np.tile(tall, 3))
rim = 9.3 + rim + .9 * np.cos(a - 1.3) + pick.uniform(-.16, .16, SIDES)
near = np.min(np.abs(a[:, None] - corner[None]), 1)
rim -= .35 * np.sin(np.clip(near / .3, 0, 1) * np.pi)
outer = [(1.22, -6.0), (1.46, -5.9), (1.52, -5.6), (1.46, -5.3), (1.34, -5.15), (1.60, -4.9), (1.64, -4.5), (1.60, -4.1), (1.36, -3.9), (1.36, -2.4), (1.42, -.6), (1.56, 1.2), (1.86, 2.8), (2.36, 4.2), (2.86, 5.4), (3.22, 6.5), (3.36, 7.4)]
wave = 1 + .006 * np.sin(a * 3 + 1) + .004 * np.sin(a * 7)
ring = lambda r, z: np.c_[c * r * wave[:, None], np.full(SIDES, z)]
to = lambda r, t: np.c_[c * r * wave[:, None], 7.4 + (rim - 7.4) * t]
lean = .10 * np.sin(a * 11)
inner = [np.c_[c * 3.02, rim - .18 + lean], to(3.02, .5)] + [ring(r, z) for r, z in ((3.02, 7.3), (2.86, 6.4), (2.52, 5.4), (2.02, 4.1), (1.54, 2.7), (1.22, 1.1), (1.08, -.6), (1.02, -2.4), (1.0, -5.9), (1.22, -6.0))]
loft(inner, 'glass', False, False, 60, flip=True)                             # inside first: it is seen through the outside
outer = outer[:12] + [(1.86, 2.8), (2.30, 4.0), (2.46, 4.35), (2.62, 4.5), (2.74, 4.8), (2.84, 5.0), (3.02, 5.15), (3.10, 5.5), (3.24, 6.3), (3.36, 7.4)]
loft([ring(r, z) for r, z in outer] + [to(3.38, t) for t in (.5, 1)], 'glass', False, False, 60)
loft([to(3.38, 1) - (0, 0, .10), to(3.40, 1), np.c_[c * 3.22, rim + .02 + lean], np.c_[c * 3.0, rim - .18 + lean], np.c_[c * 2.99, rim - .30 + lean]], 'edge', False, False, 25)
CLEAR['glass'] = (rgb('0a6a2a'), .62, .05, .0, 0)


def edge(d):
    """Where it broke: shell-shaped steps in thick bright green glass."""
    d.c[:] = rgb('4fae74')
    d.lay(rgb('b9ecc8'), ramp(d.fuzz(.35, 1, 4) + d.edge * .5, .2, .9) * .8)
    d.lay(rgb('0f5a2c'), ramp(-d.fuzz(.5, 3, 4), .2, .8) * .6)
    d.r[:], d.h[:] = .14, d.fuzz(.18, 5, 3) * .02


STUFF = dict(edge=edge)
finish('broken_bottle', STUFF, 256, sight=(2., .3, .15), lower=False, centre=False)
P = SIZE
photograph('broken_bottle', {'a': ((-20, -34, 20), (0, 0, 4), 40, P), 'b': ((16, -16, 34), (0, 0, 5), 40, P), 'c': ((26, 30, 10), (0, 0, 4), 40, P), 'n': ((-10, -16, 15), (0, 0, 8), 42, P)})
