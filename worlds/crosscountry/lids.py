"""The ground over the tunnels.

Where a road goes into the mountain the land has a trench, and the tube of the tunnel stands in it. Over it lies a lid with the
very shape and colour that the mountain has there. Its soils are mixed into one picture, in the shares that the land has there:
the game blends soils on its land only, not on a model. One can land on it.
"""
import io
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from ..classic import nif
from .countries import FAINT
from .records import DATA, P, SELF, WORK, rec, sources, sub
from .tunnels import BEGINS, ENDS, WIDE

FIRST = SELF + 0x11d0
STEP = 128
FRONT = 72                                      # its near edge lies this much further in, behind the face of the wall
WIDTH, HEIGHT = 2048, 4096                      # of the picture, a little over a unit for each pixel
REPEAT = 512                                    # units after which the picture of the ground begins again
ACROSS = ('NorthHigh', 'NorthLow', 'SouthHigh', 'SouthLow')


def places(r):
    """(number, middle, southern edge, northern edge) of the four trenches of a stretch."""
    near, far = r.mouths + BEGINS, r.mouths + ENDS
    for n, (end, x0) in enumerate((end, x0) for end in (1, -1) for x0 in (0, r.lane)):
        south, north = (near, far) if end > 0 else (-far, -near)
        yield n, x0, south, north


def path(r, n):
    """Where its model lies among the models, and its picture among the pictures, both without an ending."""
    return f'FCTheLongHaul\\lids\\{r.key}{ACROSS[n]}'


def number(r, n):
    return FIRST + 4 * (r.number - 1) + n


@lru_cache(None)
def shelf():
    from ..farland.shelf import Shelf
    from .skyline import home
    return Shelf(DATA, home().games)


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


def spread(share, size):
    """A share of every post of the land as one of every pixel, from north to south as a picture has it."""
    return np.asarray(Image.fromarray(share[::-1].astype('f4')).transform(size, Image.Transform.EXTENT, (.5, .5, share.shape[1] - .5, share.shape[0] - .5), Image.Resampling.BILINEAR))


def mixed(shares, west, north, size, name):
    """The soils of a lid in one picture. ``name`` says which file of a soil to take."""
    across, down = ((np.arange(many) + .5) * long / many for many, long in zip(size, (2 * WIDE, ENDS - BEGINS)))
    once = [max(1, round(REPEAT * many / long)) for many, long in zip(size, (2 * WIDE, ENDS - BEGINS))]
    columns = np.floor((west + across) / REPEAT % 1 * once[0]).astype(int)
    rows = np.floor((down - north) / REPEAT % 1 * once[1]).astype(int)
    colour, total = np.zeros((size[1], size[0], 3), 'f4'), np.zeros((size[1], size[0], 1), 'f4')
    for soil, share in shares.items():
        tile = Image.open(io.BytesIO(shelf().read('textures\\' + name(soil)))).convert('RGB').resize(once, Image.Resampling.LANCZOS)
        part = spread(share, size)[..., None]
        colour += part * np.asarray(tile)[rows[:, None], columns]
        total += part
    return Image.fromarray(np.rint(colour / total).astype('u1'))


def lid(surface, x0, south, north, name):
    """The mountain over one trench, seen from its middle at the height of nothing, and its soils as two pictures."""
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
    uv = np.stack((columns / (wide - 1), 1 - rows / (len(rows) - 1)), 2).reshape(-1, 2).astype('f4')
    normals = nif.unit(surface.normals[inner].reshape(-1, 3).astype('f4'))
    colours = np.concatenate((surface.mountain_color[part] / 255., np.ones((*heights.shape, 1))), 2).reshape(-1, 4).astype('f4')
    shares = {soil: share[part] for soil, share in surface.mountain_shares.items() if share[part].max() > FAINT}
    picture = mixed(shares, west, north, (WIDTH, HEIGHT), lambda soil: pictures()[soil][0])
    relief = mixed(shares, west, north, (WIDTH // 2, HEIGHT // 2), lambda soil: pictures()[soil][1])
    skin = nif.Skin(f'textures\\{name}.dds', f'textures\\{name}_n.dds')
    return nif.Mesh(skin, points, normals, uv, colours, triangles), picture, relief


def build(scene):
    """Makes the four lids of a stretch and puts them on. They lie ready until the whole land is written."""
    from .signs import dds
    r, t = scene.r, scene.terrain
    ready = WORK / 'lids'
    ready.mkdir(parents=True, exist_ok=True)
    for n, x0, south, north in places(r):
        made, picture, relief = lid(t, x0, south, north, path(r, n))
        title = r.key + ACROSS[n]
        (ready / (title + '.nif')).write_bytes(nif.static(title, [made], (made.v, made.t)))
        dds(picture, title, ready)
        dds(relief, title + '_n', ready)
        scene.stat(number(r, n), x0, (south + north) / 2, 0, inside=True)


def definitions(only=()):
    from .atlas import REGIONS
    return b''.join(rec('STAT', number(r, n), sub('EDID', f'FCWLid{r.number}{ACROSS[n]}') +
                        sub('OBND', P('<6h', -WIDE, (BEGINS - ENDS) // 2, 0, WIDE, (ENDS - BEGINS) // 2, 4000)) + sub('MODL', path(r, n) + '.nif'))
                    for r in REGIONS if not only or r.number in only for n, *_ in places(r))


def write(data, only=()):
    from .atlas import REGIONS
    for r in REGIONS:
        if only and r.number not in only:
            continue
        for n, *_ in places(r):
            for kind, end in (('meshes', '.nif'), ('textures', '.dds'), ('textures', '_n.dds')):
                file = Path(data) / kind / (path(r, n).replace('\\', '/') + end)
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes((WORK / 'lids' / file.name).read_bytes())
