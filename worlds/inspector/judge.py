"""What rays can decide about a place without anybody looking: holes, open backs, things that float or are sunk, surfaces that shimmer, and where a person can stand."""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from rays import FAR, GROUND, SEE_THROUGH, SOLID, WATER, sphere

EYES, HEAD, BODY = 118, 128, 18                 # units: how high a person looks out, how tall they are, and half their width
STEP = 40                                       # what a person steps up
DEEP = 95                                       # water deeper than this one swims in, with the head out
FEET = 32                                       # between two places looked at as a place to stand
LEVEL = .7                                      # how steep a floor may be: the upward part of its normal
ROOMY = 150                                     # as far from a wall as one ever needs to be
FLOORS = 8                                      # storeys looked for under one point
RAYS = 20000                                    # from one pair of eyes: about one and a half degrees apart
SMALL = 6                                       # square degrees: what is smaller nobody notices
DOWN = np.array((0, 0, -1.))
UP = -DOWN
SIDES = np.array([(np.cos(a), np.sin(a), 0) for a in np.arange(8) * np.pi / 4])
BODY_HEIGHTS = (STEP + 6, 80, 115)
WALL_HEIGHTS = (60, 100)


@dataclass
class Fault:
    what: str
    where: tuple                                # x, y, z
    thing: str = ''
    size: float = 0.                            # how bad: more is worse. Units, or degrees squared of what one sees
    seen_from: tuple = ()


@dataclass
class Spots:
    """Where a person can stand and get to on foot."""
    places: np.ndarray                          # (n, 3)
    room: np.ndarray                            # how far it is to the next wall


def stand(scene, low, high, start):
    """Every place in the rectangle that can be reached on foot from ``start``, which may be several places."""
    rays = scene.rays
    across, along = (np.arange(a + FEET / 2, b, FEET) for a, b in zip(low, high))
    grid = np.stack(np.meshgrid(across, along, indexing='ij'), -1).reshape(-1, 2)
    top = rays.corners[..., 2].max() + 100
    points = np.c_[grid, np.full(len(grid), top)]
    index = np.arange(len(grid))
    floors, columns = [], []
    for _ in range(FLOORS):
        reach, number, _ = rays.cast(points, DOWN, wanted=SOLID | GROUND, passed=0)
        hit = number >= 0
        points, index, reach, number = points[hit], index[hit], reach[hit], number[hit]
        if not len(points):
            break
        points = points + DOWN * reach[:, None]
        flat = np.abs(rays.normal(number)[:, 2]) > LEVEL
        floors.append(points[flat])
        columns.append(index[flat])
        points = points + DOWN * 2
    if not floors:
        return Spots(np.empty((0, 3)), np.empty(0))
    floors, columns = np.concatenate(floors), np.concatenate(columns)
    floors[:, 2] = _afloat(rays, floors)
    fits, room = _fits(rays, floors)
    floors, columns, room = floors[fits], columns[fits], room[fits]
    if not len(floors):
        return Spots(floors, room)
    reached = _walked(rays, floors, columns, (len(across), len(along)), np.atleast_2d(start))
    return Spots(floors[reached], room[reached])


def _afloat(rays, floors):
    """Where the feet are: on the floor, or, in water too deep to stand in, so high that the head is out."""
    reach, number, _ = rays.cast(floors, UP, 5000, wanted=WATER, passed=0)
    return floors[:, 2] + np.where((number >= 0) & (reach > DEEP), reach - DEEP, 0)


def _fits(rays, floors):
    """Whether a body fits on each floor, and how far it is to the next wall."""
    height, near = _clearance(rays, floors)
    return (height >= HEAD) & (near > BODY), near


