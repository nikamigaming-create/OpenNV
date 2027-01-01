"""What stands beyond the loaded squares: the same models that stand there when one arrives, thinned out.

The game draws the things round the traveller itself. Further out it only draws what lies in these tiles, and it takes a
square out of them as soon as that square loads. So a far thing stands where the near one stands and has its shape and
its colours. The Fallout 1 and 2 worlds use the same writer.
"""
import numpy as np

from ..classic import far
from .records import DATA, sources
from .strewn import turned

SEEN = 300                  # the smallest thing that still shows at the edge of the loaded squares
KINDS = (b'STAT', b'MSTT', b'TREE', b'ACTI', b'FURN', b'DOOR')


def models(wanted):
    """Which model each base wears, as the far writer names them."""
    found = {}
    for source in sources():
        for kind in KINDS:
            for base, fields in source.named(kind):
                if base in wanted:
                    found[base] = dict(fields).get(b'MODL', b'')[:-1].decode('cp1252').replace('\\', '/').lower().removesuffix('.nif')
    return {base: name for base, name in found.items() if name}


def cook(scene):
    """Writes the tiles of one stretch."""
    names = models({row[0] for row in scene.distant})
    shapes = far.stock(names.values())
    placed = []
    for base, x, y, z, turn, scale in scene.distant:
        shape = shapes.get(names.get(base))
        if shape is not None and np.ptp(shape[0], axis=0).max() * scale >= SEEN:
            placed.append((shape, x, y, z, turned(*turn), scale))
    tiles, triangles, fullest, thinned = far.write(scene.r.key, DATA, placed)
    print(scene.r.key, tiles, 'far tiles', len(placed), 'things', triangles, 'triangles, at most', fullest, 'in one,', thinned, 'of them thinned', flush=True)
