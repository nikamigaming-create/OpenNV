"""The buildings of a mission that have somebody in them, and what of the mission belongs inside.

A house is ground to walk on, under something built and shut in by walls, with somebody in it. Its storeys hang together by stairs. Where
it ends is found as in the older lands: by the smallest cut between what is shut in and the street. That cut runs through the doorways.

Every place that is shut in counts for the cut, not only the people. The stairs may be narrower than the front door, and whoever sits
upstairs would otherwise have a house that begins at the stairs.
"""
from dataclasses import dataclass, field

import numpy as np

from ..classic.houses import behind, rows, spread
from ..classic.source import M
from .spots import CUBE, INTO, Spots, among, dotted, once

SHUT_IN = .75, .9                         # the share of all ways that end at a wall where somebody is indoors. The second is for a shed beside a house
WAYS, KNEES = 16, 3                       # directions to look from a spot, and how many cubes above the floor: lower than a window
STRIDE, FARTHEST = .15, 40.               # metres of one step along such a way, and after how many it ends
EACH = 4                                  # only every so manieth spot each way is looked at
WIDEST = 5.                               # metres: a wider gap without a door is an open side, not a way in
OPEN = .2                                 # the largest share of its outline that a house may have open
MOST = 160                                # what closing all its doorways may cost. Beyond that nothing is a house
LEAF = .75                                # metres from the middle of a door to the spots that it closes
STEP_IN, STEPS = 1.2, 8                   # metres from a doorway to where somebody arrives, and how many spots away a free one may be
YARD = 64 / CUBE ** 2                     # at most this many spots in a little private yard
THICK = 4                                 # spots behind one another in the thickest wall
SETBACK = .25                             # metres from the front of a wall to the door in it
DAY = 6                                   # cubes without anything solid beyond a hole, behind which there is daylight
SIDES = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)])
DOORS = 'Door', 'RotatingDoor'            # what the original calls its doors


@dataclass
class Opening:
    """A gap in the walls. ``at``: the middle of its threshold. ``steps``: the pairs of spots, inside and outside, between which one walks
    through it. ``inside`` and ``outside``: where somebody stands who has come through."""
    at: np.ndarray
    inward: np.ndarray
    width: float
    height: float
    door: bool
    steps: list
    inside: int | None = None
    outside: int | None = None
    shut: bool = False

    def _away(self, places):
        """How far places lie behind the door, beside its middle, and above the threshold."""
        away = places - self.at
        return away[:, :2] @ self.inward[:2], away[:, :2] @ [-self.inward[1], self.inward[0]], away[:, 2]

    def holds(self, places):
        """Which places lie in the doorway itself, where the door is going to hang."""
        deep, beside, above = self._away(places)
        return (np.abs(deep) < 2 * CUBE) & (np.abs(beside) < self.width / 2 + CUBE) & (above > -CUBE) & (above < self.height + CUBE)

    def is_before(self, places):
        """Which places lie on the street's side of the door."""
        deep, beside, _ = self._away(places)
        return (deep < 0) & (deep > -4 * CUBE) & (np.abs(beside) < self.width / 2 + CUBE)


@dataclass
class House:
    """One building. ``spots``: where a body fits in it. ``cubes``: the air in it. ``people``: how many stand there."""
    number: int
    spots: np.ndarray
    openings: list
    people: int
    cubes: np.ndarray = field(default_factory=lambda: np.zeros(0, 'i8'))

    @property
    def doorways(self): return [way for way in self.openings if way.steps and not way.shut]


@dataclass
class Hole:
    """A rectangle where the room has no wall: a window, or a crack. ``corners`` go round it, ``way`` looks into the room."""
    corners: np.ndarray
    way: np.ndarray
    day: bool


