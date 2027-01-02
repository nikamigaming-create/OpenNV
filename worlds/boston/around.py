"""The city's stand-ins and the scenery that replaces them in loaded cells outside the walkable rectangle."""
from collections import Counter, defaultdict

import numpy as np

from . import distant, meld, nv, shapes
from .block import CELL, form
from .meld import hills
from .owned import text

Rays, sphere, matrix = meld.Rays, meld.sphere, meld.matrix

LANDS = 2                                       # the game loads so many cells to each side of the player: there the ground is real ground
FINEST, SLOPE = 5., 260                         # how far a surface may move, in units: this, or its distance divided by that
SHARES = (0, 0), (2048, .01), (8192, .08)       # from this distance on: how large a part of a quarter keeps its picture. Close by everything does
SIZES = (0, 30), (2048, 90), (8192, 200)        # and how wide a thing is that still counts
LESS = (0, 0), (2048, 1), (8192, 2)             # and how many times its pictures are halved once more
LINES, CLUSTER, LOOKS = 40, 256, 4000           # free lines tried for each triangle, what is seen or not seen together, and ways to look
TOGETHER = (0, 1), (4096, 2)                    # quarters of a cell to a side in one model
CUTS = 3, 300                                    # with so many times the triangles, and so many more, a repeated picture stays by itself

WATER = 5 / 15, 5 / 15, 4 / 15, 1                # the sea from afar, as bright as the real water next to it was in the game
SUNK = 16                                       # units that the ground and the sea from afar lie too low: the game still draws them in the outermost loaded cells
EARTH = nv.Finish('textures\\boston\\white.dds', 'textures\\boston\\flat_n.dds', both=True, shiny=False)      # no other surface is plain and has two sides


def by(table, distance):
    return [value for start, value in table if distance >= start][-1]


def off(low, high, corner, other):
    """How far a square of the map is from the block, both as their corners."""
    gap = np.maximum(np.maximum(np.asarray(corner) - high, np.asarray(low) - other), 0)
    return float(np.hypot(*gap))


def near_as(at, corner, other):
    """How near one can come to the stand-in of a cell: it is there only while the cell itself is not loaded."""
    low = np.array(at) * CELL
    return max(off(low, low + CELL, corner, other), LANDS * CELL)


def soil(cell, grounds):
    """The ground of a cell as one plain surface in the middle colour of its textures, a colour for each quarter."""
    from . import bake, stuff
    said = {}
    for key, value in cell.land or ():
        if key == b'BTXT':
            said[value[4]] = form(value[:4])
        elif key == b'VHGT':
            said['height'] = value
    if 'height' not in said:
        return None
    corners = hills(said['height'], *cell.at)
    middle = corners.mean(1)[:, :2] / (CELL / 2) - np.array(cell.at) * 2
    quarter = (middle[:, 0] >= 1) + 2 * (middle[:, 1] >= 1)
    colours = np.full((4, 3), .35)
    files, _ = bake.game()
    for q in range(4):
        _, skin = grounds.get(said.get(q), (None, {}))
        _, skin = grounds.get(form(skin[b'TNAM']), (None, {})) if b'TNAM' in skin else (None, {})
        m = bake.material(stuff.path(text(skin[b'MNAM']))) if b'MNAM' in skin else None
        day = m.diffuse if m else stuff.path(text(skin.get(b'TX00', b'')), 'textures')
        if day in files:
            colours[q] = bake.tone(('day', day, '', 0., False, 0))
    # A quarter shares its grid points, but its neighbour may need a different colour.
    keys, again = np.unique(np.c_[corners.reshape(-1, 3), quarter.repeat(3)], axis=0, return_inverse=True)
    points, faces = keys[:, :3], again.reshape(-1, 3)
    way = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normals = np.zeros_like(points)
    for i in range(3):
        np.add.at(normals, faces[:, i], way)
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    colour = np.c_[colours[keys[:, 3].astype(int)], np.ones(len(points))]
    return points.astype('f4'), normals.astype('f4'), np.zeros((len(points), 2), 'f4'), colour.astype('f4'), faces


