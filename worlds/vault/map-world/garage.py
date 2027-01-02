"""The salvage garage in the truck yard: one of Nellis's round huts with its front taken off, so that a truck can drive in.

The hut is the game's own, outside and inside. Its shapes are read on the PC of whoever builds this, and never stored here.
The model runs along y from its open front at 0. Around the hatch in the station lies a frame of the same hazard paint.
"""
import io
import numpy as np
import build as b
import shapes
from worlds import nif_shapes
from worlds.classic import nif

HUTS = tuple(f'meshes\\architecture\\nellis afb\\{name}.nif' for name in ('nvnellisquonsethut02', 'nvnellisquonsethutint01'))
SIZE = 1.25                                                            # Nellis built them for beds, not for trucks
FRONT = 20                                                             # whatever stands this near to the front was the front
CONCRETE = nif.Skin('textures\\architecture\\wasteland\\concreteslab01.dds', 'textures\\architecture\\wasteland\\concreteslab01_n.dds')
HAZARD = nif.Skin('textures\\dlcpitt\\clutter\\dlcpittcaution01.dds', 'textures\\dlcpitt\\clutter\\dlcpittcaution01_n.dds')

def sheet(low, high, z, skin, tile, shade=1.):
    """A flat rectangle seen from above."""
    (x0, y0), (x1, y1) = low, high
    v = np.array([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], float)
    return nif.Mesh(skin, v, np.tile((0., 0, 1), (4, 1)), v[:, :2] / tile, np.tile((shade, shade, shade, 1.), (4, 1)), np.array([(0, 1, 2), (0, 2, 3)]))

def shell():
    """Both skins of the hut without their front."""
    for raw in map(shapes.taken({*HUTS}).get, HUTS):
        for part in nif_shapes.read_stream(io.BytesIO(raw)):
            triangles = part['t'][part['v'][part['t']][..., 1].max(1) > FRONT]
            if part['name'].startswith('Plane') or not len(triangles): continue
            used, again = np.unique(triangles, return_inverse=True)
            colour = np.ones((len(part['v']), 4)) if part['col'] is None else part['col']
            diffuse, bump = part['mat']['tex'][:2]
            yield nif.Mesh(nif.Skin(diffuse, bump), part['v'][used] * SIZE, part['n'][used], part['uv'][used], colour[used], again.reshape(-1, 3))

def meshes():
    wide, deep = 322 * SIZE, 1026 * SIZE
    floor = [sheet((-wide, 0), (wide, deep), 2, CONCRETE, 430, .95), sheet((-wide, -260), (wide, 0), 1.5, CONCRETE, 430)]
    mouth = [sheet((-wide, -34), (wide, 0), 2.6, HAZARD, 128)]
    return [*shell(), *floor, *mouth]

def made():
    parts = meshes()
    return b.model('FCStopGarage', [b.Piece(parts)], b.together(parts))

def hatch_frame(x, y, z, inner=66, wide=24):
    """Hazard paint around the way down."""
    outer = inner + wide; strip = lambda low, high: sheet((x + low[0], y + low[1]), (x + high[0], y + high[1]), z, HAZARD, 96)
    return [strip((-outer, -outer), (outer, -inner)), strip((-outer, inner), (outer, outer)), strip((-outer, -inner), (-inner, inner)), strip((inner, -inner), (outer, inner))]

def placed(x, y, z, turn):
    """Its triangles where it stands, for the ground that people walk on."""
    v, t = b.together(meshes()); a = np.radians(turn)
    return np.c_[v[:, 0] * np.cos(a) + v[:, 1] * np.sin(a) + x, -v[:, 0] * np.sin(a) + v[:, 1] * np.cos(a) + y, v[:, 2] + z][t]