class Houses:
    """All houses of a mission. Whoever asks gives and gets units of the game; metres are only used in here and in ``spots``."""

    def __init__(self, mission):
        self.spots = Spots(mission)
        self.list = []
        self.owner = np.full(len(self.spots.cubes), -1)
        self.residents = self._people(mission)
        self.doors = self._doors(mission)
        self.walls = once(self.spots.solid, *self._leaves())
        self._find()
        self._fill()

    def __iter__(self): return iter(self.list)

    def __len__(self): return len(self.list)

    # --- where they are
    def _people(self, mission):
        """The covered spots on which somebody stands."""
        places = [person['Is']['Position'] for person in mission.story['People'] if person['Is'].get('Position')]
        found = [self.spots.nearest(mission.spot(place) / M) for place in places]
        return [spot for spot in found if spot is not None and self.spots.covered[spot]]

    def _doors(self, mission):
        """The spots that a door of the original closes."""
        doors, places = set(), self.spots.places
        for thing in mission.story['Fixtures']:
            if thing['Is']['Kind'] not in DOORS or not thing['Is'].get('Position'): continue
            away = places - mission.spot(thing['Is']['Position']) / M
            doors.update(np.nonzero((np.hypot(away[:, 0], away[:, 1]) < LEAF) & (np.abs(away[:, 2]) < 2 * LEAF))[0].tolist())
        return doors

    def _find(self):
        """Looks through everything under roofs that hangs together and has people in it."""
        covered = self.spots.covered.tolist()
        left = set(self.residents)
        while left:
            part = set(spread([min(left)], covered.__getitem__, self.spots.air))
            left -= part
            self._divide(part, covered)

    def _divide(self, part, covered):
        """Finds the houses in one such part."""
        air = self.spots.air
        street = {beside for spot in part for beside in air(spot) if not covered[beside]}
        edge = {beside for spot in street for beside in air(spot)}
        looked_at = np.array(sorted(part - edge), 'i8')
        row, column = np.divmod(self.spots.columns[looked_at], self.spots.grid.wide)
        looked_at = looked_at[(row % EACH == 0) & (column % EACH == 0)]
        shut = self._shut_in(looked_at)
        for share in SHUT_IN:
            deep = set(looked_at[shut >= share].tolist())
            inside = behind(deep, part, street, self.doors, air, MOST) if deep else set()
            if self._settle(inside): return

    def _settle(self, inside):
        """Makes a house of every piece that has people and can be shut. Answers whether there was one."""
        residents = [spot for spot in self.residents if spot in inside]
        before = len(self.list)
        for start in residents:
            if start not in inside: continue
            spots = set(spread([start], inside.__contains__, self.spots.air))
            inside = inside - spots
            spots = self._drawn_back(spots)
            openings = [self._opening(row) for row in rows(self._crossings(spots), self._around)]
            people = sum(spot in spots for spot in residents)
            if not people or not self._is_shut(spots, openings): continue
            house = House(len(self.list), np.array(sorted(spots)), openings, people)
            self.owner[house.spots] = house.number
            self.list.append(house)
            self.arrive(house)
        return len(self.list) > before

    def _shut_in(self, spots):
        """For each spot the share of ways along which a wall or a door comes before the open sky."""
        grid, turns = self.spots.grid, np.arange(WAYS) * 2 * np.pi / WAYS
        way = np.tile(np.column_stack((np.cos(turns), np.sin(turns), np.zeros(WAYS))) * STRIDE, (len(spots), 1))
        at = np.repeat(self.spots.places[spots], WAYS, axis=0) + (0, 0, (KNEES + .5) * CUBE)
        shut, going = np.ones(len(at), bool), np.arange(len(at))
        for _ in range(int(FARTHEST / STRIDE)):
            at[going] += way[going]
            cubes = grid.cubes(at[going])
            on = ~among(self.walls, cubes)
            going, cubes = going[on], cubes[on]
            open_air = grid.following(self.spots.built, cubes) < 0
            shut[going[open_air]] = False
            going = going[~open_air]
            if not len(going): break
        return shut.reshape(-1, WAYS).mean(1)

    def _leaves(self):
        """The cubes that shut doors fill at the height of the knees."""
        grid, cubes = self.spots.grid, self.spots.cubes[np.array(sorted(self.doors), 'i8')]
        return [cubes + columns * grid.high + up for columns in grid.square for up in (KNEES, KNEES + 1, KNEES + 2)]

    # --- how one gets in
    def _crossings(self, spots):
        """Every step that leads out of some spots."""
        return [(spot, beside) for spot in sorted(spots) for beside in self.spots.air(spot) if beside not in spots]

    def _drawn_back(self, spots):
        """The same house with each gap where it is smallest. Under an arcade the cut may lie a step before the wall, as high as the arcade."""
        size = lambda layer: int((self.spots.tops[layer] - self.spots.cubes[layer]).sum())
        for row in list(rows(self._crossings(spots), self._around)):
            layer, passed, gone = {one for one, _ in row}, set(), set()
            smallest = size(list(layer))
            for _ in range(THICK):
                passed |= layer
                layer = {beside for spot in layer for beside in self.spots.air(spot) if beside in spots and beside not in passed}
                if not layer: break
                if size(list(layer)) < smallest: smallest, gone = size(list(layer)), set(passed)
            spots = spots - gone
        return spots

    def _around(self, spot):
        """The spots beside one, and those at its corners: a threshold may run aslant."""
        beside = self.spots.air(spot)
        return {*beside, *(other for one in beside for other in self.spots.air(one))} - {spot}

    def _opening(self, row):
        """One gap out of all the steps that lead through it."""
        pairs = np.array(row)
        first, last = (self.spots.places[pairs[:, side]] for side in (0, 1))
        inward = (first - last).sum(0) * (1, 1, 0)
        if np.linalg.norm(inward) < .1: inward = (first - last)[0] * (1, 1, 0)
        inward /= np.linalg.norm(inward)
        beside, middles = np.array([-inward[1], inward[0]]), (first + last) / 2
        across = middles[:, :2] @ beside
        at = middles.mean(0) + inward * SETBACK
        at[:2] += beside * ((across.min() + across.max()) / 2 - across.mean())
        at[2] = self.spots.heights[pairs[:, 0]].min()
        top = self.spots.grid.middles(self.spots.tops[pairs[:, 0]])[:, 2].max() - CUBE / 2
        steps = [(one, other) for one, other in row if other in self.spots.walk(one)]
        return Opening(at, inward, float(np.ptp(across)) + 2 * CUBE, float(top - at[2]), not self.doors.isdisjoint(pairs.ravel().tolist()), steps)

    def _is_shut(self, spots, openings):
        """Whether what is open are doorways, and not the missing side of a shed or a ruin."""
        if not any(way.steps for way in openings): return False
        if any(way.width > WIDEST and not way.door for way in openings): return False
        walls = sum(4 - len({int(self.spots.columns[beside]) for beside in self.spots.air(spot)}) for spot in spots) * CUBE
        opened = sum(way.width for way in openings)
        return opened <= OPEN * (walls + opened)

    def arrive(self, house, blocked=frozenset(), street=None):
        """Finds a place for the feet on either side, clear of the door and the furniture."""
        indoors = set(house.spots.tolist()) - blocked
        for way in house.doorways:
            inside, outside = (list(side) for side in zip(*way.steps))
            way.outside = self._landing(way, -1, outside, lambda spot: self.owner[spot] < 0, street)
            way.inside = self._landing(way, 1, inside, indoors.__contains__)

    def _landing(self, way, side, starts, allowed, street=None):
        goal = way.at + way.inward * STEP_IN * side
        front = {spot for spot in starts if allowed(spot)}
        seen = set(front)
        for _ in range(STEPS):
            front = {other for spot in front for other in self.spots.walk(spot) if other not in seen and allowed(other)}
            seen.update(front)
        places = self.spots.places
        free = [spot for spot in seen if (street is None or street[spot]) and (places[spot] - way.at) @ way.inward * side >= 2 * CUBE]
        return min(free, key=lambda spot: (np.linalg.norm(places[spot] - goal), spot), default=None)

    def _yard(self, house, way, street):
        """A short walk outside that ends at walls or a drop and belongs to this house alone."""
        todo = list(dict.fromkeys(other for _, other in way.steps))
        found = set(todo)
        for spot in todo:
            if len(found) > YARD or street[spot] or self.spots.edge[spot] or self.owner[spot] >= 0: return set()
            for other in self.spots.walk(spot):
                if self.owner[other] == house.number or other in found: continue
                found.add(other)
                todo.append(other)
        return found

    def check(self, walk, taken):
        """Keep only doors to the street. Say whether the walls and paths must be made again."""
        street = walk.reaches(self.spots.places * M)
        kept, changed = [], False
        for house in self:
            self.arrive(house, taken[house.number], street)
            yard = set()
            for way in house.doorways:
                if way.inside is not None and way.outside is not None: continue
                changed = True
                private = self._yard(house, way, street) if way.outside is None else set()
                if private: yard.update(private)
                else: way.shut = True
            if yard:
                house.spots = np.union1d(house.spots, list(yard))
                house.people += sum(spot in yard for spot in self.residents)
                house.openings = [way for way in house.openings if not any(other in yard for _, other in way.steps)]
            if house.doorways: kept.append(house)
        if changed:
            self.list = kept
            self.owner.fill(-1)
            for number, house in enumerate(self):
                house.number = number
                self.owner[house.spots] = number
            self._fill()
        return changed

    # --- what belongs inside
    def _fill(self):
        """The air of every house, from wall to wall and from floor to ceiling."""
        self.hard = once(self.spots.solid, self.spots.built)
        for house in self: house.cubes = self._air(house)
        air = np.concatenate([np.zeros(0, 'i8'), *(house.cubes for house in self)])
        whose = np.repeat([house.number for house in self], [len(house.cubes) for house in self]).astype(int)
        order = np.argsort(air, kind='stable')
        self.air, self.whose = air[order], whose[order]

    def _air(self, house):
        grid = self.spots.grid
        low, top = self.spots.cubes[house.spots], self.spots.tops[house.spots]
        many = top - low - 1
        air = np.repeat(low + 1, many) + np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many)
        air = once(*(air + columns * grid.high for columns in grid.square))
        air = air[~among(self.hard, air)]
        for _ in range(2):
            # A body takes the higher of two floors and the lower of two ceilings. The air between goes on to both.
            more = once(air - 1, air + 1)
            air = once(air, more[~among(self.hard, more)])
        for way in house.openings: air = air[~way.is_before(grid.middles(air))]
        return air

    def at(self, spot):
        """The number of the house in which something stands, or nothing in the open."""
        if not self.list: return None
        near = self.spots.nearest(np.asarray(spot, 'f8') / M)
        return None if near is None or self.owner[near] < 0 else int(self.owner[near])

    def plan(self):
        """The floors of all houses, as places all over them."""
        return self.spots.places[self.owner >= 0] * M

    def split(self, points, normals, order):
        """Who sees each face: whether it can be seen from outside, and a row for each house. One that nobody sees stays outside."""
        inside, outside = np.zeros((len(self), len(order)), bool), np.zeros(len(order), bool)
        if not self.list: return ~outside, inside
        for which, dots, ways in dotted(points / M, normals, order):
            before = self.spots.grid.cubes(dots + ways * INTO)
            seen, indoors = ~among(self.hard, before), among(self.air, before)
            outside[which[seen & ~indoors]] = True
            indoors &= seen
            inside[self.whose[np.searchsorted(self.air, before[indoors])], which[indoors]] = True
        return outside | ~inside.any(0), inside

    def holes(self, house):
        """Where the room would be open: its windows, and every crack. Doorways are left out, because a door hangs there."""
        grid, found = self.spots.grid, []
        for side in SIDES:
            step = int(side @ (grid.high, grid.wide * grid.high, 1))
            beyond = house.cubes + step
            bare = ~among(self.hard, beyond) & ~among(house.cubes, beyond)
            places = grid.middles(house.cubes[bare]) + side * CUBE / 2
            kept = np.ones(len(places), bool)
            for way in house.doorways: kept &= ~way.holds(places)
            places, beyond = places[kept], beyond[bare][kept]
            blind = np.zeros(len(beyond), bool)
            for far in range(1, DAY): blind |= among(self.hard, beyond + step * far)
            for day in (True, False): found += panes(places[blind != day], side, day)
        return found


