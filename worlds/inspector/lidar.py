"""What is drawn against what one bumps into, all the way round, over a whole place: first a wide grid, then a finer one twice more
wherever the two do not agree. It needs no game.

python -B worlds/inspector/lidar.py <plugin> <place> <folder> [--within W S E N] [--road] [--domes N] [--also folder] [--game folder]

WALL:   one bumps into it well before anything is drawn there.
GHOST:  it is drawn, and one walks or drives straight into it.
INSIDE: whoever stands here is in the middle of something drawn.
HOLLOW: from somewhere on the ground one looks into the back of a rock, which the game does not draw. Its cliffs are shells without a back.
Each fault that stays gets a dome: the whole view round from a driver's height, and the place from above, the solid shape in red.
"""
import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import judge
import scene as scenes
from rays import GLASS, GROUND, LEAF, SOLID, WATER, sphere

STEPS = 1024, 256, 64                           # units between two places to look from
HEIGHTS = 60, 150, 260                          # knee, driver, and the top of a loaded truck
LOOKS = 480                                     # ways out of each pair of eyes
REACH = 1400                                    # as far as they compare
APART = 70                                      # a metre between the two is a fault
LOOSE = GLASS | LEAF | WATER                    # leaves, glass and water need not be solid
MOST = 15000                                    # places in one step


@dataclass
class Fault:
    what: str
    thing: str
    model: str
    size: float = 0                             # units between the drawn and the solid
    count: int = 0
    where: tuple = ()                           # the point of the worst
    seen_from: tuple = ()
    spots: set = field(default_factory=set)


def grid(low, high, step):
    x, y = np.meshgrid(np.arange(low[0] + step / 2, high[0], step), np.arange(low[1] + step / 2, high[1], step))
    return np.c_[x.ravel(), y.ravel()]


def ground(rays, at):
    """The height of the land, which is where people and cars are, whatever is above it. NaN where there is none."""
    start = np.c_[at, np.full(len(at), 2e5)]
    reach, number, _ = rays.cast(start, judge.DOWN, wanted=GROUND, passed=0)
    return np.where(number >= 0, 2e5 - reach, np.nan)


def compare(scene, eyes, ways=None, reach=REACH):
    """From every pair of eyes in every way: how far to what is drawn, and to what is solid, and whose they are."""
    rays, ways = scene.rays, sphere(LOOKS) if ways is None else ways
    start, way = np.repeat(eyes, len(ways), 0), np.tile(ways, (len(eyes), 1))
    drawn, first, back = rays.cast(start, way, reach, passed=SOLID | LOOSE)
    solid, second, _ = rays.cast(start, way, reach, wanted=SOLID | GROUND, passed=0)
    drawn, solid = np.where(first >= 0, drawn, reach), np.where(second >= 0, solid, reach)
    return start, way, drawn, first, back & (first >= 0), solid, second


NEAR = sphere(96)


def alone(scene, points, solid):
    """Which points have nothing drawn within APART of them, or, with ``solid`` False, nothing solid. One look along a ray cannot tell:
    beside the edge of a thing it goes past the one shape and still meets the other."""
    rules = {'passed': SOLID} if solid else {'wanted': SOLID | GROUND, 'passed': 0}
    lone = np.zeros(len(points), bool)
    for start in range(0, len(points), 20000):
        some = points[start:start + 20000]
        _, number, _ = scene.rays.cast(np.repeat(some, len(NEAR), 0), np.tile(NEAR, (len(some), 1)), APART, **rules)
        lone[start:start + 20000] = (number.reshape(len(some), -1) < 0).all(1)
    return lone


