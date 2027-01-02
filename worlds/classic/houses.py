"""Find inhabited rooms on the old six-sided street grid.

What asks for ``around`` works on any grid: it answers the places beside one. ``tactics.houses`` brings its own.
"""
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

from .source import beside, place

HOLES = 3                                       # gaps without a door that a building may have. With more of them it is a ruin
DEEP = 3                                        # tiles from the street at which somebody is surely indoors, not under the eaves
WIDEST = 5                                      # tiles: a wider gap without a door is a broken or an open side, not a way in
LEAF, SLIT = 1., .3                             # metres: what one door closes, and what is too narrow for anybody
SCENERY, WALL = 2, 3                            # kinds of old things
TENT = re.compile(r'y(ar|bk|lf|rt)\d')             # walls of cloth and hide
DOOR, GAP = 1, 2                                # what a tile costs to close: a way out is looked for at a door first


@dataclass
class Opening:
    """One way into a house. ``doors``: the number of each door in it, by its tile. The first is the nearest to its middle."""
    pairs: list
    doors: dict
    at: np.ndarray
    inward: np.ndarray
    width: float
    inside: int
    outside: int

    @property
    def door(self):
        return next(iter(self.doors.values()), None)

    def gaps(self, doors):
        """What stays open when doors stand on these tiles: the middle and the width of every part."""
        if not doors:
            return [(self.at, self.width)]
        ends = {t for pair in self.pairs for t in pair}
        closed = set()
        for tile in doors:
            closed.add(tile)
            if tile not in ends:                # a door just behind the opening closes what is next to it
                closed.update(neighbours(tile))
        side = np.cross(self.inward, [0, 1, 0])
        found = []
        for row in rows([pair for pair in self.pairs if not closed & set(pair)]):
            spots = [place(a) @ side for a, _ in row]
            middle = np.mean(spots)
            low, high = min(spots) - .6, max(spots) + .6
            for tile in doors:
                door = place(tile) @ side
                if door < middle:
                    low = max(low, door + LEAF / 2)
                else:
                    high = min(high, door - LEAF / 2)
            if high - low > SLIT:
                found.append((self.at + side * ((low + high) / 2 - self.at @ side), high - low))
        return found


@dataclass
class House:
    tiles: set
    openings: list


@dataclass
class Side:
    """A straight stretch of the outline, with the tile crossings beneath it."""
    start: np.ndarray
    end: np.ndarray
    crossings: list
    before: int | None
    after: int | None


# In sixths of a column and halves of a row, adjacent hexagons share exact corners.
CORNERS = ((4, 0), (2, 1), (-2, 1), (-4, 0), (-2, -1), (2, -1))