def panes(places, side, day):
    """A few rectangles that cover the squares with these middles, all of them on the same side of their cubes."""
    axis = int(np.argmax(np.abs(side)))
    one, other = (n for n in range(3) if n != axis)
    layers = {}
    for place in places: layers.setdefault(round(place[axis] / CUBE), []).append(place)
    found = []
    for layer in layers.values():
        layer = np.array(layer)
        corner = layer.min(0)
        squares = np.rint((layer - corner) / CUBE).astype(int)
        for left, low, right, high in rectangles({(int(square[one]), int(square[other])) for square in squares}):
            corners = np.tile(corner, (4, 1))
            corners[:, one] += (np.array([left, right, right, left]) - .5) * CUBE
            corners[:, other] += (np.array([low, low, high, high]) - .5) * CUBE
            if np.cross(corners[1] - corners[0], corners[2] - corners[0]) @ side > 0: corners = corners[::-1]
            found.append(Hole(corners * M, -side, day))
    return found


def rectangles(squares):
    """Covers squares of a board with few rectangles: left, low, right and high of each."""
    left_over, found = set(squares), []
    for column, row in sorted(squares, key=lambda square: square[::-1]):
        if (column, row) not in left_over: continue
        right, high = column + 1, row + 1
        while (right, row) in left_over: right += 1
        while all((n, high) in left_over for n in range(column, right)): high += 1
        left_over.difference_update((n, up) for n in range(column, right) for up in range(row, high))
        found.append((column, row, right, high))
    return found
