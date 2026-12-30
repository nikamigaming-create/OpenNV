"""What the people of the swamp nail together again and again, wherever they live."""
import numpy as np

from kit.building import turn


def boards(b, chance, a, c, low, top, gaps=()):
    """A wall of sawn boards from one corner to the other, seen from outside while it runs against the clock. ``gaps``: doors and windows as
    (from, to, foot, head), along the wall."""
    a, c = np.array(a, float), np.array(c, float)
    long = np.linalg.norm(c - a)
    m = turn('z', np.degrees(np.arctan2(*(c - a)[::-1])))
    for s in np.arange(0, long - .05, .19):
        for low_, top_ in ([(low, top)] if not any(g[0] - .12 < s < g[1] - .05 for g in gaps) else [(low, g[2]) for g in gaps if g[0] - .12 < s < g[1] - .05 and g[2] > low] + [(g[3], top) for g in gaps if g[0] - .12 < s < g[1] - .05]):
            if chance.random() < .045: continue
            b.box('planks', (s, -.012, low_ + chance.uniform(0, .02)), (min(s + .182, long), .012, top_ - chance.uniform(0, .05)), .004, chance.uniform(.7, 1.), turned=m @ turn('x', chance.normal(0, .3)), at=(*a, 0))
    for z in (low + .3, top - .3): b.box('planks', (0, .012, z), (long, .07, z + .09), .006, .6, turned=m, at=(*a, 0))
    cut = [0, *(v for g in gaps if g[2] <= low for v in g[:2]), long]
    for s0, s1 in zip(cut[::2], cut[1::2]): b.solid_box((s0, -.05, low), (s1, .05, top), m, (*a, 0))


def lantern(b, at):
    """A storm lantern on its hook, burning."""
    x, y, z = at
    b.rod('steel', [(x, y + .2, z + .32), (x, y, z + .32), (x, y, z + .22)], .010, 6)
    b.turned('rust', [(.07, -.02), (.09, 0), (.09, .03), (.05, .04)], at, sides=14), b.turned('rust', [(.10, .18), (.03, .24), (0, .24)], at, sides=14)
    for a in np.linspace(0, 2 * np.pi, 5)[:-1]: b.rod('steel', [(x + .07 * np.cos(a), y + .07 * np.sin(a), z + .03), (x + .07 * np.cos(a), y + .07 * np.sin(a), z + .18)], .004, 5)
    b.turned('flame', [(0, .035), (.045, .045), (.055, .10), (.03, .165), (0, .18)], at, sides=14)
