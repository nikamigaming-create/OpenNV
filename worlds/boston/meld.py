"""Melds everything in the baked block that the game never touches. What one can use stays a thing of its own.

It happens once, during the conversion, in four steps:
1. What nobody can see from any place that he can walk to is left out: the ground hides it, or another wall does.
2. Detail goes where the eye comes close. A wall that is never nearer than thirty metres gets by with far fewer triangles.
3. Hundreds of small pictures are laid out on a few shared sheets, so that a whole quarter of a cell is drawn at a few strokes.
   What covers a lot of the view, or repeats many times, keeps its own picture.
4. From afar a quarter is a coarse shape, with its largest surfaces still in their own pictures.
"""
import pickle
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from . import nv, shapes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'inspector'))
from rays import Rays, library, sphere
from scene import matrix

USED = {'DOOR', 'CONT', 'ACTI', 'FURN', 'TERM', 'MISC', 'FLOR', 'MSTT'}     # what a player opens, uses, takes or pushes
KEPT = (28245, -11491, 588),                     # what stands here stays by itself too: the suitcase of the treasure hunt
EYE, SIGHT, LOOKS = 118, 3500, 3000             # height of the eyes, how far around a cell they count, and ways to look from each place
LEAN_BANDS = (0, .5), (250, 1.5), (600, 3.), (1300, 6.), (2800, 12.)     # the same for a large area, where memory is the limit
CLUSTER, GUESSES = 48, 40                       # triangles this close together that face one way are seen or not seen together
BANDS = (0, .3), (250, .8), (600, 1.6), (1300, 3.5), (2800, 7.)     # from this distance to the nearest walker on: how far, in units, a surface may move
SHEET, EDGE = 4096, 8                            # a sheet of pictures, and the border round a place on it that repeats the other side
TILE = {'fine': 512, 'plain': 256, 'small': 128}               # how wide a place is
CLOSE = 420                                     # fine is for what comes nearer than this: the widest pictures, as many as fit on one sheet
OWN_SHARE, REPEATS = .05, 3.                    # a picture with this part of a quarter's surface, or repeated so often, stays by itself
CUTS = 4, 1500                                  # with so many times the triangles, and so many more, cutting it along its repeats costs more than drawing it by itself
FAR_ERROR, FAR_SHARE = 16., .15                   # from afar only so large a surface keeps its picture, all others become a colour


def alone(tag, place):
    """Whether a piece stays a thing of its own."""
    return tag in USED or any(max(abs(a - b) for a, b in zip(place, at)) < 2 for at in KEPT)


def area(v, t):
    return np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1) / 2


def sound(row):
    """The same surface without the few picture places that are no numbers. A handful of Fallout 4's own meshes hold some."""
    return (*row[:2], np.nan_to_num(row[2], nan=0., posinf=0., neginf=0.), *row[3:])


def picked(row, faces):
    used, again = np.unique(faces, return_inverse=True)
    return (*(row[i][used] for i in range(4)), again.reshape(-1, 3))


def quarters(cell, middle):
    """A roof may overhang the next cell. Keep its reference inside the cell that owns the house."""
    from .bake import QUARTER
    low = np.array(cell) * 2
    return np.clip(np.floor(middle / QUARTER).astype(int), low, low + 1)


def hills(raw, x, y):
    """The ground of one cell as triangles."""
    steps = np.frombuffer(raw, 'i1', 33 * 33, 4).reshape(33, 33).astype(float).copy()
    steps[:, 0] = np.cumsum(steps[:, 0])
    high = (np.cumsum(steps, 1) + np.frombuffer(raw, '<f4', 1)[0]) * 8
    j, i = np.mgrid[0:33, 0:33]
    p = np.dstack([x * 4096 + i * 128., y * 4096 + j * 128., high])
    a, b, c, d = p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]
    return np.concatenate([np.stack([a, b, c], 2).reshape(-1, 3, 3), np.stack([a, c, d], 2).reshape(-1, 3, 3)])