def _clearance(rays, floors):
    """Measure from the floor, starting the vertical ray just above surface seams."""
    above, _, _ = rays.cast(floors + UP * 4, UP, HEAD, wanted=SOLID | GROUND, passed=0)
    near = np.full(len(floors), FAR)
    for high in BODY_HEIGHTS:
        for side in SIDES:
            reach, _, _ = rays.cast(floors + UP * high, side, ROOMY, wanted=SOLID | GROUND, passed=0)
            near = np.minimum(near, reach)
    return above + 4, near


def _walked(rays, floors, columns, shape, start):
    """Which floors are reached from the start by steps to the four sides."""
    storeys = _storeys(floors, columns, shape[0] * shape[1])
    heights = np.where(storeys >= 0, floors[storeys, 2], np.inf)
    reached = np.zeros(len(floors), bool)
    edge = []
    for one in start:
        near = np.linalg.norm((floors - one) * (1, 1, .2), axis=1)
        if near.min() < 4 * FEET:
            edge.append(int(near.argmin()))
    edge = np.array(edge, int)
    reached[edge] = True
    while len(edge):
        column, row = np.divmod(columns[edge], shape[1])
        here, there = [], []
        for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = column + x, row + y
            inside = (a >= 0) & (a < shape[0]) & (b >= 0) & (b < shape[1])
            beside = a[inside] * shape[1] + b[inside]
            # Whoever walks on comes to the highest floor that is not too high, and never through it to one below.
            low = heights[beside] <= floors[edge[inside], 2][:, None] + STEP
            top = storeys[beside, np.argmax(low, 1)]
            new = low.any(1) & ~reached[top]
            here.append(edge[inside][new])
            there.append(top[new])
        here, there = np.concatenate(here), np.concatenate(there)
        first, second = floors[here], floors[there]
        way = (second - first) * (1, 1, 0)
        first[:, 2] = np.maximum(first[:, 2], second[:, 2]) + STEP + 6
        reach, _, _ = rays.cast(first, way / FEET, FEET, wanted=SOLID | GROUND, passed=0)
        edge = np.unique(there[reach >= FEET - .1])
        reached[edge] = True
    return reached


def _storeys(floors, columns, count):
    """The floors of each column, the highest first, and -1 where there are no more."""
    order = np.lexsort((-floors[:, 2], columns))
    sorted_columns = columns[order]
    first = np.searchsorted(sorted_columns, sorted_columns)
    storeys = np.full((count, FLOORS), -1)
    storeys[sorted_columns, np.arange(len(order)) - first] = order
    return storeys


def look(scene, spot, bounds):
    """What is wrong in the sight of somebody who stands at ``spot``: a list of Faults, and how far one sees in each of the RAYS ways.

    ``bounds``: the corners of the place, x and y. A look that ends in nothing inside them went through a hole; outside, it went over the edge of the world.
    """
    rays = scene.rays
    eyes = np.asarray(spot, float) + UP * EYES
    ways = sphere(RAYS)
    far, seen, _ = rays.cast(eyes, ways, passed=SOLID, drawn=True)
    faults = []
    nothing = seen < 0
    if scene.outdoors:
        nothing &= ways[:, 2] < -.02
    faults += _nothing(scene, eyes, ways[nothing], spot, bounds)
    faults += _backs(scene, eyes, ways, far, spot)
    faults += _shimmer(scene, eyes, ways, far, seen, spot)
    return [fault for fault in faults if fault.size >= SMALL], far


def _angle(count):
    """How much of the sight so many rays are, in square degrees."""
    return count * 41253 / RAYS


def _nothing(scene, eyes, ways, spot, bounds):
    """Looks that meet nothing at all."""
    if not len(ways):
        return []
    if not scene.outdoors:
        return [Fault('One looks out of the room into nothing', tuple(eyes + way * 300), size=_angle(count), seen_from=tuple(spot)) for way, count in _bundles(ways)]
    faults = []
    leaves, over = _leaving(scene, eyes, ways, bounds)
    for what, chosen in (('The end of the world is in sight', over), ('Hole in the ground', ~over)):
        for way, count in _bundles(ways[chosen]):
            at = leaves[chosen][np.argmax(ways[chosen] @ way)] if what.startswith('The end') else eyes + way * min(-EYES / way[2], 9000)
            faults.append(Fault(what, tuple(at), size=_angle(count), seen_from=tuple(spot)))
    return faults


