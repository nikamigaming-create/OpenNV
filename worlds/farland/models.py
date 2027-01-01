"""How a thing looks from far off: its own shape in few triangles, or for a plant two crossed pictures of it."""
import functools
import hashlib
import io
import pickle
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

import numpy as np
from PIL import Image

from .. import nif_shapes
from ..classic.far import largest, nif_parts
from ..classic.thin import thin

BLENDS, CUTS = 1, 512                           # what the alpha flags of a model say
FEWEST, MOST, UNITS = 16, 1000, 6                # triangles of a far model: one for so many units of its longest side, within bounds
PLANT = 128                                     # pixels along the picture of a plant
SOLID = 110                                     # how opaque a pixel has to be to show, of 255
HOLLOW, FLAT = .5, .25                          # a plant fills less than so much of its outline, and is at least so high for its width
STILL_AS_WIDE = .85                             # how much of its width and height a far look has to keep
TALLEST_PLANT = 900                             # units that two crossed pictures may stand for
LEAVES = .4                                     # how much of a plant one can see through, where a truck has a tenth at most
SPOTS = np.array([(a, b, 1 - a - b) for a in (.1, .3, .5, .7) for b in (.1, .3, .5, .7) if a + b < 1])     # places inside a triangle
HIGH_SUN = np.array([(.643 * np.cos(a), .643 * np.sin(a), .766) for a in np.arange(0, 2 * np.pi, np.pi / 12)])       # from everywhere round, 50 degrees up
SKYLIGHT = .1                                   # what reaches a leaf that the sun does not, next to a sun of 1
OURS = 'Filthy Casuals'                         # who made a model, in its own header


@dataclass(frozen=True)
class Part:
    """The triangles of a model that wear one picture."""
    points: np.ndarray
    normals: np.ndarray
    uv: np.ndarray
    colours: np.ndarray                         # red, green, blue and how solid
    triangles: np.ndarray
    picture: str                                # a file below the folder of the land, or ``drawn:`` and the name of a plant
    cut: bool                                   # the picture has holes
    relief: str = ''

    def rows(self):
        return self.points, self.normals, self.uv, self.colours, self.triangles


@dataclass(frozen=True)
class Model:
    parts: tuple
    drawn: np.ndarray = None                    # a plant as it looks from the south and from the east, side by side

    def reach(self):
        """How far it goes along each axis in units. Points that no triangle uses do not count."""
        return np.ptp(np.concatenate([part.points[part.triangles.reshape(-1)] for part in self.parts]), axis=0) if self.parts else np.zeros(3)

    def area(self):
        """Its whole surface in square units."""
        return sum(area(part).sum() for part in self.parts)

    @property
    def size(self):
        """The longest side in units."""
        return float(self.reach().max())


def opened(raw, blends=False, others=None):
    """Every solid part of a model file, and with ``blends`` also what blends, which is how the game's own far models show their holes.

    ``others``: (picture, relief) for the shapes that wear others than those in the file, by name.
    """
    if OURS.encode() in raw[:200]:
        return [Part(points, normals, uv, colours, triangles, picture, bool(alpha & CUTS))
                for points, normals, uv, colours, triangles, picture, alpha in nif_parts(raw) if picture and alpha & (BLENDS | CUTS) != BLENDS]
    parts = []
    for shape in nif_shapes.read_stream(io.BytesIO(raw)):
        look, count = shape['mat'], len(shape['v'])
        if others and shape['name'] in others:
            look = look | dict(tex=['textures\\' + picture if picture else '' for picture in others[shape['name']]])
        if shape['hidden'] or not look['tex'] or not look['tex'][0] or shape['uv'] is None or look['blend'] and look['cutoff'] is None and not blends:
            continue
        normals = shape['n'] if shape['n'] is not None else np.tile((0., 0, 1), (count, 1))
        colours = shape['col'] if shape['col'] is not None else np.ones((count, 4))
        relief = look['tex'][1] if len(look['tex']) > 1 else ''
        parts.append(Part(*(a.astype('f4') for a in (shape['v'], normals, shape['uv'], colours)), shape['t'].astype('i4'),
                          nif_shapes.norm(look['tex'][0]), look['blend'] or look['cutoff'] is not None, nif_shapes.norm(relief) if relief else ''))
    return parts