def seen(corners, solid, ground, eyes, folder):
    """Which triangles somebody at one of the ``eyes`` can see. ``solid``: which of them hide what is behind. In doubt it is yes."""
    hiding = np.flatnonzero(solid)
    all_ = np.concatenate([corners[hiding], ground]).astype('f4')
    rays = Rays(folder, all_, np.zeros(len(all_), 'i4'), np.zeros(len(all_), 'u1'))
    middle, way = corners.mean(1), np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    key = np.c_[np.floor(middle / CLUSTER).astype(int), way > 0]
    _, group = np.unique(key, axis=0, return_inverse=True)
    found = np.zeros(group.max() + 1, bool)
    ways = sphere(LOOKS).astype('f4')
    for some in np.array_split(eyes, max(1, len(eyes) * LOOKS // 2_000_000)):
        _, hit, _ = rays.cast(np.repeat(some, len(ways), 0), np.tile(ways, (len(some), 1)), drawn=True)
        hit = np.unique(hit[(hit >= 0) & (hit < len(hiding))])
        found[group[hiding[hit]]] = True
    # Whatever no look has met is asked about directly: is there a free line from an eye to its largest triangles?
    size, chance = np.linalg.norm(way, axis=1), np.random.default_rng(7)
    found[np.unique(group[size > 2 * 200 * 200])] = True
    order = np.lexsort((-size, group))
    first = np.r_[True, group[order][1:] != group[order][:-1]]
    rank = np.arange(len(order)) - np.maximum.accumulate(np.where(first, np.arange(len(order)), 0))
    asked = order[(rank < 3) & ~found[group[order]]]
    for some in np.array_split(asked, max(1, len(asked) * GUESSES // 2_000_000)):
        if not len(some):
            continue
        one, eye = np.repeat(some, GUESSES), eyes[chance.integers(0, len(eyes), len(some) * GUESSES)]
        line = middle[one] - eye
        far = np.linalg.norm(line, axis=1)
        good = far > 1
        one, eye, line, far = one[good], eye[good], line[good], far[good]
        reach, _, _ = rays.cast(eye, line / far[:, None], far=far, drawn=True)
        found[group[one[reach >= far - 6]]] = True
    return found[group]


def spread_out(row, near):
    """How many units one repeat of the picture covers on the triangles one can come close to. 0 if there are none."""
    if not near.any():
        return 0.
    t, uv = row[4][near], np.asarray(row[2], float)
    a, b = uv[t[:, 1]] - uv[t[:, 0]], uv[t[:, 2]] - uv[t[:, 0]]
    return float((area(row[0], t).sum() / max(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2, 1e-6)) ** .5)


def pieces(row):
    """How many triangles a surface becomes when it is cut where its picture repeats. Roughly, and rather too many."""
    corners = row[2][row[4]].astype(float)
    return int((np.ceil(np.ptp(corners, axis=1)) + 1).prod(1).clip(0, 1e6).sum())


def nearest(points, eyes):
    """How far the nearest place to look from is, for every point. The points are asked for in cubes of 64 units."""
    cubes, again = np.unique(np.floor(points / 64).astype(int), axis=0, return_inverse=True)
    middle, best = (cubes + .5) * 64, np.full(len(cubes), np.inf)
    for i in range(0, len(cubes), 2000):
        best[i:i + 2000] = np.sqrt(((middle[i:i + 2000, None] - eyes[None]) ** 2).sum(2).min(1))
    return best[again.ravel()]


@lru_cache(64)
def loose(name, swap, row, drop):
    """One model that was not merged, by its surfaces, and its solid shape."""
    from . import bake
    files, shared = bake.game()
    wanted, missing, model = {}, Counter(), shapes.read(files.read(name), shared)
    rows = bake.surfaces(model.drawn, dict(swap), row, drop, wanted, missing)
    return {k: nv.joined(r) for k, r in rows.items()}, bake.solid_of(model), wanted, missing


def gather(job):
    """Steps 1 and 2 for one cell. The result goes to a file: it is large, and the next step runs elsewhere."""
    from . import bake
    cell, names, some, land, places, drop, bands, folder = job
    files, shared = bake.game()
    wanted, missing = {}, Counter()
    rows, solids, before = defaultdict(list), [], 0
    for name in names:
        model = shapes.read(files.read(name), shared)
        for look, r in bake.surfaces(model.drawn, {}, None, drop, wanted, missing).items():
            rows[look] += r
        solids.append(bake.solid_of(model))
    for name, swap, row, place, scale in some:
        if name not in files:
            continue
        parts, (v, t), needs, lost = loose(name, swap, row, drop)
        wanted.update(needs)
        missing.update(lost)
        turn = matrix(place[3:], 1)
        for look, r in parts.items():
            rows[look].append((r[0] * scale @ turn + place[:3], r[1] @ turn, *r[2:]))
        solids.append((v * scale @ turn + place[:3], t))
    looks = list(rows)
    joined = [sound(nv.joined(rows[k])) for k in looks]
    corners = np.concatenate([r[0][r[4]] for r in joined] or [np.empty((0, 3, 3))]).astype(float)
    whose = np.repeat(np.arange(len(looks)), [len(r[4]) for r in joined])
    before = len(whose)
    low = np.array(cell) * 4096
    eyes = places[((places[:, :2] > low - SIGHT) & (places[:, :2] < low + 4096 + SIGHT)).all(1)] + (0, 0, EYE)
    if not len(eyes):
        eyes = places + (0, 0, EYE)
    hides = np.array([k.alpha < 0 and not k.blend for k in looks], bool)[whose]
    keep = seen(corners, hides, land, eyes, Path(folder).parent / 'rays') if before else np.empty(0, bool)
    far = nearest(corners.mean(1), eyes)
    middle = (corners.min(1) + corners.max(1))[:, :2] / 2
    quarter = quarters(cell, middle)
    band = np.searchsorted([b[0] for b in bands], far, 'right') - 1
    base = np.cumsum([0] + [len(r[4]) for r in joined])
    made = {}
    for q in np.unique(quarter[keep], axis=0):
        here = keep & (quarter == q).all(1)
        parts = defaultdict(list)
        for b, (_, error) in enumerate(bands):
            chosen = {}
            for i in np.unique(whose[here & (band == b)]):
                chosen[looks[i]] = picked(joined[i], joined[i][4][(here & (band == b))[base[i]:base[i + 1]]])
            plain = {k: r for k, r in chosen.items() if not k.decal}
            for k, r in {**{k: r for k, r in chosen.items() if k.decal}, **(bake.lighter(plain, error) if plain else {})}.items():
                parts[k].append(r)
        made[tuple(q.tolist())] = {k: nv.joined(r) for k, r in parts.items()}
    solid = defaultdict(list)
    for v, t in solids:
        if len(t):
            at = quarters(cell, v[t].mean(1)[:, :2])
            for q in np.unique(at, axis=0):
                used, again = np.unique(t[(at == q).all(1)], return_inverse=True)
                solid[tuple(q.tolist())].append((v[used], again.reshape(-1, 3)))
    close = lambda r: spread_out(r, nearest(r[0][r[4]].mean(1), eyes) < CLOSE)
    path = Path(folder) / f'meld-{cell[0]}_{cell[1]}.tmp'
    path.write_bytes(pickle.dumps((made, dict(solid)), 5))
    sizes = {q: {k: (float(area(r[0], r[4]).sum()), float(np.percentile(np.ptp(r[2][r[4]], axis=1).max(1), 90)), len(r[4]), pieces(r), close(r)) for k, r in parts.items()} for q, parts in made.items()}
    return cell, sizes, wanted, missing, dict(before=before, hidden=int((~keep).sum()), kept=sum(s[2] for p in sizes.values() for s in p.values()))


def sorted_out(sizes, cuttable=CUTS):
    """Which surfaces keep their own picture in which quarter, and where all others get their place: {surface: (sheet, column, row)}."""
    own, places, count, wide = {}, {}, Counter(), defaultdict(float)
    for parts in sizes.values():
        for k, s in parts.items():
            wide[entry_of(k)] = max(wide[entry_of(k)], s[4])
    fine = set()
    for holes in (False, True):
        some = sorted((k for k, w in wide.items() if w and (k[2] != 'whole') == holes), key=lambda k: -wide[k])
        fine |= set(some[:(SHEET // TILE['fine']) ** 2])
    for (cell, q), parts in sorted(sizes.items()):
        whole = sum(s[0] for s in parts.values())
        own[cell, q] = {k for k, (size, repeats, triangles, cuts, _) in parts.items()
                        if k.opacity < 1 or size > whole * OWN_SHARE or repeats > REPEATS and size > whole * .01 or cuts > cuttable[0] * triangles + cuttable[1]}
        for k in sorted(parts, key=lambda k: -parts[k][0]):
            if k in own[cell, q]:
                continue
            entry = entry_of(k)
            if entry not in places:
                holes = entry[2] != 'whole'
                grain = 'fine' if entry in fine else 'plain'
                n = count[holes, grain]
                count[holes, grain] += 1
                a = SHEET // TILE[grain]
                places[entry] = f'{"holes" if holes else "whole"}_{grain}_{n // (a * a)}', n % a, n // a % a
    return own, places


def entry_of(look):
    """What makes two surfaces the same on a sheet. Pictures with holes are laid down so that one limit serves all."""
    return look.diffuse, look.normal, 'mixed' if look.blend else 'whole' if look.alpha < 0 else max(1, look.alpha)


def grain_of(name):
    """How wide the places on a sheet are."""
    return TILE[name.split('_')[1]]


def as_open(alpha, small, limit):
    """The smaller picture's alpha, so scaled that with a limit of 128 as much of it shows as did before."""
    shown = float((alpha >= limit).mean())
    at = max(1., float(np.quantile(small, 1 - shown))) if shown > 0 else 256.
    return np.clip(small.astype(float) * 128 / at, 0, 255)


def pixels(entries, tile):
    """Leave a wrapped edge round each picture for the smaller levels."""
    from . import bake
    inner = tile - 2 * EDGE
    day, bump = np.zeros((SHEET, SHEET, 4), 'u1'), np.full((SHEET, SHEET, 4), (128, 128, 255, 40), 'u1')
    for (look, normal, mode), column, row, day_key, bump_key in entries:
        for onto, key, title in ((day, day_key, look), (bump, bump_key, normal)):
            if key is None:
                continue
            image = bake.paint(key) if key[0] == 'day' else Image.open(BytesIO(bake.picture((title, key))[1])).convert('RGBA')
            small = np.asarray(image.resize((inner, inner), Image.Resampling.BOX if image.width >= inner else Image.Resampling.BILINEAR)).copy()
            if onto is day:
                small[..., 3] = 255 if mode == 'whole' else small[..., 3] if mode == 'mixed' else as_open(np.asarray(image)[..., 3], small[..., 3], mode)
            onto[row * tile:(row + 1) * tile, column * tile:(column + 1) * tile] = np.pad(small, ((EDGE, EDGE), (EDGE, EDGE), (0, 0)), 'wrap')
    return day, bump


def sheet(job):
    """One sheet of pictures and the shapes of their surfaces."""
    from . import bake
    name, entries = job
    day, bump = pixels(entries, grain_of(name))
    title = f'textures\\boston\\sheet_{name}'
    return {title + '.dds': bake.levels(Image.fromarray(day), 'DXT1' if 'whole' in name else 'DXT5'), title + '_n.dds': bake.levels(Image.fromarray(bump), 'DXT5')}


def cut(row, tile):
    """The same surface with no triangle that runs over the edge of its picture, and every corner between 0 and 1."""
    p = np.concatenate([np.concatenate([np.asarray(row[i], float) for i in range(4)], 1)])[row[4]]             # triangles x corners x (3 + 3 + 2 + 4)
    slack = EDGE / (tile - 2 * EDGE) * .7
    for axis in (6, 7):
        done = []
        while len(p):
            p[..., axis] -= np.floor(p[..., axis].min(1) + 1e-4)[:, None]
            over = p[..., axis].max(1) > 1 + slack
            done.append(p[~over])
            p = p[over]
            if not len(p):
                break
            side = p[..., axis] > 1
            lone = np.where(side.sum(1) == 1, side.argmax(1), (~side).argmax(1))             # the corner that is alone on its side of the edge
            k = np.arange(len(p))
            a, b, c = (p[k, (lone + i) % 3] for i in range(3))
            at = lambda u, w: u + (w - u) * ((1 - u[:, axis]) / np.where(w[:, axis] == u[:, axis], 1, w[:, axis] - u[:, axis]))[:, None]
            ab, ac = at(a, b), at(a, c)
            fresh = np.concatenate([np.stack([a, ab, ac], 1), np.stack([ab, b, c], 1), np.stack([ab, c, ac], 1)])
            flat = np.linalg.norm(np.cross(fresh[:, 1, :3] - fresh[:, 0, :3], fresh[:, 2, :3] - fresh[:, 0, :3]), axis=1) < 1e-3
            p = fresh[~flat]
        p = np.concatenate(done) if done else p
    points, again = np.unique(np.round(p.reshape(-1, 12), 4), axis=0, return_inverse=True)
    return points[:, :3].astype('f4'), points[:, 3:6].astype('f4'), points[:, 6:8].astype('f4'), points[:, 8:].astype('f4'), again.reshape(-1, 3).astype('i4')


def laid(parts, own, places):
    """Meshes of a quarter: own pictures as they are, all others by the sheet that they are on."""
    meshes, sheets = [], defaultdict(list)
    for k, r in parts.items():
        if k in own:
            meshes.append(nv.mesh(k, r))
            continue
        name, column, row = places[entry_of(k)]
        tile = grain_of(name)
        v, n, uv, c, t = cut(r, tile)
        uv = ((column, row) + (uv * (tile - 2 * EDGE) + EDGE) / tile) * tile / SHEET
        title = f'textures\\boston\\sheet_{name}'
        finish = nv.Finish(title + '.dds', title + '_n.dds', -1 if k.alpha < 0 or k.blend else 128, k.blend, k.both, k.decal, 1., True)
        sheets[finish].append((v, n, uv.astype('f4'), c, t))
    return meshes + [nv.mesh(k, nv.joined(r)) for k, r in sheets.items()]


def write(job):
    """Steps 3 and 4 for one cell: the models of its quarters."""
    from . import bake
    cell, own, places, wanted, folder = job
    path = Path(folder) / f'meld-{cell[0]}_{cell[1]}.tmp'
    made, solids = pickle.loads(path.read_bytes())
    path.unlink()
    out = []
    for q in sorted({*made, *solids}):
        parts = made.get(q, {})
        points = [r[0] for r in parts.values()] or [v for v, _ in solids[q]]
        middle = np.r_[(np.array(q) + .5) * bake.QUARTER, np.round((min(p[:, 2].min() for p in points) + max(p[:, 2].max() for p in points)) / 2)]
        parts = {k: (r[0] - middle.astype('f4'), *r[1:]) for k, r in parts.items()}
        nothing = nv.mesh(nv.Finish(bake.WHITE, bake.FLAT, shiny=False), (np.zeros((3, 3), 'f4'), np.float32([[0, 0, 1]] * 3), np.zeros((3, 2), 'f4'), np.ones((3, 4), 'f4'), np.array([[0, 1, 2]])))
        near = laid(parts, own.get(q, ()), places) or [nothing]
        far = bake.distant({k: [r] for k, r in parts.items()}, wanted, FAR_ERROR, FAR_SHARE)
        some = solids.get(q, [])
        base = np.cumsum([0] + [len(v) for v, _ in some])
        solid = (np.concatenate([v for v, _ in some]) - middle, np.concatenate([t + b for (_, t), b in zip(some, base)])) if some else (np.empty((0, 3)), np.empty((0, 3), int))
        first, *more = bake.bodies(*solid)
        name = f'boston\\m\\{cell[0]}_{cell[1]}_{q[0]}_{q[1]}'
        lo, hi = np.min([m.v.min(0) for m in near], 0), np.max([m.v.max(0) for m in near], 0)
        box = lambda a, b: [*np.floor(a).astype(int).tolist(), *np.ceil(b).astype(int).tolist()]
        count = lambda meshes: (sum(len(m.t) for m in meshes), sum(-(-len(m.t) // nv.TRIANGLES) for m in meshes))
        (a, b), (c, d) = count(near), count(far)
        out.append((name + '.nif', nv.model(name, near, first, far or None, bake.CHANGE), middle.tolist(), dict(triangles=a, shapes=b, solid=len(solid[1]), far_triangles=c, far_shapes=d, box=box(lo, hi))))
        for n, (v, t) in enumerate(more):
            out.append((f'{name}_{n}.nif', nv.model(name, [nothing], (v, t)), middle.tolist(), dict(triangles=1, shapes=1, solid=len(t), box=box(v.min(0), v.max(0)))))
    used = {p for q in made for k in made[q] for p in (k.diffuse, k.normal) if any(p.encode() in raw for _, raw, *_ in out)}
    return cell, out, used


def melded(block, hands, places, drop, folder, lean=False):
    """Everything of the block that nobody uses: ([(cell, model, bytes, middle, numbers)], sheets, pictures still needed, what was missing, numbers)."""
    library(folder.parent / 'rays')                                 # built once, before there are several of us
    jobs, told = [], Counter()
    _, one = np.unique(np.floor(places / (128, 128, 64)), axis=0, return_index=True)
    places = places[one]
    for c in block.cells:
        some = []
        for r in block.refs:
            if r.cell == c.at and r.merged is None and not alone(block.bases[r.base].tag, r.place):
                model, swap, row = block.look(r)
                some.append((model, tuple(sorted(block.swaps.get(swap, {}).items())), row, r.place, r.scale))
        height = next((v for k, v in c.land or () if k == b'VHGT'), None)
        jobs.append((c.at, block.merged_files(c), some, hills(height, *c.at) if height else np.empty((0, 3, 3)), places, drop, LEAN_BANDS if lean else BANDS, str(folder)))
    sizes, wanted, missing = {}, {}, Counter()
    for cell, parts, needs, lost, said in hands.map(gather, jobs):
        sizes.update({(cell, q): p for q, p in parts.items()})
        wanted.update(needs)
        missing.update(lost)
        told.update(said)
    own, spots = sorted_out(sizes, (2, 600) if lean else CUTS)
    pages = defaultdict(list)
    for entry, (name, column, row) in spots.items():
        pages[name].append((entry, column, row, wanted.get(entry[0]), wanted.get(entry[1])))
    told['sheets'], told['on_sheets'], told['fine'] = len(pages), len(spots), sum('fine' in name for name, _, _ in spots.values())
    sheets = {}
    for some in hands.map(sheet, sorted(pages.items())):
        sheets.update(some)
    models, used = [], set()
    todo = [(c.at, {q: own[c.at, q] for at, q in own if at == c.at}, spots, wanted, str(folder)) for c in block.cells]
    for cell, out, needs in hands.map(write, todo):
        models += [(cell, *row) for row in out]
        used |= needs
    return models, sheets, {k: wanted[k] for k in used if k in wanted}, missing, dict(told)