def scan(scene, at, only=None):
    """The faults seen from the places ``at``. ``only``: a mask of the ends of rays that matter."""
    faults, bad = {}, set()
    high = ground(scene.rays, at)
    for start in range(0, len(at), 700):
        spots, floor = at[start:start + 700], high[start:start + 700]
        there = np.isfinite(floor)
        spots, floor = spots[there], floor[there]
        if not len(spots):
            continue
        for up in HEIGHTS:
            eyes = np.c_[spots, floor + up]
            begin, way, drawn, first, back, solid, second = compare(scene, eyes)
            whose, whose_solid = scene.rays.whose(first), scene.rays.whose(second)
            back = back.reshape(len(eyes), -1)
            within = back.mean(1) > .6
            # Closed in by the solid shape as well, nobody ever gets there, and it is no fault.
            closed = ((solid < drawn + APART) & (second >= 0)).reshape(back.shape).mean(1) > .6
            for k in np.flatnonzero(within & ~closed):
                owner = np.bincount(whose.reshape(back.shape)[k][back[k]] + 2).argmax() - 2
                _note(faults, bad, scene, 'INSIDE', owner, 100., eyes[k], eyes[k], spots[k])
            steady = np.repeat(~within, len(way) // len(eyes))
            near = np.minimum(drawn, solid)[:, None] * way + begin
            matters = steady & ((only is None) or only(near))
            # The solid shape of the land itself is what is drawn of it.
            wall = matters & (second >= 0) & (whose_solid >= 0) & (solid < drawn - APART)
            ghost = matters & (first >= 0) & (whose >= 0) & (drawn < solid - APART) & ~back.ravel()
            for name, mask, owners, gap in (('WALL', wall, whose_solid, drawn - solid), ('GHOST', ghost, whose, solid - drawn)):
                rows = np.flatnonzero(mask)
                if len(rows):
                    # One of each thing from each place is enough: the one with the widest gap.
                    rows = rows[np.argsort(-gap[rows])]
                    _, one = np.unique(np.c_[rows // (len(way) // len(eyes)), owners[rows]], axis=0, return_index=True)
                    rows = rows[one]
                    rows = rows[alone(scene, near[rows], name == 'WALL')]
                for i in rows:
                    _note(faults, bad, scene, name, owners[i], float(gap[i]), near[i], begin[i], begin[i, :2])
    return faults, bad


def _note(faults, bad, scene, what, owner, size, where, eye, spot):
    thing = scene.things[owner] if owner >= 0 else None
    key = what, thing.number if thing else int(owner)
    if key not in faults:
        faults[key] = Fault(what, thing.said if thing else 'the land', thing.model if thing else '')
    fault = faults[key]
    fault.count += 1
    fault.spots.add(tuple(np.round(spot).astype(int).tolist()))
    bad.add(tuple(np.round(spot).astype(int).tolist()))
    if size > fault.size:
        fault.size, fault.where, fault.seen_from = size, tuple(np.round(where).tolist()), tuple(np.round(eye).tolist())


def sweep(scene, low, high, only=None, walk=None):
    """All three steps. ``walk``: a mask of the places somebody can be at."""
    at, faults = grid(low, high, STEPS[0]), {}
    for k, step in enumerate(STEPS):
        if walk is not None:
            at = at[walk(at)]
        if len(at) > MOST:
            print(f'   only {MOST} of {len(at)} places at {step} units', flush=True)
            at = at[np.random.default_rng(1).choice(len(at), MOST, replace=False)]
        found, bad = scan(scene, at, only)
        faults.update(found)
        print(f'   every {step} units: {len(at)} places, {len(bad)} where it does not agree, {len(found)} things', flush=True)
        if k + 1 < len(STEPS) and bad:
            finer = STEPS[k + 1]
            inner = grid((-step / 2,) * 2, (step / 2,) * 2, finer)
            at = np.unique((np.array(sorted(bad))[:, None] + inner).reshape(-1, 2), axis=0)
        elif not bad:
            break
    return sorted(faults.values(), key=lambda one: ('INSIDE', 'WALL', 'GHOST').index(one.what) * 1e9 - one.size * len(one.spots))


SHELLS = 'rock', 'cliff', 'canyon', 'mountain', 'boulder', 'dirtpile'
FAR_LOOKS, FAR, EVERY = 1600, 6000, 1024        # a rock is seen from further off than one bumps into it
SEEN = 12                                       # looks that go in at the back before it counts


def shut_in(scene, eyes, thing):
    """The eyes that are within the solid shape of a thing. Nobody gets there, so nobody sees its inside."""
    turn = np.arange(12) * np.pi / 6
    ways = np.r_[np.c_[np.cos(turn), np.sin(turn), np.zeros(12)], [(0, 0, 1)]]
    _, number, _ = scene.rays.cast(np.repeat(eyes, 13, 0), np.tile(ways, (len(eyes), 1)), FAR, wanted=SOLID, passed=0)
    mine = np.where(number >= 0, scene.rays.whose(number) == thing, False).reshape(-1, 13)
    return mine.sum(1) >= 7


def hollow(scene, low, high, only=None):
    """The rocks that somebody on the ground sees from behind, where they are open."""
    shell = np.array([any(word in thing.model.lower() for word in SHELLS) for thing in scene.things] + [False, False])
    at = grid(low, high, EVERY)
    if only is not None:
        at = at[only(at)]
    ways, faults = sphere(FAR_LOOKS), {}
    floor = ground(scene.rays, at)
    eyes = np.c_[at, floor + HEIGHTS[1]][np.isfinite(floor)]
    for start in range(0, len(eyes), 400):
        some = eyes[start:start + 400]
        begin, way = np.repeat(some, len(ways), 0), np.tile(ways, (len(some), 1))
        reach, number, back = scene.rays.cast(begin, way, FAR, passed=SOLID | WATER)
        whose = np.where(number >= 0, scene.rays.whose(number), -1)
        rows = np.flatnonzero(back & shell[whose])
        inside = np.bincount(np.repeat(np.arange(len(some)), len(ways)), back) > .6 * len(ways)
        rows = rows[~inside[rows // len(ways)]]
        for thing in np.unique(whose[rows]):
            mine = rows[whose[rows] == thing]
            mine = mine[~shut_in(scene, some, thing)[mine // len(ways)]]
            if not len(mine):
                continue
            place, looks = np.unique(mine // len(ways), return_counts=True)
            if thing not in faults:
                faults[thing] = Fault('HOLLOW', scene.things[thing].said, scene.things[thing].model)
            one = faults[thing]
            one.count += len(mine)
            one.spots |= {tuple(np.round(some[k, :2]).astype(int).tolist()) for k in place}
            if looks.max() > one.size:
                worst = mine[mine // len(ways) == place[looks.argmax()]][0]
                one.size, one.seen_from = float(looks.max()), tuple(np.round(begin[worst]).tolist())
                one.where = tuple(np.round(begin[worst] + way[worst] * reach[worst]).tolist())
    return sorted((one for one in faults.values() if one.size >= SEEN), key=lambda one: -one.count)


def shade(scene, start, way, reach):
    """A picture out of rays: what is drawn in greys, and in red the solid that stands in front of it, in blue what is drawn and not solid."""
    drawn, first, _ = scene.rays.cast(start, way, reach, passed=SOLID | GLASS | WATER)
    solid, second, _ = scene.rays.cast(start, way, reach, wanted=SOLID | GROUND, passed=0)
    normal = scene.rays.normal(np.maximum(first, 0))
    light = .35 + .65 * np.abs(normal @ np.array((.35, .45, .82)))
    fade = np.clip(1.15 - drawn / reach, .25, 1)
    colour = np.where((first >= 0)[:, None], (light * fade)[:, None] * np.array((205, 200, 190)), np.array((120, 150, 185)))
    loose = scene.rays.marks(first) & (LOOSE | GROUND)
    drawn, solid = np.where(first >= 0, drawn, reach), np.where(second >= 0, solid, reach)
    wall, ghost = (second >= 0) & (solid < drawn - 25), (first >= 0) & (loose == 0) & (drawn < solid - 25)
    colour[wall] = colour[wall] * .35 + np.array((235, 40, 30)) * .65
    colour[ghost] = colour[ghost] * .45 + np.array((40, 90, 235)) * .55
    return colour.astype(np.uint8)


def dome(scene, eye, wide=1440):
    """Everything round one pair of eyes: north in the middle, straight up at the top edge."""
    turn, high = np.meshgrid((np.arange(wide) + .5) / wide * 2 * np.pi - np.pi, np.pi / 2 - (np.arange(wide // 2) + .5) / (wide // 2) * np.pi)
    way = np.c_[(np.cos(high) * np.sin(turn)).ravel(), (np.cos(high) * np.cos(turn)).ravel(), np.sin(high).ravel()]
    return shade(scene, np.asarray(eye, float), way, 6000).reshape(wide // 2, wide, 3)


def above(scene, eye, wide=720, reach=1800):
    """The same place from above, cut open at the height of a truck, so that what hangs lower than that is seen where it hangs."""
    x, y = np.meshgrid((np.arange(wide) + .5) / wide * 2 - 1, 1 - (np.arange(wide) + .5) / wide * 2)
    start = np.c_[eye[0] + x.ravel() * reach, eye[1] + y.ravel() * reach, np.full(x.size, eye[2] + 200.)]
    return shade(scene, start, np.broadcast_to(judge.DOWN, start.shape), 900).reshape(wide, wide, 3)


def picture(scene, eye, path, said=''):
    from PIL import Image, ImageDraw
    sheet = Image.fromarray(np.concatenate([dome(scene, eye), above(scene, eye)], 1))
    ImageDraw.Draw(sheet).text((10, 8), said, fill='yellow', stroke_width=2, stroke_fill='black')
    sheet.save(path, quality=85)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plugin', type=Path)
    parser.add_argument('place')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--within', type=float, nargs=4)
    parser.add_argument('--also', action='append', default=[], type=Path)
    parser.add_argument('--game', action='append', default=[], type=Path, help='the files of another game it needs, such as Tale of Two Wastelands')
    parser.add_argument('--domes', type=int, default=12)
    parser.add_argument('--hollow', action='store_true', help='only the rocks seen from behind')
    parser.add_argument('--at', type=float, nargs=3, action='append', default=[], help='only the dome of this place')
    args = parser.parse_args()
    scene = scenes.load(scenes.Book(args.plugin, args.also, games=args.game), args.place, args.folder)
    low, high = scene.bounds()
    low, high = (np.array(args.within[:2]), np.array(args.within[2:])) if args.within else (low[:2], high[:2])
    out = args.folder / args.place
    out.mkdir(parents=True, exist_ok=True)
    for k, eye in enumerate(args.at):
        picture(scene, eye, out / f'at{k}.jpg', f'{args.place} {eye}')
    if args.at:
        return
    faults = hollow(scene, low, high) if args.hollow else hollow(scene, low, high) + sweep(scene, low, high)
    rows = [{**vars(one), 'spots': len(one.spots)} for one in faults]
    (out / ('hollow.json' if args.hollow else 'lidar.json')).write_text(json.dumps(rows, indent=1))
    models = defaultdict(list)
    for one in faults:
        models[one.what, one.model].append(one)
    print(f'{args.place}: {len(scene.things)} things, {len(faults)} faults in {len(models)} models')
    for (what, model), group in sorted(models.items(), key=lambda row: -sum(len(one.spots) * one.size for one in row[1]))[:40]:
        worst = max(group, key=lambda one: one.size)
        print(f'{what:6} {len(group):4} x {model or "land":60} up to {worst.size:5.0f} at {worst.where}')
    for k, one in enumerate(faults[:args.domes]):
        picture(scene, one.seen_from, out / f'{"hollow" if args.hollow else "dome"}{k:02}.jpg', f'{one.what} {one.thing} {one.size:.0f} units')


if __name__ == '__main__':
    main()