def wanted(size):
    """How many triangles something so many units long gets."""
    return int(np.clip(size / UNITS, FEWEST, MOST))


def area(part):
    a, b, c = (part.points[part.triangles[:, i]] for i in range(3))
    return np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2


def leafy(parts, want, picture_of):
    """A plant is mostly holes between leaves that are cut out of a picture, with far more of them than a far model can have.
    A truck or a house may wear such pictures too, and has hardly any holes."""
    if sum(len(part.triangles) for part in parts) <= want:
        return False
    holes = sum(area(part) @ _holes(part, picture_of) for part in parts if part.cut)
    return holes > LEAVES * sum(area(part).sum() for part in parts)


def _holes(part, picture_of):
    """How much of each triangle one can see through."""
    solid = np.asarray(picture_of(part.picture).convert('RGBA'))[..., 3] >= SOLID
    high, wide = solid.shape
    spots = np.einsum('sc,tck->tsk', SPOTS, part.uv[part.triangles]) % 1
    return 1 - solid[(spots[..., 1] * high).astype(int) % high, (spots[..., 0] * wide).astype(int) % wide].mean(1)


def _colour(parts, picture_of):
    """The red, green and blue that a whole model has on average, as it stands there and not only as its pictures are."""
    total, surface = np.zeros(3), 0.
    for part in parts:
        picture = np.asarray(picture_of(part.picture).convert('RGBA'), 'f8').reshape(-1, 4)
        shown = picture[picture[:, 3] >= SOLID, :3] if part.cut else picture[:, :3]
        if len(shown):
            size = area(part)
            total += shown.mean(0) * (size @ part.colours[part.triangles, :3].mean(1))
            surface += size.sum()
    return total / max(surface, 1e-6)


def _tinted(parts, like, picture_of):
    """The game's own far models are lit like nothing round them. They get the average colour of the real one."""
    share = np.clip(_colour(like, picture_of) / np.maximum(_colour(parts, picture_of), 1), .1, 1)
    return [replace(part, colours=part.colours * np.append(share, 1).astype('f4')) for part in parts]


def _painted(part):
    """The colour that is painted onto a part itself, on average over its surface."""
    size = area(part)
    return size @ part.colours[part.triangles, :3].mean(1) / max(size.sum(), 1e-6)


def _as_bright(few, real):
    """Corners are painted darker than walls, and with few triangles nearly every point is a corner. Left like that, a wall
    jumps from dark to light where the real one takes over."""
    wanted_paint = _painted(real)
    for _ in range(4):                          # what is white already cannot take its share, and the others take it over
        share = np.append(wanted_paint / np.maximum(_painted(few), .01), 1)
        few = replace(few, colours=np.clip(few.colours * share, 0, 1).astype('f4'))
    return few


def far_model(name, parts, picture_of, instead=()):
    """The far look of a model out of all its solid parts. ``picture_of`` opens a picture by its name.

    ``instead``: the parts of the game's own far model. It steps in where the real one would lose whole walls.
    """
    if not parts:
        return Model(())
    whole = Model(tuple(parts))
    size, reach = whole.size, whole.reach()
    want = wanted(size)
    upright = reach[2] > FLAT * size            # a road lies flat, and from the side it would be a line
    if upright and leafy(parts, want, picture_of):
        return plant(name, parts, picture_of)
    few = thin([part.rows() for part in parts], want, 2., float(np.clip(size * .04, 8, 90)))
    kept = [_as_bright(Part(*row, part.picture, part.cut, part.relief), part) for part, row in zip(parts, few) if row is not None]
    if not kept:
        return Model(())
    most = int(2.5 * want)
    count = sum(len(part.triangles) for part in kept)
    if instead and count > most:
        if 2 * sum(len(part.triangles) for part in instead) < count:
            kept = _tinted(instead, parts, picture_of)
        else:
            most *= 2                           # the game's own would save little, and ours has the real windows and doors
    far = Model(tuple(_trimmed(kept, most)))
    if (far.reach() >= STILL_AS_WIDE * reach).all() and far.area() > .5 * whole.area():
        return far
    if size < TALLEST_PLANT and upright:
        twigs = plant(name, parts, picture_of)  # single leaves, which would leave a bare trunk
        if (twigs.drawn[..., 3] >= SOLID).mean() < HOLLOW:
            return twigs
    return Model(tuple(_trimmed(kept, int(5 * want))))


