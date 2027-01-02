"""Everything that stands beyond the loaded squares, in the game's own far files: one sheet of pictures for a whole land, and one
file of shapes for sixteen squares, each part of which leaves when its square loads."""
import io
import math
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from PIL import Image

from ..classic.far import largest
from ..crosscountry import distance, horizon
from ..crosscountry.records import P
from ..crosscountry.strewn import turned
from .survey import CELL

SMALLEST = 60                                   # units: what is smaller does not show from the edge of the loaded squares
LANDMARK = 450                                  # units: what is larger still shows from where the game puts the other things away
HANGS = 250                                     # units over the ground from where a small thing stands against the sky, like a landmark
SQUARES = 4                                     # along a file
SHARPEST, NARROWEST, WIDEST = 5, 8, 512         # units to a pixel of the sheet, and pixels along one picture on it
PLANT_UNITS = 2.5                               # the same for a plant, which is all outline
SHEET = 8192                                    # pixels along the largest sheet, which takes 112 MB
USUAL_SHEET, A_LITTLE = 4096, 1.4               # one of 28 MB has to do if its pictures get only so many times coarser
REPEATS = 8                                     # how often a picture may repeat along one triangle
MOST = 65000                                    # points, and triangles, in one file
FLAT = 128, 128, 255, 0                         # the relief of something smooth that does not shine


@dataclass(frozen=True)
class Region:
    """What the writer of the files asks of a land."""
    key: str


@dataclass(frozen=True)
class Panel:
    """One picture on the sheet, repeated so many times along its side."""
    picture: str
    relief: str
    cut: bool
    repeats: int


@dataclass
class Dressed:
    """A far model with its place on the sheet."""
    points: np.ndarray
    normals: np.ndarray
    colours: np.ndarray
    uv: np.ndarray
    triangles: np.ndarray


# ---- the sheet

def panels(part):
    """Which panel each triangle of a part needs, and where its corners lie on it, from 0 to 1."""
    corners = part.uv[part.triangles]
    first = np.floor(corners.min(1) + .02)
    corners = corners - first[:, None]
    span = corners.max((1, 2))
    repeats = np.clip(2 ** np.ceil(np.log2(np.maximum(span - .04, 1e-3))), 1, REPEATS)
    corners = corners / np.maximum(repeats, span)[:, None, None]
    return repeats.astype(int), corners


def reach(part, repeats, corners):
    """How many units the whole panel would cover on each triangle."""
    a, b, c = (part.points[part.triangles[:, i]] for i in range(3))
    wide = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    u, v = corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]
    return np.sqrt(wide / np.maximum(np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]), 1e-6))


