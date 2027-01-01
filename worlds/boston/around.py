"""The city round the baked block, as it looks from there. Nobody can walk to it, so it has no solid shapes.

It is made once, during the conversion. The further off a house stands, the coarser it gets, and the fewer of its surfaces keep a picture.
What no place in the block has a free line to is left out. What remains is hung up in the block's own cells, so that it never unloads while one is there.
"""
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import meld, nv, shapes
from .block import CELL, form
from .meld import hills
from .owned import text

Rays, sphere, matrix = meld.Rays, meld.sphere, meld.matrix

LANDS = 2                                       # the game loads so many cells to each side of the player: there the ground is real ground
FINEST, SLOPE = 5., 260                         # how far a surface may move, in units: this, or its distance divided by that
SHARES = (0, .012), (2048, .03), (8192, .08), (16384, .15)          # from this distance on: how large a part of a quarter keeps its picture
SIZES = (0, 30), (2048, 90), (8192, 200), (16384, 400)              # and how wide a thing is that still counts
LESS = (0, 0), (2048, 1), (8192, 2)             # and how many times its pictures are halved once more
LINES, CLUSTER, LOOKS = 40, 256, 4000           # free lines tried for each triangle, what is seen or not seen together, and ways to look
TOGETHER = (0, 1), (4096, 2), (12288, 4)        # and how many quarters of a cell to a side make one model
CUTS = 3, 300                                    # with so many times the triangles, and so many more, a repeated picture stays by itself

EARTH = nv.Finish('textures\\boston\\white.dds', 'textures\\boston\\flat_n.dds', both=True, shiny=False)      # no other surface is plain and has two sides


def by(table, distance):
    return [value for start, value in table if distance >= start][-1]


def off(low, high, corner, other):
    """How far a square of the map is from the block, both as their corners."""
    gap = np.maximum(np.maximum(np.asarray(corner) - high, np.asarray(low) - other), 0)
    return float(np.hypot(*gap))


def soil(cell, grounds, wanted):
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
    points = corners.reshape(-1, 3)
    way = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    way /= np.maximum(np.linalg.norm(way, axis=1), 1e-6)[:, None]
    colour = np.c_[colours[quarter], np.ones(len(quarter))]
    return (points.astype('f4'), np.repeat(way, 3, 0).astype('f4'), np.zeros((len(points), 2), 'f4'), np.repeat(colour, 3, 0).astype('f4'),
            np.arange(len(points), dtype='i4').reshape(-1, 3))


def coarse(job):
    """One cell, coarse: {quarter: meshes}. ``corner`` and ``other``: the block that it is seen from, in units."""
    from . import bake
    cell, names, some, grounds, corner, other, drop = job
    files, shared = bake.game()
    wanted, missing, rows, before = {}, Counter(), defaultdict(lambda: defaultdict(list)), 0
    low = np.array(cell.at) * CELL
    near = off(low, low + CELL, corner, other)
    drop += by(LESS, near)

    def put(look, r):
        at = np.floor((r[0][r[4]].min(1) + r[0][r[4]].max(1))[:, :2] / 2 / bake.QUARTER).astype(int)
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
    made = {}
    for q, parts in rows.items():
        start = np.array(q) * bake.QUARTER
        gap = off(start, start + bake.QUARTER, corner, other)
        made[q] = bake.distant(parts, wanted, max(FINEST, gap / SLOPE), by(SHARES, gap), by(SIZES, gap))
    earth = soil(cell, grounds, wanted)
    if earth is not None:
        made.setdefault(tuple((np.array(cell.at) * 2).tolist()), []).append(nv.mesh(EARTH, earth))
    used = {p for meshes in made.values() for m in meshes for p in (m.skin.diffuse, m.skin.normal)}
    return cell.at, made, {k: wanted[k] for k in used if k in wanted}, before