def _leaving(scene, eyes, ways, bounds):
    """Where looks leave the land, and whether they go over its edge. What does not went through a hole on the way."""
    low, high = np.array(bounds[0]) + 40, np.array(bounds[1]) - 40
    with np.errstate(divide='ignore'):
        until = np.where(ways[:, :2] > 0, (high - eyes[:2]) / ways[:, :2], (low - eyes[:2]) / ways[:, :2])
    leaves = eyes + ways * np.abs(until).min(1)[:, None]
    _, under, _ = scene.rays.cast(leaves, DOWN, passed=SOLID)
    return leaves, under >= 0


def _bundles(ways, wide=np.cos(np.radians(12))):
    """Looks that go nearly the same way, as one: its middle, and how many there are."""
    left = ways
    while len(left):
        near = left @ left[0] > wide
        middle = left[near].mean(0)
        yield middle / np.linalg.norm(middle), int(near.sum())
        left = left[~near]


def _backs(scene, eyes, ways, far, spot):
    """Things whose back is towards the eyes: the game does not draw it, so one looks into or through them."""
    rays = scene.rays
    reach, number, back = rays.cast(eyes, ways, passed=SOLID | SEE_THROUGH)
    bare = back & (number >= 0) & (rays.marks(number) & 1 == 0) & (reach < far - 1)
    whose = rays.whose(number)
    faults = []
    for k in np.unique(whose[bare]):
        chosen = bare & (whose == k)
        way = np.flatnonzero(chosen)[np.argmin(reach[chosen])]
        name = scene.things[k].said if k >= 0 else 'the ground'
        faults.append(Fault('Open at the back', tuple(eyes + ways[way] * reach[way]), name, _angle(chosen.sum()), tuple(spot)))
    return faults


def _shimmer(scene, eyes, ways, far, seen, spot, thin=.12):
    """Two surfaces in one place: the game cannot tell which is in front, and they flicker."""
    rays = scene.rays
    ok = (seen >= 0) & (far < 6000)
    ok[ok] = rays.marks(seen[ok]) & SEE_THROUGH == 0
    index = np.flatnonzero(ok)
    first = seen[index]
    whose = rays.whose(first)
    slant = np.abs((rays.normal(first) * ways[index]).sum(1))
    behind, second, _ = rays.cast(eyes + ways[index] * (far[index] - .5)[:, None], ways[index], .5 + thin / np.maximum(slant, .1), without=whose, passed=SOLID | SEE_THROUGH, drawn=True)
    same = second >= 0
    same[same] = (rays.normal(first[same]) * rays.normal(second[same])).sum(1) > .999
    gap = (np.abs(behind - .5) * slant)
    same &= gap < thin
    faults = []
    pairs = np.c_[whose, rays.whose(second)][same]
    for a, b in np.unique(np.sort(pairs, 1), axis=0):
        chosen = np.flatnonzero(same)[(np.sort(pairs, 1) == (a, b)).all(1)]
        names = [scene.things[k].said if k >= 0 else 'the ground' for k in (a, b)]
        at = eyes + ways[index[chosen[0]]] * far[index[chosen[0]]]
        faults.append(Fault('Two surfaces in one place flicker', tuple(at), ' and '.join(names), _angle(len(chosen)), tuple(spot)))
    return faults


