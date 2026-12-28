"""Nine beams of light across a doorway; each goes out by itself."""
from prop_kit import *
UNIT[0] = 5.
CLEAR['core'] = (rgb('90f4ff'), 1., .3, 0, 7.)
for q, share in enumerate((.26, .13, .06)):
    CLEAR[f'halo_{q + 1}'] = (rgb('30c8e0'), share, .5, 0, 1.8)
for k in range(9):
    z = 3.4 + k * 6.55
    with Node(f'beam_{k + 1}', (0, 0, z)):
        tube([(x, 0, z) for x in np.linspace(-14.2, 14.2, 7)], .16, 'core', 8)
        for q, r in enumerate((.32, .55, .85)):
            tube([(x, 0, z) for x in np.linspace(-14.2, 14.2, 5)], r, f'halo_{q + 1}', 12, start=False, end=False)
    for s in (-1, 1):                                                         # where it leaves the wall
        with At((s * 15, 0, z), upon((-s, 0, 0))):
            slab([rounded(1.9, 2.6, .4, 3)], 0, .30, 'plate', .1)
            lathe([(.95, .2), (.95, .75), (.78, .92), (.55, .92), (.42, .5), (.01, .4)], 'nozzle', 20, 35, False, False)
            for u, v in ((-.65, -1.0), (.65, 1.0)):
                rivets([(u, v, .3)], (0, 0, 1), .13)
    out = .10 + (8 - k) * .10
    keys = [(0, (0, 0, 0), (0, 0, 0), 1)] + ([(out, (0, 0, 0), (0, 0, 0), 1)] if out else []) + [(out + .08, (0, 0, 0), (0, 0, 0), (1, .02, .02)), (1.1, (0, 0, 0), (0, 0, 0), (.001, .001, .001))]
    CLIPS.setdefault('open', {})[f'beam_{k + 1}'] = keys


def nozzle(d):
    steel_of(rgb('4a4440'), 3, .4, .7)(d)
    d.shine(rgb('7ff4ff'), ramp(d.q[:, 1], 1.05, 1.5) * .9)


LOOSE.update(f'beam_{k + 1}' for k in range(9))
finish('beams', dict(plate=steel_of(rgb('5c4f45'), 1, .42, .8, share=.15), nozzle=nozzle, rivet=metal(rgb('8d857a'), .4, .7, 5)), 512, sight=(2., .4, .2), lower=False)
V = SIZE
photograph('beams', {'a': ((-40, -80, 50), (0, 0, 30), 44, V), 'n': ((6, -9, 16), (13, 0, 12), 40, V)})