def watched(corners, hides, eyes, folder):
    """Which triangles one of the ``eyes`` has a free line to, and with them all that lies close by and faces the same way."""
    hiding = np.flatnonzero(hides)
    rays = Rays(folder, corners[hiding].astype('f4'), np.zeros(len(hiding), 'i4'), np.zeros(len(hiding), 'u1'))
    way = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    _, group = np.unique(np.c_[np.floor(corners.mean(1) / CLUSTER).astype(int), way > 0], axis=0, return_inverse=True)
    group = group.ravel()
    found = np.zeros(group.max() + 1, bool)
    ways = sphere(LOOKS).astype('f4')
    for some in np.array_split(eyes, max(1, len(eyes) * LOOKS // 2_000_000)):
        _, hit, _ = rays.cast(np.repeat(some, len(ways), 0), np.tile(ways, (len(some), 1)), drawn=True)
        found[group[hiding[np.unique(hit[hit >= 0])]]] = True
    chance = np.random.default_rng(7)
    for _ in range(LINES):
        asked = np.flatnonzero(~found[group])
        for one in np.array_split(asked, len(asked) // 2_000_000 + 1):
            if not len(one):
                continue
            a, b = np.sort(chance.random((2, len(one))), axis=0)
            point = (corners[one] * np.c_[a, b - a, 1 - b][..., None]).sum(1)
            line = point - eyes[chance.integers(0, len(eyes), len(one))]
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


def surroundings(block, cells, refs, hands, places, drop, folder):
    """All of it: ([(cell to hang it up in, model, bytes, place, numbers)], sheets of pictures, other pictures needed, numbers). ``cells`` and ``refs`` lie round the block."""
    from . import bake
    meld.library(folder.parent / 'rays')
    inner = np.array([c.at for c in block.cells])
    corner, other = inner.min(0) * CELL, (inner.max(0) + 1) * CELL
    by_cell, own = defaultdict(list), {c.at for c in block.cells}
    for r in [*refs, *block.refs]:
        if r.merged is None:
            model, swap, row = block.look(r)
            by_cell[r.cell].append((model, tuple(sorted(block.swaps.get(swap, {}).items())), row, r.place, r.scale))
    jobs = [(c, block.merged_files(c), by_cell[c.at], block.grounds, corner, other, drop) for c in [*cells, *block.cells]]
    wanted, told, rows = {}, Counter(), []
    for at, made, needs, before in hands.map(coarse, jobs):
        wanted.update(needs if at not in own else {})
        told['around_before'] += before if at not in own else 0
        rows += [(at, q, m) for q, meshes in made.items() for m in meshes]
    corners = np.concatenate([m.v[m.t] for _, _, m in rows]).astype(float)
    hides = np.concatenate([np.full(len(m.t), m.skin.alpha < 0 and not m.skin.blend) for _, _, m in rows])
    _, one = np.unique(np.floor(places / (384, 384, 128)), axis=0, return_index=True)
    keep = watched(corners, hides, places[one] + (0, 0, meld.EYE), Path(folder).parent / 'rays')
    groups, base = defaultdict(lambda: defaultdict(list)), 0
    for at, q, m in rows:
        kept, base = m.t[keep[base:base + len(m.t)]], base + len(m.t)
        earth = m.skin == EARTH
        loaded = max(np.maximum(inner.min(0) - at, np.array(at) - inner.max(0))) <= LANDS
        if at in own or not len(kept) or earth and loaded:
            continue
        low = np.array(q) * bake.QUARTER
        wide = by(TOGETHER, off(low, low + bake.QUARTER, corner, other))
        colour = np.ones((len(m.v), 4), 'f4') if m.c is None else m.c
        groups[wide, q[0] // wide, q[1] // wide][m.skin].append(meld.picked((m.v, m.n, m.uv, colour), kept))
    groups = {key: {k: nv.joined(some) for k, some in parts.items()} for key, parts in groups.items()}
    lone, places = spots(groups)
    out = []
    for (wide, x, y), parts in sorted(groups.items()):
        points = np.concatenate([r[0] for r in parts.values()])
        middle = (points.min(0) + points.max(0)) / 2
        hung = np.r_[np.clip(middle[:2], corner + 64, other - 64), np.clip(middle[2], 0, 2000)].round()
        meshes = meld.laid({k: (r[0] - hung.astype('f4'), *r[1:]) for k, r in parts.items()}, lone[wide, x, y], places)
        lo, hi = points.min(0) - hung, points.max(0) - hung
        name = f'boston\\a\\{wide}_{x}_{y}'.replace('-', 'm')
        said = dict(triangles=sum(len(m.t) for m in meshes), shapes=sum(-(-len(m.t) // nv.TRIANGLES) for m in meshes), solid=0,
                    box=[*np.floor(lo).astype(int).tolist(), *np.ceil(hi).astype(int).tolist()])
        told['around_triangles'] += said['triangles']
        told['around_shapes'] += said['shapes']
        out.append((tuple((hung[:2] // CELL).astype(int).tolist()), name + '.nif', nv.model(name, meshes), hung.tolist(), said))
    pages = defaultdict(list)
    for entry, (name, column, row) in places.items():
        pages[name].append((entry, column, row, wanted.get(entry[0]), wanted.get(entry[1])))
    sheets = {title: raw for some in hands.map(meld.sheet, sorted(pages.items())) for title, raw in some.items()}
    told.update(around_hidden=int((~keep).sum()), around_sheets=len(pages), around_on_sheets=len(places))
    used = {p for some in lone.values() for k in some for p in (k.diffuse, k.normal)}
    return out, sheets, {k: wanted[k] for k in used if k in wanted}, dict(told)