def sea(cell):
    """The water of a whole cell as one flat surface. The land that rises out of it hides the rest."""
    corners = np.float32([(0, 0), (1, 0), (1, 1), (0, 1)])
    points = np.c_[(corners + cell.at) * CELL, np.full(4, cell.water)].astype('f4')
    return points, np.float32([(0, 0, 1)] * 4), np.zeros((4, 2), 'f4'), np.float32([WATER] * 4), np.array([(0, 1, 2), (0, 2, 3)])


def afloat(parts, water):
    """What is left of a cell above its water. From afar the water is solid, and nobody sees what lies under it."""
    above = {k: [meld.picked(r, r[4][r[0][r[4], 2].max(1) > water]) for r in some] for k, some in parts.items()}
    return {k: kept for k, some in above.items() if (kept := [r for r in some if len(r[4])])}


def coarse(job):
    """Read the cell once. Only the loaded fringe needs a second level of detail."""
    from . import bake
    cell, names, some, grounds, corner, other, drop, fringe = job
    files, shared = bake.game()
    wanted, missing, rows, before = {}, Counter(), defaultdict(lambda: defaultdict(list)), 0
    low = np.array(cell.at) * CELL
    near = off(low, low + CELL, corner, other) if fringe else LANDS * CELL
    drop += by(LESS, near)

    def put(look, r):
        at = meld.quarters(cell.at, (r[0][r[4]].min(1) + r[0][r[4]].max(1))[:, :2] / 2)
        for q in np.unique(at, axis=0):
            rows[tuple(q.tolist())][look].append(meld.picked(r, r[4][(at == q).all(1)]))

    for name in names:
        model = shapes.read(files.read(name), shared)
        for look, found in bake.surfaces(model.drawn, {}, None, drop, wanted, missing).items():
            for r in found:
                before += len(r[4])
                put(look, meld.sound(r))
    for name, swap, row, place, scale in some:
        if name not in files:
            continue
        parts, _, needs, _ = meld.loose(name, swap, row, drop)
        wanted.update(needs)
        turn = matrix(place[3:], 1)
        for look, r in parts.items():
            before += len(r[4])
            put(look, meld.sound((r[0] * scale @ turn + place[:3], r[1] @ turn, *r[2:])))

    def detail(parts, gap):
        return bake.distant(parts, wanted, max(FINEST, gap / SLOPE), by(SHARES, gap), by(SIZES, gap))

    loaded, far, gap = {}, {}, near_as(cell.at, corner, other)
    for q, parts in rows.items():
        far[q] = detail(parts if cell.water is None else afloat(parts, cell.water), gap)
        if fringe:
            start = np.array(q) * bake.QUARTER
            loaded[q] = detail(parts, off(start, start + bake.QUARTER, corner, other))
    earth = soil(cell, grounds)
    if earth is not None:
        if cell.water is not None and earth[0][:, 2].min() < cell.water:
            above = afloat({EARTH: [earth]}, cell.water).get(EARTH, [])
            earth = nv.joined([*above, sea(cell)])
        earth = (earth[0] - np.float32([0, 0, SUNK]), *earth[1:])
        far.setdefault(tuple((np.array(cell.at) * 2).tolist()), []).append(nv.mesh(EARTH, earth))
    used = {p for made in (loaded, far) for meshes in made.values() for m in meshes for p in (m.skin.diffuse, m.skin.normal)}
    return cell.at, loaded, far, {k: wanted[k] for k in used if k in wanted}, before


