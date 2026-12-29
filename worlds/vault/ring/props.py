"""Our own models with moving parts, from shapes/*.npz: python props.py writes props_parts.hpp, which tells the plugin where each part turns.
In the file every part is a shape around its own turning point, in the order of the list. shapes/kit.py has drawn it around that point already.
"""
from pathlib import Path
import numpy as np
import cast                                                              # finds the builder
import build as b

HERE, UNIT = Path(__file__).parent, 70.
PROPS = {**{f'Baby{k}': f'baby{k}' for k in range(4)}, 'Serum': 'serum', 'Stamp': 'stamp', 'Parcels': 'parcels', 'Hatch': 'hatch', 'Cabinet': 'cabinet'}       # the room is made in ring.py, because it is solid
ALIKE = {'Baby': 'baby0', 'Serum': 'serum', 'Stamp': 'stamp', 'Parcels': 'parcels', 'Hatch': 'hatch', 'Cabinet': 'cabinet'}                   # all babies have the same parts

LIFT = .75                                                               # lamps are weaker in the game than the sun over the drawing table

def parts(file, lift=1.):
    """Name, turning point and mesh of every part, in the game's units."""
    data = np.load(HERE / 'shapes' / f'{file}.npz')
    for name in map(str, data['names']):
        v, n, c, t, pivot = (data[f'{name}|{what}'] for what in 'vnctp')
        yield name, pivot * UNIT, b.mesh(v * UNIT, n, c ** lift, t)

def older(made, *sources): return not made.exists() or made.stat().st_mtime < max(source.stat().st_mtime for source in sources)

def written(folder):
    for prop, file in PROPS.items():
        if older(folder / f'{prop}.nif', HERE / 'shapes' / f'{file}.npz', Path(__file__)):
            (folder / f'{prop}.nif').write_bytes(b.model(f'FCRing{prop}', [b.Piece([mesh]) for _, _, mesh in parts(file, LIFT)]))

def header():
    lines = ['// Written by props.py: the parts of our models, in the order of their files, and where each one turns.', '#pragma once', '', 'namespace ring {', 'struct Part { const char* name; float x, y, z; };']
    for prop, file in ALIKE.items():
        lines += [f'inline constexpr Part {prop}Parts[] = {{'] + ['    {"%s", %.2ff, %.2ff, %.2ff},' % (name, *pivot) for name, pivot, _ in parts(file)] + ['};']
    (HERE / 'props_parts.hpp').write_text('\n'.join(lines + ['}', '']), encoding='utf8')

if __name__ == '__main__': header()