def things(scene, low, high):
    """Faults of single things in a rectangle: not there, floating, sunk, twice in one place."""
    faults = [Fault('Its model is missing' if path.startswith('meshes') else f'Its picture is missing: {path}', tuple(thing.place), thing.said, 1000) for thing, path in _once(scene.missing)]
    drawn = [(k, thing) for k, thing in enumerate(scene.things) if thing.low is not None and not scene.parked(thing) and (thing.high[:2] > low).all() and (thing.low[:2] < high).all()]
    points = {k: _edges(scene, thing) for k, thing in drawn}
    faults += _floating(scene, drawn, points)
    faults += _sunk(scene, drawn)
    faults += _hanging(scene, drawn)
    faults += _twice(drawn)
    faults += _people(scene)
    return faults


def _once(missing):
    known = set()
    for thing, path in missing:
        if (thing.base, path) not in known:
            known.add((thing.base, path))
            yield thing, path


def _seen(scene, thing):
    """The triangles of a thing that are drawn."""
    first, last = thing.triangles
    here = slice(first, last)
    return scene.rays.corners[here][(scene.rays.kinds[here] & SOLID) == 0]


def _edges(scene, thing, most=4000):
    """Lines along the edges of a thing: start, way and length."""
    corners = _seen(scene, thing)
    if len(corners) * 3 > most:
        corners = corners[np.linspace(0, len(corners) - 1, most // 3).astype(int)]
    start = corners.reshape(-1, 3)
    way = np.roll(corners, -1, 1).reshape(-1, 3) - start
    long = np.linalg.norm(way, axis=1)
    keep = long > 1e-3
    return start[keep], way[keep] / long[keep, None], long[keep]


TOUCH = 3.                                      # units: nearer than this is touching


def _floating(scene, drawn, points):
    """Things that touch nothing which, through others, rests on the ground or belongs to the room."""
    count = len(scene.things)
    group = np.arange(count + 1)                # the last one is the ground, and the water

    def leader(k):
        while group[k] != k:
            group[k] = group[group[k]]
            k = group[k]
        return k

    for k, _ in drawn:
        start, way, long = points[k]
        ways = [(start - way * TOUCH, way, long + 2 * TOUCH)]
        ways += [(start, side, TOUCH) for side in (DOWN, UP, *SIDES[::2])]
        for first, along, reach in ways:
            _, number, _ = scene.rays.cast(first, along, reach, without=k, passed=SOLID)
            for other in np.unique(scene.rays.whose(number)[number >= 0]):
                other = count if other < 0 else other        # the ground, or the water it swims on
                if other >= 0:
                    group[leader(k)] = leader(other)
    groups = defaultdict(list)
    for k, thing in drawn:
        groups[leader(k)].append(thing)
    ground = leader(count)
    if scene.inside_cell or ground not in groups:
        ground = max(groups, key=lambda g: np.sum([np.prod(t.high - t.low + 1) for t in groups[g]]))
    faults = []
    for g, members in groups.items():
        if g == ground:
            continue
        for thing in members:
            foot = (thing.low + thing.high) / 2 * (1, 1, 0) + (0, 0, thing.low[2] + .5)
            reach, number, _ = scene.rays.cast(foot[None], DOWN, 5000, without=scene.things.index(thing), passed=SOLID)
            gap = float(reach[0]) if number[0] >= 0 else 5000.
            faults.append(Fault('Floats and touches nothing', tuple(foot), thing.said, gap))
    return faults


def _sunk(scene, drawn):
    """Things that lie under the ground, by how much of them."""
    faults = []
    for k, thing in drawn:
        corners = _seen(scene, thing)
        middles = corners.mean(1)[:: max(1, len(corners) // 400)]
        reach, number, back = scene.rays.cast(middles, UP, 3000, without=k, passed=SOLID)
        whose = scene.rays.whose(number)
        level = np.array([_is_ground(scene, one) for one in whose])
        under = (number >= 0) & back & level
        share = under.mean()
        if share > .55 and thing.high[2] - thing.low[2] > 3:
            faults.append(Fault(f'{share:.0%} of it lies under the ground', tuple((thing.low + thing.high) / 2), thing.said, 100 * share))
    return faults


def _is_ground(scene, k):
    return k == -1 or k >= 0 and 'ground' in scene.things[k].model


def _hanging(scene, drawn):
    """Things that stand on one side and hang in the air on the other."""
    faults = []
    for k, thing in drawn:
        corners = _seen(scene, thing).reshape(-1, 3)
        foot = corners[corners[:, 2] < thing.low[2] + 4]
        wide = thing.high - thing.low
        if wide[2] < 12 or len(foot) < 3 or (foot[:, :2].max(0) - foot[:, :2].min(0) < .4 * wide[:2]).any():
            continue
        foot = foot[:: max(1, len(foot) // 300)]
        reach, number, _ = scene.rays.cast(foot + UP * 2, DOWN, 400, without=k, passed=SOLID)
        gap = reach - 2
        inside, _, back = scene.rays.cast(foot, UP, wide[2], without=k, passed=SOLID)
        stuck = back & (inside < wide[2])                          # that part of the foot is in the ground
        rests = ~stuck & (number >= 0) & (gap < 6)
        gap = gap[(number >= 0) & ~stuck]                          # under the shell of a room there is nothing, and that is as it should be
        if rests.sum() < .1 * len(foot) or len(gap) < .7 * len(foot):
            continue
        if np.percentile(gap, 85) > max(10., .06 * wide[2]):
            at = foot[(number >= 0) & ~stuck][int(np.argmax(gap))]
            faults.append(Fault(f'One side hangs {np.percentile(gap, 95):.0f} units in the air', tuple(at), thing.said, float(np.percentile(gap, 95))))
    return faults


def _twice(drawn):
    faults, known = [], {}
    for _, thing in drawn:
        mark = thing.base, tuple(np.round(thing.place)), tuple(np.round(thing.turn, 1))
        if mark in known:
            faults.append(Fault(f'Stands twice in one place, as {known[mark].said} too', tuple(thing.place), thing.said, 500))
        known[mark] = thing
    return faults


def _people(scene):
    """People and animals whose feet are not on a floor."""
    faults = []
    for thing in scene.things:
        if thing.kind not in ('ACHR', 'ACRE') or thing.off or scene.parked(thing):
            continue
        reach, number, _ = scene.rays.cast(thing.place[None] + UP * 60, DOWN, 3000, wanted=SOLID | GROUND, passed=0)
        gap = float(reach[0]) - 60 if number[0] >= 0 else 3000.
        if abs(gap) > 12:
            faults.append(Fault(f'Begins {abs(gap):.0f} units {"over" if gap > 0 else "in"} the floor', tuple(thing.place), thing.said, abs(gap)))
    return faults


@dataclass
class _Wall:
    """Keep one reproducible sightline per object, favouring a clear approach."""
    count: int = 0
    clear: bool = False
    feet: tuple = ()
    hit: tuple = ()

    def add(self, feet, hit, clear=False):
        if not self.count or (clear and not self.clear):
            self.feet = tuple(feet)
            self.hit = tuple(hit)
            self.clear = clear
        self.count += 1


def walls(scene, spots, near=48., big=70., most=60000):
    """Compare visible and solid surfaces from up to ``most`` standing positions."""
    rays = scene.rays
    places = spots.places[:: len(spots.places) // most + 1]
    reach = 60 + near + 1
    through, unseen = defaultdict(_Wall), defaultdict(_Wall)
    for high in WALL_HEIGHTS:
        for side in SIDES:
            start = places + UP * high
            seen, what, _ = rays.cast(start, side, reach, passed=SOLID | SEE_THROUGH, drawn=True)
            glimpsed, _, _ = rays.cast(start, side, reach, passed=SOLID)
            felt, body, _ = rays.cast(start, side, reach, wanted=SOLID | GROUND, passed=0)
            gaps = np.flatnonzero((what >= 0) & (seen < 60) & (felt > seen + near))
            if len(gaps):
                clear = _gaps(rays, places[gaps], side, seen[gaps])
                for k, owner, open_way in zip(gaps, rays.whose(what[gaps]), clear):
                    through[owner].add(places[k], start[k] + side * seen[k], open_way)
            solid = np.flatnonzero((body >= 0) & (felt < 60) & (glimpsed > felt + near))
            for k, owner in zip(solid, rays.whose(body[solid])):
                unseen[owner].add(places[k], start[k] + side * felt[k])
    faults = []
    for met in (through, unseen):
        for k, wall in met.items():
            if k < 0 or wall.count < 4:
                continue
            thing = scene.things[k]
            if thing.low is not None and (thing.high - thing.low).max() < big:
                continue
            what = 'Collision extends past the visible surface'
            if met is through:
                if wall.clear:
                    what = 'Possible gap in collision behind a visible surface'
                else:
                    what = 'Visible surface lacks matching collision here, approach blocked at another height'
            faults.append(Fault(what, wall.hit, thing.said, wall.count, wall.feet))
    return faults


def _gaps(rays, feet, side, seen):
    """A clear ray through a surface can pass over a solid barrier at waist height."""
    # Check to one body radius past the visible surface along that exact approach.
    distance = seen + BODY
    clear = np.ones(len(feet), dtype=bool)
    for height in BODY_HEIGHTS + WALL_HEIGHTS:
        reach, _, _ = rays.cast(feet + UP * height, side, 60 + BODY + 1, wanted=SOLID | GROUND, passed=0)
        clear &= reach >= distance
        if not clear.any():
            break
    return clear


def edges(scene, spots):
    """Places where whoever walks on falls out of the world."""
    faults = []
    for side in SIDES[::2]:
        beside = spots.places + side * FEET + UP * (STEP + 6)
        ways = ((spots.places + UP * (STEP + 6), side, FEET), (beside, DOWN, FAR))
        wall, _, _ = scene.rays.cast(*ways[0], wanted=SOLID | GROUND, passed=0)
        _, under, _ = scene.rays.cast(*ways[1], wanted=SOLID | GROUND, passed=0)
        for k in np.flatnonzero((wall >= FEET) & (under < 0)):
            faults.append(beside[k])
    if not faults:
        return []
    faults = np.array(faults)
    found = []
    while len(faults):
        near = np.linalg.norm(faults - faults[0], axis=1) < 600
        found.append(Fault('One can walk off the edge and fall for ever', tuple(faults[near].mean(0)), size=float(near.sum())))
        faults = faults[~near]
    return found


def doors(scene, others):
    """Check the exact door arrivals with the same slope and clearance limits as standing spots."""
    entries = list(others)
    if not entries:
        return []
    arrivals = np.array([at[:3] for _, at in entries], float)
    rays = scene.rays
    reach, number, _ = rays.cast(arrivals + UP * STEP, DOWN, 400, wanted=SOLID | GROUND, passed=0)
    supported = (number >= 0) & (np.abs(reach - STEP) <= 45)
    issues = dict.fromkeys(np.flatnonzero(~supported), 'Whoever comes through this door does not land on a floor')
    near = np.flatnonzero(supported)
    if len(near):
        level = np.abs(rays.normal(number[near])[:, 2]) > LEVEL
        for k in near[~level]:
            issues[k] = 'The surface at the door landing is too steep to stand on'
        landings = near[level]
        if len(landings):
            feet = arrivals[landings] + UP * (STEP - reach[landings, None])
            heights, sides = _clearance(rays, feet)
            for k, height, side in zip(landings, heights, sides):
                if height < HEAD:
                    issues[k] = f'Only {height:.1f} units of headroom at the door landing'
                elif side <= BODY:
                    issues[k] = f'Only {side:.1f} units of side clearance at the door landing'
    return [Fault(issues[k], tuple(arrivals[k]), entries[k][0], 1000) for k in sorted(issues)]
