"""The ground over the tunnels.

Where a road goes into the mountain the land has a trench, and the tube of the tunnel stands in it. Over it lies a lid with the
very shape and colour that the mountain has there, and with the same soils one over the other. One can land on it.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

from ..classic import nif
from .countries import FAINT
from .records import P, SELF, WORK, rec, sources, sub
from .tunnels import BEGINS, ENDS, WIDE

FIRST = SELF + 0x11d0
STEP = 128
FRONT = 72                                      # its near edge lies this much further in, behind the face of the wall
LIFT = .5                                       # from one soil to the next, so that they do not fight
REPEAT = 512                                    # units after which the picture of the ground begins again
ACROSS = ('NorthHigh', 'NorthLow', 'SouthHigh', 'SouthLow')


def places(r):
    """(number, middle, southern edge, northern edge) of the four trenches of a stretch."""
    near, far = r.mouths + BEGINS, r.mouths + ENDS
    for n, (end, x0) in enumerate((end, x0) for end in (1, -1) for x0 in (0, r.lane)):
        south, north = (near, far) if end > 0 else (-far, -near)
        yield n, x0, south, north


def path(r, n):
    return f'FCTheLongHaul\\lids\\{r.key}{ACROSS[n]}.nif'


def number(r, n):
    return FIRST + 4 * (r.number - 1) + n


@lru_cache(None)
def pictures():
    """The picture and the relief of every soil, by form number."""
    from .countries import MEADOW, TWIN
    sets, soils = {}, {}
    for source in sources():
        for form, said in source.named(b'TXST'):
            said = dict(said)
            sets[form] = tuple(said.get(name, b'').rstrip(b'\0').decode('cp1252') for name in (b'TX00', b'TX01'))
        for form, said in source.named(b'LTEX'):
            said = dict(said)
            if b'TNAM' in said:
                soils[form] = source.form(said[b'TNAM'])
    found = {form: sets[looks] for form, looks in soils.items() if looks in sets}
    found.update((ours, found[texture]) for texture, ours in TWIN.items())
    found.update((ours, found[texture]) for (texture, _), ours in MEADOW.items())
    return found


def meshes(surface, x0, south, north):
    """The mountain over one trench, seen from its middle at the height of nothing: a shape for each soil, from the bottom up."""
    west = x0 - WIDE
    left, low = round((west - surface.x0) / STEP) + 1, round((south - surface.y0) / STEP) + 1
    part = np.s_[low:low + round((north - south) / STEP) + 1, left:left + round(2 * WIDE / STEP) + 1]
    inner = tuple(slice(one.start - 1, one.stop - 1) for one in part)            # the normals have no rim
    heights = surface.mountain[part] * 8.
    rows, columns = np.indices(heights.shape)
    x, y = west + STEP * columns - x0, south + STEP * rows - (south + north) / 2
    behind = np.sign(south) * np.where(rows == (0 if south > 0 else len(rows) - 1), FRONT, 0) * (abs(x) < WIDE)
    points = np.stack((x, y + behind, heights), 2).reshape(-1, 3).astype('f4')
    wide = heights.shape[1]
    at = (rows[:-1, :-1] * wide + columns[:-1, :-1]).ravel()
    triangles = np.concatenate((np.stack((at, at + 1, at + wide + 1), 1), np.stack((at, at + wide + 1, at + wide), 1)))
    uv = np.stack(((x + x0) / REPEAT, -(y + (south + north) / 2) / REPEAT), 2).reshape(-1, 2)
    uv -= np.floor(uv.min(0))
    normals = nif.unit(surface.normals[inner].reshape(-1, 3).astype('f4'))
    made, total = [], 0
    shares = [(soil, share[part]) for soil, share in surface.mountain_shares.items() if share[part].max() > FAINT]
    # The one with the most land lies at the bottom, because that is the one that still shows from afar.
    for n, (soil, share) in enumerate(sorted(shares, key=lambda one: -one[1].sum())):
        picture, relief = pictures()[soil]
        total = total + share
        cover = np.clip(share / np.maximum(total, 1e-6), 0, 1) if n else np.ones(heights.shape)
        colours = np.concatenate((surface.mountain_color[part] / 255., cover[..., None]), 2).reshape(-1, 4).astype('f4')
        shown = triangles[(cover.reshape(-1)[triangles] > 0).any(1)]
        skin = nif.Skin('textures\\' + picture, 'textures\\' + relief, blend=n > 0, layered=n > 0)
        made.append(nif.Mesh(skin, points + np.array((0, 0, n * LIFT), 'f4'), normals, uv.astype('f4'), colours, shown))
    return made


def build(scene):
    """Makes the four lids of a stretch and puts them on. They lie ready until the whole land is written."""
    r, t = scene.r, scene.terrain
    for n, x0, south, north in places(r):
        made = meshes(t, x0, south, north)
        file = WORK / 'lids' / path(r, n).rsplit('\\', 1)[1]
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(nif.static(f'{r.key}{ACROSS[n]}', made, (made[0].v, made[0].t)))
        scene.stat(number(r, n), x0, (south + north) / 2, 0, inside=True)


def definitions(only=()):
    from .atlas import REGIONS
    return b''.join(rec('STAT', number(r, n), sub('EDID', f'FCWLid{r.number}{ACROSS[n]}') +
                        sub('OBND', P('<6h', -WIDE, (BEGINS - ENDS) // 2, 0, WIDE, (ENDS - BEGINS) // 2, 4000)) + sub('MODL', path(r, n)))
                    for r in REGIONS if not only or r.number in only for n, *_ in places(r))


def write(data, only=()):
    from .atlas import REGIONS
    for r in REGIONS:
        if only and r.number not in only:
            continue
        for n, *_ in places(r):
            file = Path(data) / 'meshes' / path(r, n).replace('\\', '/')
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes((WORK / 'lids' / file.name).read_bytes())