class Sheet:
    """All pictures of a land on one square. Each has a side that is a power of two and lies on a multiple of it, so that they
    stay apart in the smaller copies as well."""

    def __init__(self, models, scales, shelf):
        """``models`` by name, and ``scales``: how large the largest of each stands in the land."""
        self.shelf, self.drawn = shelf, {f'drawn:{name}': model.drawn for name, model in models.items() if model.drawn is not None}
        units = defaultdict(float)
        for name, model in models.items():
            for part in model.parts:
                repeats, corners = panels(part)
                covers = reach(part, repeats, corners) * scales[name] * (SHARPEST / PLANT_UNITS if part.picture in self.drawn else 1)
                for count in np.unique(repeats):
                    mine = repeats == count
                    panel = Panel(part.picture, part.relief, part.cut, int(count))
                    units[panel] = max(units[panel], float(np.quantile(covers[mine], .75)))
        self.size, self.places = self._laid_out(units)

    def _laid_out(self, units):
        """The side of the sheet, and for each panel where it begins and how large it is."""
        coarse = SHARPEST
        largest = USUAL_SHEET if _side(_sides(units, coarse * A_LITTLE)) <= USUAL_SHEET else SHEET
        while _side(_sides(units, coarse)) > largest:
            coarse *= 1.15
        self.coarse = coarse
        sides = _sides(units, coarse)
        size = _side(sides)
        places, at = {}, 0
        for panel in sorted(sides, key=lambda panel: (-sides[panel], repr(panel))):
            places[panel] = (*_corner(at), sides[panel])
            at += (sides[panel] // NARROWEST) ** 2
        return size, places

    def dress(self, model):
        """A far model with its points shared out between the panels that its triangles need."""
        points, normals, colours, uv, triangles, count = [], [], [], [], [], 0
        for part in model.parts:
            repeats, corners = panels(part)
            places = np.array([self.places[Panel(part.picture, part.relief, part.cut, int(n))] for n in repeats], 'f8')
            rim = np.maximum(1, places[:, 2] // 16)
            spots = places[:, None, :2] + rim[:, None, None] + corners * (places[:, 2] - 2 * rim)[:, None, None]
            corner = part.triangles.reshape(-1)
            rows = np.c_[corner, np.rint(spots.reshape(-1, 2) * 16)]
            _, first, again = np.unique(rows, axis=0, return_index=True, return_inverse=True)
            points.append(part.points[corner[first]])
            normals.append(part.normals[corner[first]])
            colours.append(part.colours[corner[first]])
            uv.append(spots.reshape(-1, 2)[first] / self.size)
            triangles.append(again.reshape(-1, 3) + count)
            count += len(first)
        colours = np.concatenate(colours).copy()
        colours[:, 3] = 1
        return Dressed(np.concatenate(points), np.concatenate(normals), colours, np.concatenate(uv), np.concatenate(triangles))

    def pictures(self):
        """The sheet itself and its relief at half the size."""
        colour = np.zeros((self.size, self.size, 4), 'u1')
        relief = np.empty((self.size // 2, self.size // 2, 4), 'u1')
        relief[:] = FLAT
        for panel, (x, y, side) in self.places.items():
            if panel.picture in self.drawn:
                colour[y:y + side, x:x + side] = _on_panel(Image.fromarray(self.drawn[panel.picture]), side, 1, clear_rim=True)
                continue
            seen = _on_panel(self._open(panel.picture), side, panel.repeats)
            if not panel.cut:
                seen[..., 3] = 255
            colour[y:y + side, x:x + side] = seen
            raw = self.shelf.read(panel.relief or panel.picture[:-4] + '_n.dds')
            if raw:
                relief[y // 2:(y + side) // 2, x // 2:(x + side) // 2, :3] = _on_panel(Image.open(io.BytesIO(raw)), side // 2, panel.repeats)[..., :3]
        return colour, relief

    def _open(self, name):
        raw = self.shelf.read(name)
        return Image.open(io.BytesIO(raw)) if raw else Image.new('RGBA', (4, 4), (107, 102, 92, 255))


def _sides(units, coarse):
    """The pixels along each panel of so many units, when a pixel covers ``coarse`` of them."""
    return {panel: int(np.clip(2 ** round(math.log2(max(1, wide / coarse))), NARROWEST, WIDEST)) for panel, wide in units.items()}


def _side(sides):
    """The pixels along the smallest sheet that holds them all."""
    return 2 ** math.ceil(math.log2(math.sqrt(sum(side * side for side in sides.values()))))


def _corner(at):
    """Where the square number ``at`` lies when squares are laid in fours, and fours of fours."""
    x = y = bit = 0
    while at >> 2 * bit:
        x |= (at >> 2 * bit & 1) << bit
        y |= (at >> 2 * bit + 1 & 1) << bit
        bit += 1
    return x * NARROWEST, y * NARROWEST


def _on_panel(picture, side, repeats, clear_rim=False):
    """A picture so many times along a panel. A little more of it runs round the rim, where the smaller copies reach over."""
    rim = max(1, side // 16)
    inner = side - 2 * rim
    once = max(1, math.ceil(inner / repeats))
    small = _shrunk(picture, once)
    at = (np.arange(side) + .5 - rim) / inner * repeats
    spot = np.floor((np.clip(at, 0, repeats - 1e-6) if clear_rim else at) % 1 * once).astype(int)
    seen = small[spot[:, None], spot].copy()
    if clear_rim:
        seen[(at < 0) | (at >= repeats), :, 3] = 0
        seen[:, (at < 0) | (at >= repeats), 3] = 0
    return seen


def _shrunk(picture, side):
    """A picture at another size. What does not show gets the colour of what does, so that no dark rim grows round a leaf."""
    whole = np.asarray(picture.convert('RGBA'), 'f4')
    solid = whole[..., 3:] / 255
    planes = np.concatenate((whole[..., :3] * solid, solid), 2)
    small = np.stack([np.asarray(Image.fromarray(planes[..., i]).resize((side, side), Image.Resampling.BOX)) for i in range(4)], 2)
    mean = small[..., :3].sum((0, 1)) / max(1e-3, small[..., 3].sum())
    colour = np.where(small[..., 3:] > .02, small[..., :3] / np.maximum(small[..., 3:], 1e-3), mean)
    return np.clip(np.concatenate((colour, small[..., 3:] * 255), 2) + .5, 0, 255).astype('u1')


def save(picture, path, holes):
    """A picture with all its smaller copies. ``holes``: a thin leaf stays as solid in the copies as it is in the picture."""
    stream, level = bytearray(), 0
    whole = picture.astype('f4')
    while True:
        part = io.BytesIO()
        Image.fromarray(np.clip(whole + .5, 0, 255).astype('u1')).save(part, format='DDS', pixel_format='DXT5')
        stream += part.getvalue()[128 if level else 0:]
        level += 1
        if len(whole) == 1:
            break
        whole = whole.reshape(len(whole) // 2, 2, len(whole) // 2, 2, 4).mean((1, 3))
        if holes:
            whole[..., 3] = np.minimum(whole[..., 3] * 1.15, 255)
    for at, bits in ((8, 0x20000), (108, 0x400008)):
        stream[at:at + 4] = P('<I', int.from_bytes(stream[at:at + 4], 'little') | bits)
    stream[28:32] = P('<I', level)
    path.write_bytes(stream)


# ---- the files

def standing(land, looks, models):
    """Everything in a land that shows from afar: (model, x, y, z, turn, scale, size)."""
    found = []
    for base, x, y, z, turn, scale in land.things:
        name = looks.get(base, ('', ''))[1]
        model = models.get(name)
        size = model.size * scale if model is not None else 0
        if size >= SMALLEST:
            if z - land.ground(x, y) >= HANGS:
                size = max(size, LANDMARK)      # a bridge of short pieces would lose its deck and keep its towers
            found.append((name, x, y, z, turn, scale, size))
    return found


def write(land, things, models, shelf, data):
    """All far files of things. Answers what it wrote, for the report of a build."""
    scales = {}
    for name, *_, scale, _ in things:
        scales[name] = max(scales.get(name, 0), scale)
    sheet = Sheet({name: models[name] for name in scales}, scales, shelf)
    dressed = {name: sheet.dress(models[name]) for name in scales}
    region = Region(land.key)
    distance.DATA = horizon.DATA = data
    folder = distance.destination(region, 0, 0).parent
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f'{land.key}.Level4.*.nif'):
        old.unlink()
    pictures = distance.textures(region)
    pictures[0].parent.mkdir(parents=True, exist_ok=True)
    for picture, path, holes in zip(sheet.pictures(), pictures, (True, False)):
        save(picture, path, holes)
    tiles = defaultdict(lambda: [[] for _ in range(SQUARES * SQUARES)])
    for thing in things:
        column, row = math.floor(thing[1] / CELL), math.floor(thing[2] / CELL)
        tiles[column // SQUARES * SQUARES, row // SQUARES * SQUARES][column % SQUARES * SQUARES + row % SQUARES].append(thing)
    counts = []
    for (column, row), squares in sorted(tiles.items()):
        everything = tile(region, column, row, squares, dressed)
        counts.append(everything[1])
        path = distance.destination(region, column, row)
        path.write_bytes(everything[0])
        large = [[thing for thing in square if thing[-1] >= LANDMARK] for square in squares]
        if any(large):
            path.with_name(path.name.replace('.Level4.', '.Level4.High.')).write_bytes(tile(region, column, row, large, dressed)[0])
    return {'things': len(things), 'tiles': len(tiles), 'triangles': counts, 'sheet': sheet.size, 'units a pixel': sheet.coarse}


def tile(region, column, row, squares, dressed):
    """One file, and how many triangles it has."""
    dressed = _fitting({thing[0]: dressed[thing[0]] for square in squares for thing in square}, [thing[0] for square in squares for thing in square])
    points, normals, colours, uv, triangles, parts, count = [], [], [], [], [], [], 0
    for square in squares:
        before = sum(map(len, triangles))
        for name, x, y, z, turn, scale, _ in square:
            shape = dressed[name]
            pitch, roll, yaw = np.degrees(turn)
            way = turned(yaw, pitch, roll)
            points.append(shape.points @ way * scale + (x, y, z))
            normals.append(shape.normals @ way)
            colours.append(shape.colours)
            uv.append(shape.uv)
            triangles.append(shape.triangles + count)
            count += len(shape.points)
        parts.append(sum(map(len, triangles)) - before)
    lit = np.concatenate(normals)
    lit = lit / np.maximum(np.linalg.norm(lit, axis=1, keepdims=True), 1e-6)
    raw = distance.encode(region, (column * CELL, row * CELL, 0), np.concatenate(points), np.concatenate(uv), np.concatenate(triangles), parts,
                          shading=((0, lit),), colours=np.concatenate(colours))
    return bytes(raw), sum(parts)


def _fitting(dressed, standing):
    """The models of one file, which holds only so many points. When it is too full everything gives up the same share of its smallest triangles, and nothing is missing."""
    share, fitting = 1., dressed
    while sum(max(len(fitting[name].points), len(fitting[name].triangles)) for name in standing) > MOST:
        share *= .9
        fitting = {name: _fewer(shape, share) for name, shape in dressed.items()}
    return fitting


def _fewer(shape, share):
    kept = shape.triangles[largest(shape.points, shape.triangles, int(len(shape.triangles) * share))]
    used, again = np.unique(kept, return_inverse=True)
    return Dressed(shape.points[used], shape.normals[used], shape.colours[used], shape.uv[used], again.reshape(-1, 3))