def _trimmed(parts, most):
    """Whatever would not simplify keeps its largest triangles."""
    areas = np.concatenate([area(part) for part in parts])
    if len(areas) <= most:
        return parts
    keep = np.zeros(len(areas), bool)
    keep[np.argsort(-areas)[:most]] = True
    out, first = [], 0
    for part in parts:
        chosen = keep[first:first + len(part.triangles)]
        first += len(part.triangles)
        if chosen.any():
            used, again = np.unique(part.triangles[chosen], return_inverse=True)
            out.append(Part(part.points[used], part.normals[used], part.uv[used], part.colours[used], again.reshape(-1, 3), part.picture, part.cut, part.relief))
    return out


# ---- plants

def _light(normals, areas):
    """How bright a surface is on average under a high sun."""
    normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-6)
    return SKYLIGHT + (np.clip(normals @ HIGH_SUN.T, 0, 1).mean(1) @ areas) / max(areas.sum(), 1e-6)


def plant(name, parts, picture_of):
    """Two pictures of a plant that cross in its middle, each to be seen from both sides."""
    points = np.concatenate([part.points for part in parts])
    low, high = points.min(0), points.max(0)
    low[2] = max(low[2], min(0, high[2]))       # what grows underground stays there
    views = np.concatenate([_drawn(parts, picture_of, low, high, side) for side in (0, 1)], 1)
    corners, normals, uv, triangles = [], [], [], []
    middle = (low + high) / 2
    for side in (0, 1):
        for face in (1, -1):
            first = len(corners)
            for along, up in ((0, 0), (1, 0), (1, 1), (0, 1)):
                spot = middle.copy()
                spot[side] = (low, high)[along][side]
                spot[2] = (low, high)[up][2]
                corners.append(spot)
                lean = np.array((0., 0, .9))
                lean[1 - side] = .43 * (-face if side == 0 else face)
                normals.append(lean)
                uv.append(((along + side) / 2, 1 - up))
            # Seen from the south the x axis runs right, and seen from the east the y axis does.
            order = ((0, 1, 2), (0, 2, 3)) if face == 1 else ((0, 2, 1), (0, 3, 2))
            triangles += [tuple(first + k for k in triangle) for triangle in order]
    # The leaves of a real plant look every way and most of them lie in the shade. Its picture faces the sky and would be far too bright.
    real = _light(np.concatenate([part.normals[part.triangles].mean(1) for part in parts]), np.concatenate([area(part) for part in parts]))
    shade = min(1., real / _light(np.array(normals), np.ones(len(normals))))
    colours = np.tile(np.array((shade, shade, shade, 1), 'f4'), (len(corners), 1))
    part = Part(*(np.array(a, 'f4') for a in (corners, normals, uv)), colours, np.array(triangles, 'i4'), f'drawn:{name}', True)
    return Model((part,), views)


