"""The snow that lies about in the mountains of Fallout Tactics."""
import math

from mathutils import Vector, noise

from scenery import model


@model(('snow_heap_small', 2, 2, .9), ('snow_heap', 4, 4, 1.8), ('snow_heap_wide', 8, 8, 2.8), ('snow_heap_great', 16, 16, 4.6), ('snow_crust', 6, 4, 1.1), ('snow_crust_short', 4, 4, 1.1))
def snow_heap(s, wide, deep, high, stuff='snow'):
    """Drifted snow, or whatever else was heaped, that runs out thin at its uneven edge."""
    rings, sides = 7, 28
    seed = s.chance.random() * 90
    grid = []
    for ring in range(rings + 1):
        share = ring / rings
        row = []
        for at in range(sides + 1):
            a = math.tau * at / sides
            edge = .8 + .2 * noise.noise(Vector((math.cos(a) * 1.4, math.sin(a) * 1.4, seed))) * 1.6
            x, y = math.cos(a) * share * edge, math.sin(a) * share * edge
            up = (1 - share ** 2.6) * (.8 + .5 * noise.noise(Vector((x * 1.7, y * 1.7, seed + 7))))
            row.append((wide / 2 + x * wide / 2, deep / 2 + y * deep / 2, max(.02, up * high) if ring < rings else 0))
        grid.append(row)
    s.sheet(grid[::-1], .03, stuff)


@model()
def snow_rock(s):
    """A boulder and small stones half buried in a drift: 10, 9 and 8."""
    snow_heap(s, 10, 9, 6)
    s.stone((3.4, 3.6, 4.8), (4.6, 4, 4), 'stone_tan', .25, 3)
    s.stone((3.6, 4.6, 6.6), (3.8, 3.4, 1.4), 'snow', .15, 2)
    for x, y, z, size in ((1.6, 1.6, 1.2, 2), (3, 1.2, 1, 2.1), (2.6, 2.2, 2.4, 1.9), (4.2, 1.8, 1.8, 1.7), (1.4, 3, 2, 1.6)):
        s.stone((x, y, z), (size, size, size * .9), 'stone_tan', .22, 2, foot=0)


@model(('snow_spire', 4, 6, 1), ('snow_spires', 12, 4, 2), ('snow_spire_high', 13, 7, 1))
def snow_spire(s, wide, deep, count):
    """Snow that the wind has drawn up into points over a drift."""
    snow_heap(s, wide, deep, 2)
    for at in range(count):
        x = wide * (at + .5) / count + (.4 if count > 1 else 0)
        tall = (4 if deep < 7 else 7) * s.chance.uniform(.92, 1.05)
        path = [(x, deep * .55, .2), (x + .1, deep * .58, tall * .3), (x + .3, deep * .6, tall * .62), (x + .2, deep * .66, tall)]
        s.rod(path, [min(wide / count, deep) * .36, min(wide / count, deep) * .2, .42, .08], 'snow', 10, True, 1.3)
        s.rod([(x + .8, deep * .5, .2), (x + .9, deep * .5, tall * .34), (x + .8, deep * .52, tall * .56)], [.9, .42, .06], 'snow', 9)