def outlines(tiles):
    """Walk each rim with the room on the left, including rims around holes."""
    boundary = {}
    for tile in sorted(tiles):
        column = tile % 200
        row = 2 * (tile // 200) - column % 2
        corners = [(x - 6 * column, row + z) for x, z in CORNERS]
        for a, b in zip(corners, corners[1:] + corners[:1]):
            if (b, a) in boundary:
                del boundary[b, a]
            else:
                boundary[a, b] = tile

    edges = {a: (b, tile) for (a, b), tile in boundary.items()}
    while edges:
        first = point = next(iter(edges))
        points = []
        crossings = []
        while True:
            after, tile = edges.pop(point)
            a = np.array([point[0] * .8660254 / 6, 0., point[1] / 2])
            points.append(a)
            # Reflect the centre in the shared edge, even at the edge of the map.
            column = -(point[0] + after[0]) // 6 - tile % 200
            row = (point[1] + after[1] + tile % 2 + column % 2) // 2 - tile // 200
            outside = row * 200 + column
            crossings.append((tile, outside if outside in neighbours(tile) else None))
            point = after
            if point == first:
                break
        yield np.array(points), crossings


def hull(points):
    """Indices of the outer corners, in walking order."""
    order = sorted(range(len(points)), key=lambda i: tuple(points[i, ::2]))
    corners = set()
    for indices in (order, reversed(order)):
        chain = []
        for i in indices:
            while len(chain) >= 2:
                a, b = points[chain[-2:]]
                u, v = b - a, points[i] - b
                if u[0] * v[2] > u[2] * v[0] + 1e-9:
                    break
                chain.pop()
            chain.append(i)
        corners.update(chain)
    return sorted(corners)


def straight(points, a, b):
    """Keep recesses deeper than the half-step stagger of a row of tiles."""
    start, end = points[a], points[b]
    if b > a + 1:
        normal = np.cross(end - start, [0, 1, 0])
        normal /= np.linalg.norm(normal)
        depths = (points[a:b + 1] - start) @ normal
        # A shortcut may add room at a bend, but must never cut across a tile.
        if depths.min() < -1e-7 or depths.max() > .500001:
            split = a + (depths.argmin() if depths.min() < -1e-7 else depths.argmax())
            yield from straight(points, a, split)
            yield from straight(points, split, b)
            return
    yield a, b


def uncovered(points, crossings, covered, first, last):
    """Project the ends of old walls onto the straightened side."""
    direction = points[last] - points[first]
    direction /= np.linalg.norm(direction)
    offsets = (points[first:last + 1] - points[first]) @ direction
    line = points[first] + offsets[:, None] * direction
    start = first
    for end in range(first, last + 1):
        if end != last and covered[end] is None:
            continue
        if start < end:
            yield Side(line[start - first], line[end - first], crossings[start:end],
                       covered[start - 1], covered[end])
        start = end + 1


def open_sides(tiles, walls):
    """Parts of the rim with no old wall on either side of the crossing."""
    for points, crossings in outlines(tiles):
        corners = hull(points)
        first = corners[0]
        points = np.vstack((points[first:], points[:first + 1]))
        crossings = crossings[first:] + crossings[:first]
        covered = [next((t for t in pair if t in walls), None) for pair in crossings]
        # Keep a neighbour at either end so an old wall can straddle the first corner.
        covered.extend((covered[0], covered[-1]))
        corners = [i - first for i in corners] + [len(crossings)]
        for a, b in zip(corners, corners[1:]):
            for start, end in straight(points, a, b):
                yield from uncovered(points, crossings, covered, start, end)


def square(tile):
    return tile // 400 * 100 + tile % 200 // 2


def floor_squares(tiles):
    """Keep the frayed outer edge of the exported floor beyond the walls."""
    for number in {square(tile) for tile in tiles}:
        row, column = divmod(number, 100)
        for y in range(max(0, row - 1), min(100, row + 2)):
            for x in range(max(0, column - 1), min(100, column + 2)):
                yield y * 100 + x


def neighbours(tile):
    """Keep the east and west edges of the map apart."""
    for other in beside(tile):
        if 0 <= other < 40000 and abs(tile % 200 - other % 200) <= 1:
            yield other


def nearest(at):
    """The tile under a lamp or model that has no old serial number."""
    column = round(-at[0] / .8660254)
    row = round(at[2] + .5 * (column % 2))
    tile = row * 200 + column
    return min((tile, *neighbours(tile)), key=lambda t: np.sum((place(t)[::2] - at[::2]) ** 2))


def rows(pairs, around=neighbours):
    """Join neighbouring crossings along both sides of the threshold."""
    left = set(pairs)
    for pair in sorted(pairs):
        if pair not in left:
            continue
        left.remove(pair)
        row = [pair]
        for a, b in row:
            for i in (a, *around(a)):
                for j in (b, *around(b)):
                    if (i, j) in left:
                        left.remove((i, j))
                        row.append((i, j))
        yield row


def landing(starts, allowed, walkable, goal, around=neighbours, where=place, steps=2):
    """Prefer a full step past the first tile, without stepping through a wall. ``where``: the spot of a tile."""
    seen = set(starts)
    for _ in range(steps):
        seen.update({n for t in seen for n in around(t) if allowed(n)})
    return min((t for t in seen if t in walkable),
               key=lambda t: (np.linalg.norm(where(t) - goal), t), default=None)


def opening(row, tiles, walkable, street, doors, used):
    """Find the doors and two clear places to land for the whole opening."""
    points = np.array([(place(a) + place(b)) / 2 for a, b in row])
    at = points.mean(0)
    inward = sum(place(a) - place(b) for a, b in row)
    if np.linalg.norm(inward) < .1:
        inward = place(row[0][0]) - place(row[0][1])
    inward /= np.linalg.norm(inward)
    side = np.cross(inward, [0, 1, 0])
    width = np.ptp(points @ side) + 1.2
    ends = {t for pair in row for t in pair}
    near = ends | {n for t in ends for n in neighbours(t)}
    choices = sorted((t not in ends, np.linalg.norm(place(t) - at), doors[t], t)
                     for t in near if t in doors and doors[t] not in used)
    # Every leaf in the opening is a way in. Of the doors beside it only the nearest counts, and only when it has none itself.
    leaves = [row for row in choices if row[3] in ends] or choices[:1]
    leaves = {t: serial for _, _, serial, t in leaves}
    inside = landing((a for a, _ in row), tiles.__contains__, walkable, at + inward * 1.5)
    outside = landing((b for _, b in row), street.__contains__, walkable, at - inward * 1.5)
    if inside is None or outside is None:
        return None
    return Opening(row, leaves, at, inward, width, inside, outside)


def spread(starts, allowed, around=neighbours):
    """Every tile that can be walked to from ``starts``, with the number of steps."""
    steps = dict.fromkeys(starts, 0)
    todo = list(steps)
    for tile in todo:
        for n in around(tile):
            if n not in steps and allowed(n):
                steps[n] = steps[tile] + 1
                todo.append(n)
    return steps


def indoors(part, street, doors, people):
    """The tiles of ``part`` that lie behind its doorways.

    A roof reaches past the walls, so its edge says little. The doorways are the few tiles that have to be closed to keep
    the people in: the smallest cut between them and the street. Of several such cuts the outermost one counts.
    """
    near = spread((t for t in part if t not in doors and any(n in street for n in neighbours(t))),
                  lambda n: n in part and n not in doors)
    deep = {t for t in people if t in part and near.get(t, DEEP) >= DEEP}
    return behind(deep, part, street, doors) if deep else set()


def behind(deep, part, street, doors, around=neighbours, most=None):
    """The tiles of ``part`` on the inner side of the smallest cut between ``deep`` and the street.

    ``most``: what the cut may cost. Whatever needs a dearer one is open, and the answer is nothing.
    """
    room = {t: DOOR if t in doors else len(part) if t in deep else GAP for t in part}
    used = Counter()                            # what goes through each tile already
    flow = Counter()                            # and from one tile to the next

    def onward(state):
        """Where more can still go. A state is a tile, and whether its own room has been passed."""
        tile, passed = state
        if passed:
            if used[tile]:
                yield tile, False
            for n in around(tile):
                if n in part or n in street:
                    yield n, False
        else:
            if used[tile] < room[tile]:
                yield tile, True
            for n in around(tile):
                if flow[n, tile] > 0:
                    yield n, True

    cost = 0
    while True:
        came = {(t, True): None for t in sorted(deep)}
        todo = list(came)
        end = None
        for state in todo:
            for after in onward(state):
                if after in came:
                    continue
                came[after] = state
                if after[0] in street:
                    end = after
                    break
                todo.append(after)
            if end:
                break
        if end is None:
            break
        cost += 1
        if most is not None and cost > most:
            return set()
        while came[end] is not None:
            before = came[end]
            if before[0] == end[0]:
                used[end[0]] += 1 if end[1] else -1
            elif end[1]:
                flow[end[0], before[0]] -= 1
            else:
                flow[before[0], end[0]] += 1
            end = before

    # Whatever can still reach the street lies outside the cut that is nearest to it.
    outside = {(t, True) for t in part if any(n in street for n in around(t))}
    todo = list(outside)
    for tile, passed in todo:
        before = []
        if passed:
            if used[tile] < room[tile]:
                before.append((tile, False))
            before += [(n, False) for n in around(tile) if n in part and flow[tile, n] > 0]
        else:
            if used[tile]:
                before.append((tile, True))
            before += [(n, True) for n in around(tile) if n in part]
        for state in before:
            if state not in outside:
                outside.add(state)
                todo.append(state)
    return {t for t in part if (t, False) not in outside}


def find(x):
    """The buildings with people in them. A sealed pocket stays on the map unless only a counter closes it, and so does a building with an open side."""
    sky = Counter(x.roofs).most_common(1)[0][0]
    people = Counter(o['tile'] for o in x.objects if o['type'] == 1)
    shown = {thing.get('source_serial') for thing in x.things}
    doors = {o['tile']: o['serial'] for o in x.objects if o['door'] and o['serial'] in shown}
    walkable = set(x.walkable) | {o['tile'] for o in x.objects if o['door']}
    # A standing actor can itself be the reason a tile was marked busy.
    free = {t for t in walkable | doors.keys() | people.keys() if 0 <= t < 40000}
    covered = {t for t in free if x.roofs[square(t)] != sky}
    left = covered.copy()
    found = []
    for start in sorted(people):
        if start not in left:
            continue
        part = set(spread([start], left.__contains__))
        left -= part
        inside = indoors(part, free - covered, doors, people)
        while inside:
            tiles = set(spread([min(inside)], inside.__contains__))
            inside -= tiles
            found.append(tiles)
    street = free - set().union(*found)
    houses = []
    used = set()
    for tiles in found:
        pairs = [(t, n) for t in sorted(tiles) for n in neighbours(t) if n in street]
        openings = [opening(row, tiles, walkable, street, doors, used) for row in rows(pairs)]
        gaps = [way for way in openings if way and way.door is None]
        if openings and all(openings) and len(gaps) <= HOLES and not is_tent(x, tiles) and all(
                width <= WIDEST for way in openings for _, width in way.gaps(way.doors)):
            houses.append(House(tiles, openings))
            used.update(serial for way in openings for serial in way.doors.values())
    pockets = [tiles for tiles in found if not any(n in street for t in tiles for n in neighbours(t))]
    join_counters(x, houses, pockets, free)
    return houses


def is_tent(x, tiles):
    """A tent stands open in the land, as the Khans' do in the Mojave."""
    edge = tiles | {n for t in tiles for n in neighbours(t)}
    walls = [o['art'].replace('\\', '/').rsplit('/', 1)[-1].lower() for o in x.objects if o['type'] == WALL and o['tile'] in edge]
    walls = [name for name in walls if not name.startswith('block')]
    return sum(bool(TENT.match(name)) for name in walls) * 2 > len(walls)


def join_counters(x, houses, pockets, free):
    """Somebody behind a closed counter is in the same house as the customers. A wall keeps two rooms apart."""
    kinds = defaultdict(set)
    for o in x.objects:
        kinds[o['tile']].add(o['type'])
    counters = {t for t, found in kinds.items() if t not in free and SCENERY in found and WALL not in found}
    left = list(pockets)
    joined = True
    while joined:                               # a counter may stand behind another one
        joined = False
        for house in houses:
            reached = {n for t in house.tiles for c in neighbours(t) if c in counters for n in neighbours(c)}
            for tiles in [pocket for pocket in left if pocket & reached]:
                house.tiles |= tiles
                left.remove(tiles)
                joined = True


def borders(x, owners):
    """Walls may face two rooms. A cupboard against a wall belongs to just one."""
    sky = Counter(x.roofs).most_common(1)[0][0]
    free = set(x.walkable) | {o['tile'] for o in x.objects if o['door'] or o['type'] == 1}
    walls = defaultdict(set)
    contents = owners.copy()
    for tile, owner in sorted(owners.items()):
        walls[tile].add(owner)
        for n in neighbours(tile):
            walls[n].add(owner)
            if n not in free and x.roofs[square(n)] != sky:
                contents.setdefault(n, owner)
    return walls, contents