def _drawn(parts, picture_of, low, high, side, fine=2):
    """A plant straight from one side, without perspective and without light: red, green, blue and how solid."""
    count = PLANT * fine
    colour, depth = np.zeros((count, count, 4), 'f4'), np.full((count, count), np.inf)
    toward = 1 if side == 0 else -1             # from the south the near side has the smaller y, from the east the larger x
    for part in parts:
        picture = np.asarray(picture_of(part.picture).convert('RGBA').resize((256, 256), Image.Resampling.BOX), 'f4')
        across = (part.points[:, side] - low[side]) / max(1, high[side] - low[side]) * count
        down = (high[2] - part.points[:, 2]) / max(1, high[2] - low[2]) * count
        away = part.points[:, 1 - side] * toward
        for triangle in part.triangles:
            _fill(colour, depth, across[triangle], down[triangle], away[triangle], part.uv[triangle], part.colours[triangle], picture, part.cut)
    solid = colour[..., 3:] / 255
    small = lambda a: a.reshape(PLANT, fine, PLANT, fine, -1).mean((1, 3))
    share = small(solid)
    # As many pixels show as the plant really covers, or it would close up to a solid lump from afar.
    edge = max(.05, float(np.quantile(share, 1 - min(.98, share.mean()))))
    return np.concatenate((small(colour[..., :3] * solid) / np.maximum(share, 1e-3), np.clip(share / edge * (SOLID + 1) / 255, 0, 1) * 255), 2).astype('u1')


def _fill(colour, depth, x, y, away, uv, tint, picture, cut):
    """One triangle of a plant into its picture."""
    count = len(depth)
    left, right = max(0, int(x.min())), min(count, int(np.ceil(x.max())) + 1)
    top, bottom = max(0, int(y.min())), min(count, int(np.ceil(y.max())) + 1)
    whole = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
    if left >= right or top >= bottom or abs(whole) < 1e-6:
        return
    column, row = np.meshgrid(np.arange(left, right) + .5, np.arange(top, bottom) + .5)
    b = ((column - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (row - y[0])) / whole
    c = ((x[1] - x[0]) * (row - y[0]) - (column - x[0]) * (y[1] - y[0])) / whole
    share = np.stack((1 - b - c, b, c), 2)
    far = share @ away
    spot = np.floor((share @ uv) % 1 * 256).astype(int) & 255
    seen = picture[spot[..., 1], spot[..., 0]]
    here = np.s_[top:bottom, left:right]
    shows = (share >= -1e-6).all(2) & (far < depth[here]) & ((seen[..., 3] >= SOLID) if cut else True)
    depth[here][shows] = far[shows]
    colour[here][shows] = np.concatenate((seen[..., :3] * (share @ tint[:, :3]), np.full((*far.shape, 1), 255.)), 2)[shows]


# ---- all models of a land

MAKER = hashlib.sha1(b''.join(open(path, 'rb').read() for path in (__file__, thin.__code__.co_filename))).digest()
_shelf = None


def _open_shelf(shelf):
    global _shelf
    _shelf = shelf


@functools.lru_cache(64)
def _picture(name):
    raw = _shelf.read(name)
    return Image.open(io.BytesIO(raw)) if raw else Image.new('RGBA', (4, 4), (107, 102, 92, 255))


def _far(name):
    model, *others = name.split('|')                # see ``survey.dressed``
    raw = _shelf.read('meshes\\' + model)
    if raw is None:
        return name, None
    made_by_the_game = _shelf.read('meshes\\' + model[:-4] + '_lod.nif') if not others else None
    instead = opened(made_by_the_game, blends=True) if made_by_the_game else ()
    others = {shape: looks for shape, *looks in (other.split('=') for other in others)}
    return name, far_model(name, opened(raw, others=others), _picture, instead)


def models(names, shelf, keep, workers):
    """The far look of every model in ``names``. ``keep`` is a file that holds them until this code or an archive changes.

    What lies loose in the folder of the land is its own and made anew with it, so it is looked at every time.
    """
    stamp = MAKER, tuple((archive.path.name, archive.path.stat().st_size) for archive in shelf.archives)
    known = {}
    if keep.is_file():
        old, kept = pickle.loads(keep.read_bytes())
        known = {name: far for name, far in kept.items() if not (shelf.data / 'meshes' / name.split('|')[0]).is_file()} if old == stamp else {}
    missing = sorted(set(names) - set(known))
    if missing:
        with ProcessPoolExecutor(workers, initializer=_open_shelf, initargs=(shelf,)) as pool:
            known.update(pool.map(_far, missing, chunksize=8))
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_bytes(pickle.dumps((stamp, known), 5))
    return {name: known[name] for name in names}