def beyond(cells, eyes):
    """For every cell the eyes that see its stand-in: those from where the game has not loaded the cell itself. As a list and where each cell's part starts and ends."""
    lists = [np.flatnonzero(np.abs(eyes[:, :2] // CELL - at).max(1) > LANDS) for at in cells]
    ends = np.cumsum([len(some) for some in lists])
    return np.concatenate(lists), np.r_[0, ends[:-1]], ends


def watched(corners, hides, eyes, folder, cells=None, whose=None):
    """Which triangles one of the ``eyes`` has a free line to, and with them all that lies close by and faces the same way.
    ``cells`` and ``whose``, the number of a triangle's cell: then only eyes count that are so far off that they see a stand-in."""
    hiding = np.flatnonzero(hides)
    rays = Rays(folder, corners[hiding].astype('f4'), np.zeros(len(hiding), 'i4'), np.zeros(len(hiding), 'u1'))
    way = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    if cells is None:
        cells, whose, allowed, first, end = np.zeros((1, 2)), np.zeros(len(corners), int), np.arange(len(eyes)), np.array([0]), np.array([len(eyes)])
    else:
        allowed, first, end = beyond(cells, eyes)
    _, group = np.unique(np.c_[whose, np.floor(corners.mean(1) / CLUSTER).astype(int), way > 0], axis=0, return_inverse=True)
    group = group.ravel()
    found = np.zeros(group.max() + 1, bool)
    may = np.zeros((len(cells), len(eyes)), bool)
    may[np.repeat(np.arange(len(cells)), end - first), allowed] = True
    ways = sphere(LOOKS).astype('f4')
    for some in np.array_split(np.arange(len(eyes)), max(1, len(eyes) * LOOKS // 2_000_000)):
        _, hit, _ = rays.cast(np.repeat(eyes[some], len(ways), 0), np.tile(ways, (len(some), 1)), drawn=True)
        on = hit >= 0
        one = hiding[hit[on]]
        found[group[one[may[whose[one], np.repeat(some, len(ways))[on]]]]] = True
    chance = np.random.default_rng(7)
    for _ in range(LINES):
        asked = np.flatnonzero(~found[group] & (end > first)[whose])
        for one in np.array_split(asked, len(asked) // 2_000_000 + 1):
            if not len(one):
                continue
            a, b = np.sort(chance.random((2, len(one))), axis=0)
            point = (corners[one] * np.c_[a, b - a, 1 - b][..., None]).sum(1)
            line = point - eyes[allowed[chance.integers(first[whose[one]], end[whose[one]])]]
            far = np.maximum(np.linalg.norm(line, axis=1), 1)
            reach, _, _ = rays.cast(point - line, line / far[:, None], far=far, drawn=True)
            found[group[one[reach >= far - 12]]] = True
    return found[group]


def spots(groups):
    """Which surfaces of a model keep their own picture, and where all others get their place on a sheet. The nearest model that shows a picture
    decides how wide its place is."""
    own, places, count = {}, {}, Counter()
    for key, parts in sorted(groups.items()):
        own[key] = {k for k, r in parts.items() if 'white' in k.diffuse or k.opacity < 1 or meld.pieces(r) > CUTS[0] * len(r[4]) + CUTS[1]}
        grain = 'plain' if key[0] == 1 else 'small'
        a = meld.SHEET // meld.TILE[grain]
        for k in sorted(parts.keys() - own[key]):
            entry = meld.entry_of(k)
            if entry not in places:
                title = f'city-{"whole" if entry[2] == "whole" else "holes"}_{grain}'
                n = count[title]
                count[title] += 1
                places[entry] = f'{title}_{n // (a * a)}', n % a, n // a % a
    return own, places


def visible(rows, eyes, folder, told, afar=False):
    """Test one version at a time so that two versions of the same wall never hide each other. ``afar``: these are stand-ins."""
    if not rows:
        return
    corners = np.concatenate([m.v[m.t] for _, _, m in rows]).astype(float)
    hides = np.concatenate([np.full(len(m.t), m.skin.alpha < 0 and not m.skin.blend) for _, _, m in rows])
    of_cell = ()
    if afar:
        cells, whose = np.unique([at for at, _, _ in rows], axis=0, return_inverse=True)
        of_cell = cells, np.repeat(whose.ravel(), [len(m.t) for _, _, m in rows])
    keep = watched(corners, hides, eyes, folder.parent / 'rays', *of_cell) if hides.any() else np.ones(len(corners), bool)
    del corners
    base = 0
    for at, q, m in rows:
        mask = keep[base:base + len(m.t)]
        base += len(m.t)
        # With no terrain LOD even a small missed patch would open a hole in the ground.
        if m.skin == EARTH:
            mask[:] = True
        if mask.any():
            colour = np.ones((len(m.v), 4), 'f4') if m.c is None else m.c
            yield at, q, m.skin, meld.picked((m.v, m.n, m.uv, colour), m.t[mask])
    told['around_hidden'] += int((~keep).sum())


def surroundings(block, cells, refs, hands, places, drop, folder, loaded, cutouts):
    """Make Level4 for every cell and ordinary references only for the loaded fringe."""
    from . import bake
    meld.library(folder.parent / 'rays')
    inner = np.array([c.at for c in block.cells])
    corner, other = inner.min(0) * CELL, (inner.max(0) + 1) * CELL
    by_cell, own = defaultdict(list), {c.at for c in block.cells}
    for r in [*refs, *block.refs]:
        if r.merged is None:
            model, swap, row = block.look(r)
            by_cell[r.cell].append((model, tuple(sorted(block.swaps.get(swap, {}).items())), row, r.place, r.scale))
    fringe = loaded - own
    jobs = [(c, block.merged_files(c), by_cell[c.at], block.grounds, corner, other, drop, c.at in fringe) for c in [*cells, *block.cells]]
    wanted, told, near, far = {}, Counter(), [], []
    stand = {}
    for at, made, away, needs, before in hands.map(coarse, jobs):
        stand[at] = []
        wanted.update(needs)
        told['around_before'] += before if at not in own else 0
        near.extend((at, q, m) for q, meshes in made.items() for m in meshes)
        for q, meshes in away.items():
            for m in meshes:
                far.append((at, q, m))
                if fringe and (at in own or at in fringe and m.skin == EARTH):
                    near.append((at, q, m))
    _, one = np.unique(np.floor(places / (384, 384, 128)), axis=0, return_index=True)
    eyes = places[one] + (0, 0, meld.EYE)
    for at, q, skin, row in visible(far, eyes, folder, told, afar=True):
        stand[at].append((skin, row))
    del far
    files, sheets, numbers = distant.build(bake.WORLD, stand, wanted, cutouts, {at: near_as(at, corner, other) for at in stand}, hands)
    del stand
    out, more, used = scenery(visible(near, eyes, folder, told), fringe, corner, other, wanted, hands, told)
    sheets.update(more)
    return out, files, sheets, {k: wanted[k] for k in used if k in wanted}, {**told, **numbers}


def scenery(rows, fringe, corner, other, wanted, hands, told):
    """The ordinary models of the fringe. A group never spans more than one cell."""
    from . import bake
    groups = defaultdict(lambda: defaultdict(list))
    for at, q, skin, row in rows:
        if at not in fringe or skin == EARTH:
            continue
        low = np.array(q) * bake.QUARTER
        wide = by(TOGETHER, off(low, low + bake.QUARTER, corner, other))
        groups[wide, q[0] // wide, q[1] // wide, at][skin].append(row)
    groups = {key: {k: nv.joined(some) for k, some in parts.items()} for key, parts in groups.items()}
    lone, places = spots(groups)
    out = []
    for key, parts in sorted(groups.items()):
        wide, x, y, at = key
        points = np.concatenate([r[0] for r in parts.values()])
        middle = np.r_[(np.array([x, y]) + .5) * wide * bake.QUARTER, round((points[:, 2].min() + points[:, 2].max()) / 2)]
        meshes = meld.laid({k: (r[0] - middle.astype('f4'), *r[1:]) for k, r in parts.items()}, lone[key], places)
        if not meshes:
            continue
        lo, hi = points.min(0) - middle, points.max(0) - middle
        name = f'boston\\a\\{wide}_{x}_{y}'.replace('-', 'm')
        raw, said = nv.model(name, meshes)
        said['box'] = [*np.floor(lo).astype(int).tolist(), *np.ceil(hi).astype(int).tolist()]
        told['around_triangles'] += said['triangles']
        told['around_shapes'] += said['shapes']
        out.append((at, name + '.nif', raw, middle.tolist(), said))
    pages = defaultdict(list)
    for entry, (name, column, row) in places.items():
        pages[name].append((entry, column, row, wanted.get(entry[0]), wanted.get(entry[1])))
    sheets = {title: raw for some in hands.map(meld.sheet, sorted(pages.items())) for title, raw in some.items()}
    told.update(around_sheets=len(pages), around_on_sheets=len(places))
    used = {p for some in lone.values() for k in some for p in (k.diffuse, k.normal)}
    return out, sheets, used
