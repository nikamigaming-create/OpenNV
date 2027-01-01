"""Puts people and animals along the road, and gives them room to live.

``life_scenes`` says who lives on which stretch and what they are up to, ``life_cast`` who they are. This page finds each of
them a spot, as near to where the story wants it as the land allows, and keeps the plants and the wreckage off it. Every spot
comes from the land and the roads, so that it moves with them.

A set piece that is built elsewhere gets its people in the same way::

    camp = life.group(scene, 'Bridge', x, y)            # a name of its own. u runs along the road, v toward it, both from the middle
    camp.fire(0, 0)                                     # things first, then people
    camp.who('Salvager', -160, 40, facing=90)
"""
import math
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import life_cast
from .records import P, ref, sources, sub
from .strewn import lay
from .walkable import ISLAND, Ground, connected, models, near_road, nearest, shrunk

NUMBERS = range(0xe000, 0xf000)                 # of a stretch: markers, people, animals, seats and marks for idle hands
GANGS = 0xf000                                  # the switch that takes away everybody who lies in wait, for those who chose a calm road
FIRE, FLAMES, GLOW, LOG = 0x13e3fd, 0x70587, 0x76d9e, 0x7c24c
BED, SIT, WARM = 0x1347ca, 0x6d086, 0x25751     # a bedroll, a place on the ground, and hands held out to the fire
MARK, HEADING = 0x3b, 0x34
STEP = 128
VIEW, NOOK = 24, 150                            # in tiles: how far one looks for a spot, and how little ground round it is a dead end
TOWN = 10500                                    # how far from the main street of a town, which has a life of its own
VERGE = 250                                     # from the middle of a road to where somebody or something may begin
BUDGET = 24                                     # live ones at most within the squares that are loaded at one time


@lru_cache(None)
def animals():
    """Every animal and machine of the games. Everybody else is a person."""
    return frozenset(form for source in sources() for form, _ in source.named(b'CREA')) | {
        life_cast.IDS[key] for key, folk in life_cast.FOLK.items() if folk.animal}


def foot(base):
    """How high above the ground the middle of a thing is when it stands there."""
    from .strewn import models as shapes, outline
    low = outline(base)[:, 2].min() if base in shapes() else models()[base].low if base in models() else 0     # a record's own box can be far off
    return -low if low < -8 else 0


@dataclass(frozen=True)
class Resident:
    meeting: str
    form: int
    number: int                                 # of the placed one
    x: float
    y: float
    link: int                                   # the mark or the one they go by, or 0
    dead: bool


def open_up(scene):
    """What a stretch has to know before anybody can move in."""
    if not hasattr(scene, 'residents'):
        scene.residents, scene.camps, scene.marks, scene.next_life = [], [], {}, iter(NUMBERS)
        scene.ground = Ground(scene)
        scene.pick(GANGS, MARK, 'Gangs', 0, 0, 0)


def group(scene, name, x, y, roam=900, room=520):
    """A new meeting at a spot that the caller has chosen. ``roam``: how far its people walk; ``room``: what stays clear of plants and wrecks."""
    open_up(scene)
    return Meeting(scene, name, x, y, roam, room)


class Meeting:
    """Some who belong together, and their things. Seen from its middle ``v`` leads to the road and ``u`` to the right of that."""

    def __init__(self, scene, name, x, y, roam, room):
        self.scene, self.name, self.x, self.y = scene, name, x, y
        self.count = 0
        road = nearest(near_road(scene.terrain, x, y), x, y)
        away = max(1., math.hypot(road[0] - x, road[1] - y))
        self.ahead = (road[0] - x) / away, (road[1] - y) / away
        self.turn = math.degrees(math.atan2(*self.ahead))
        self.roam, self.peopled, self.land = roam, False, None
        scene.haunts.append((x, y, roam))
        scene.camps.append((x, y, room))
        self.keep_clear(x, y, room)

    def keep_clear(self, x, y, room):
        """Later plants ask for ``quarters``, and later wreckage keeps off everything that was ``put``."""
        self.scene.quarters.append((x, y, room))
        steps = range(-int(room // 150), int(room // 150) + 1)
        self.scene.put += [(x + 150 * i, y + 150 * j) for i in steps for j in steps if math.hypot(i, j) * 150 <= room]

    def at(self, u, v):
        a, b = self.ahead
        return self.x + u * b + v * a, self.y - u * a + v * b

    def to_road(self, x, y):
        """How far it is to the middle of the nearest road."""
        terrain = self.scene.terrain
        return terrain.at(terrain.onroad, x, y)

    def ground(self, x, y):
        return self.scene.terrain.ground(x, y)

    def _named(self, base, x, y, z, facing, **more):
        """Something that others can refer to. Returns its form."""
        number = next(self.scene.next_life)
        self.count += 1
        self.scene.pick(number, base, f'{self.name}{self.count}', x, y, z, self.turn + facing, **more)
        return self.scene.r.world + number

    # Things

    def thing(self, base, u, v, facing=0, *, over=None, roll=0, scale=1):
        """Something of the games. It rests on the ground on its foot, or its middle is ``over`` the ground by so much.

        ``roll``: it was overturned, and lies the way it fell.
        """
        assert not self.peopled, f'{self.name}: first the things, then the people, or one of them stands inside of a thing'
        x, y = self.at(u, v)
        wide = models()[base].wide if base in models() else 60
        while over is None and self.to_road(x, y) < VERGE + wide * scale and v > -900:
            v -= 64                                                         # further back, so that no lorry hits it
            x, y = self.at(u, v)
        turn = (self.turn + facing) % 360
        if roll:
            lay(self.scene, base, x, y, turn, roll=roll, scale=scale, sunk=.03)
        else:
            self.scene.stat(base, x, y, yaw=turn, dz=foot(base) * scale - 2 if over is None else over, scale=scale)

    def use(self, base, u, v, facing=0, over=None):
        """A seat, a bed, a tool, a light, or a mark that says what idle hands do there."""
        x, y = self.at(u, v)
        number = self.scene.r.world + next(self.scene.next_life)
        self.scene.loose[math.floor(x / 4096), math.floor(y / 4096)] += ref(
            number, base, (x, y, self.ground(x, y) + (foot(base) if over is None else over)), self.turn + facing)

    def fire(self, u, v, seats=(0, 120, 240), beds=()):
        """A campfire that one can cook at, with somewhere to sit all round it, each so many degrees from the road, and beds further out."""
        self.thing(FIRE, u, v, over=0)
        self.thing(FLAMES, u, v, over=25)
        self.use(GLOW, u, v, over=90)
        for n, angle in enumerate(seats):
            a = math.radians(angle)
            self.use((SIT, WARM)[n % 3 == 2], u + 125 * math.sin(a), v + 125 * math.cos(a), angle + 180)
        for angle in beds:
            a = math.radians(angle)
            self.use(BED, u + 260 * math.sin(a), v + 260 * math.cos(a), angle + 90)

    def hidden(self, base):
        """A merchant's stock, where nobody can reach it. Returns its form."""
        return self._named(base, self.x, self.y, self.ground(self.x, self.y) - 400, 0)

    # Marks

    def post(self, u, v, facing=0, then=0):
        """A mark to stand at or to walk to, and the one after it."""
        x, y = self.free(*self.at(u, v))
        self.keep_clear(x, y, 110)
        mark = self._named(HEADING, x, y, self.ground(x, y) + 8, facing, extra=sub('XLKR', then) if then else b'')
        self.scene.marks[mark] = x, y, then
        return mark

    def round(self, *points):
        """A walk from mark to mark and round again. Returns the first mark."""
        return ring(self, self.passable([self.at(u, v) for u, v in points]))

    def passable(self, points):
        """The marks that one can walk to from each other. From now on everybody of this meeting stays on that piece of ground."""
        ground = self.scene.ground
        ground.mark()
        pieces = connected(ground.free() & (ground.shoulders() | ground.round(self.x, self.y, self.roam)))
        spots = [pieces[ground.tile(*spot)] for spot in self.reachable(points)]
        self.land = pieces == max(filter(None, spots), key=spots.count, default=-1)
        found = self.reachable(points)
        if len(found) < len(points) / 2:
            found = self.reachable(points, VIEW)        # rough land: the walk bends further round it
        if len(found) < max(2, len(points) / 2):
            raise ValueError(f'{self.scene.r.key} {self.name}: only {len(found)} of {len(points)} marks can be reached')
        return found

    def reachable(self, points, search=4):
        """The nearest free spot to each. What blocks one of them is passed by on the way to the next."""
        found = []
        for x, y in points:
            try:
                found.append(self.free(x, y, search))
            except ValueError:
                continue
        return found

    def free(self, x, y, search=VIEW):
        """The nearest spot where somebody can stand, and from where they can get away."""
        ground = self.scene.ground
        ground.mark()
        j, i = ground.tile(x, y)
        top, left = max(0, j - VIEW), max(0, i - VIEW)
        window = slice(top, j + VIEW + 1), slice(left, i + VIEW + 1)
        label = connected(ground.free()[window])
        good = (label > 0) & (np.bincount(label.ravel())[label] >= NOOK)
        # One walks only round the meeting and along the road. A wreck can cut a spot off from both, though open country lies behind it.
        here = connected((ground.free() & (ground.shoulders() | ground.round(self.x, self.y, self.roam)))[window])
        good &= (here > 0) & (np.bincount(here.ravel())[here] >= ISLAND)
        rows, columns = np.nonzero(good if self.land is None else good & self.land[window])
        spots = [ground.middle(a + top, b + left) for a, b in zip(rows, columns) if max(abs(a + top - j), abs(b + left - i)) <= search]
        spots = [spot for spot in spots if self.to_road(*spot) > VERGE + 60]
        if not spots:
            raise ValueError(f'{self.scene.r.key} {self.name}: nowhere to stand near {x:.0f}, {y:.0f}')
        best = nearest(spots, x, y)
        return (x, y) if ground.tile(*best) == (j, i) and self.to_road(x, y) > VERGE + 60 else best

    # Who lives here

    def who(self, form, u, v, facing=0, *, link=0, foe=False, dead=False, wares=0):
        """Somebody, by the name of their trade in ``life_cast`` or by a form of the games. ``link``: a mark, or the one they follow.

        ``foe``: they lie in wait for travellers, so a calm road does without them. ``wares``: the ``hidden`` stock that they sell.
        """
        form = life_cast.IDS.get(form, form)
        self.peopled = True
        x, y = self.free(*self.at(u, v))
        self.keep_clear(x, y, 110)
        extra = sub('XMRC', wares) if wares else b''
        extra += sub('XLKR', link) if link else b''
        extra += sub('XESP', P('<II', self.scene.r.world + GANGS, 0)) if foe else b''
        number = self._named(form, x, y, self.ground(x, y) + 6, facing, kind='ACRE' if form in animals() else 'ACHR', extra=extra)
        self.scene.residents.append(Resident(self.name, form, number, x, y, link, dead))
        return number

    def pack(self, form, count, spread, *, link=0, **more):
        """Several of a kind, scattered as animals stand and never in a row."""
        for n in range(count):
            angle, off = n * 2.4 + self.x % 3, spread * math.sqrt((n + .6) / count)
            self.who(form, off * math.cos(angle), off * math.sin(angle), n * 77 % 360, link=link if n == 0 else 0, **more)


def ring(meeting, points):
    """Marks at these points, each leading to the next and the last to the first. Returns the first."""
    scene = meeting.scene
    numbers = [next(scene.next_life) for _ in points]
    world = scene.r.world
    for n, (x, y) in enumerate(points):
        after = world + numbers[(n + 1) % len(points)]
        ahead = points[(n + 1) % len(points)]
        meeting.keep_clear(x, y, 110)
        meeting.count += 1
        scene.pick(numbers[n], HEADING, f'{meeting.name}{meeting.count}', x, y, scene.terrain.ground(x, y) + 8,
                   math.degrees(math.atan2(ahead[0] - x, ahead[1] - y)), extra=sub('XLKR', after))
        scene.marks[world + numbers[n]] = x, y, after
    return world + numbers[0]


# Where the meetings are

@dataclass(frozen=True)
class Beside:
    """So far along the road, -1 at the D.C. end and 1 at the Vegas end, and so far off it; a minus is the side of the other road."""
    along: float
    off: float
    low: bool = False

    def spots(self, terrain):
        side = terrain.r.side if self.low else -terrain.r.side
        y = self.along * terrain.r.mouths
        for alternate in (False, True):
            yield terrain.beside(y, side * self.off, 0, self.low, alternate)


@dataclass(frozen=True)
class Crater:
    """By one of the holes that the bombs or the mines left, so far from its middle on the side of the road."""
    kind: str
    number: int = 0
    off: float = 0

    def spots(self, terrain):
        blast = [b for b in terrain.blast if b.kind == self.kind][self.number]
        road = nearest(near_road(terrain, blast.x, blast.y), blast.x, blast.y)
        away = math.hypot(road[0] - blast.x, road[1] - blast.y)
        yield tuple(a + (b - a) * self.off / away for a, b in zip((blast.x, blast.y), road))


@dataclass(frozen=True)
class Bank:
    """On the bank of the river, so far from the middle of the bridge along the road and to the side."""
    along: float
    off: float

    def spots(self, terrain):
        yield -terrain.r.side * self.off, terrain.r.bridge + self.along


@dataclass(frozen=True)
class Stop:
    """One meeting of a stretch."""
    name: str
    where: object
    scene: object                               # the function that furnishes it
    room: int = 4                               # tiles of even ground all round the middle
    even: int = 20                              # how much such a tile may rise
    roam: int = 900
    clear: int = 480                            # what stays free of plants and wrecks
    shift: int = 12000                          # how far the land may move it
    far: int = 0                                # how far it has to stay from every road


@dataclass(frozen=True)
class Walk:
    """Somebody on the move: out along one side of a road and back along the other."""
    name: str
    start: float
    end: float
    scene: object
    low: bool = False


def reserve(scene):
    """Finds every meeting of a stretch its place, before plants and wrecks take it."""
    from .life_scenes import STRETCHES
    open_up(scene)
    scene.ground.survey()
    scene.meetings = []
    for entry in STRETCHES[scene.r.number]:
        if isinstance(entry, Stop):
            scene.meetings.append((entry, settle(scene, entry)))
        else:
            points = along(scene.terrain, entry)
            scene.meetings.append((entry, Meeting(scene, entry.name, *points[0], 700, 200)))
            for x, y in points:
                scene.meetings[-1][1].keep_clear(x, y, 110)


def build(scene):
    """Furnishes the places and lets everybody in, once all the rest stands that they have to go round."""
    for entry, meeting in sorted(scene.meetings, key=lambda pair: isinstance(pair[0], Walk)):
        if isinstance(entry, Stop):
            entry.scene(meeting)
        else:
            points = meeting.passable(along(scene.terrain, entry))
            scene.haunts += [(x, y, 300) for x, y in points]
            entry.scene(meeting, ring(meeting, points))
    alive = [one for one in scene.residents if not one.dead]
    print(scene.r.key, len(alive), 'live here,', len({one.meeting for one in alive}), 'meetings, at most', crowd([(one.x, one.y) for one in alive]),
          'of them loaded at one time', flush=True)


def settle(scene, stop):
    """Finds a meeting its spot. Where the land is full or rough it makes do with less room."""
    for room, even in ((stop.room, stop.even), (stop.room - 1, stop.even + 10), (2, 44)):
        if spot := _spot(scene, stop, room, even):
            return Meeting(scene, stop.name, *spot, stop.roam, stop.clear)
    raise ValueError(f'{scene.r.key}: no room for {stop.name} within {stop.shift}')


def _spot(scene, stop, room, even):
    """The nearest place to where it belongs with so much room all round, or nothing."""
    terrain, ground = scene.terrain, scene.ground
    ground.mark()
    rows, columns = ground.shape
    x = (np.arange(columns) + ground.left * 32 + .5) * STEP
    y = (np.arange(rows) + ground.bottom * 32 + .5) * STEP
    road, parcel, lots = (field[1:rows + 1, 1:columns + 1] for field in (terrain.onroad, terrain.parcel, terrain.lots))
    reach = room * STEP
    good = shrunk(ground.free(even), room) & ground.open & (road > max(330 + reach, stop.far)) & (parcel > reach) & (lots > reach)
    good &= ((np.abs(y) < terrain.r.mouths - 2800) & (np.abs(y - terrain.r.town_y) > TOWN))[:, None]
    for a, b, radius in taken(scene):
        good[np.hypot(x[None] - a, y[:, None] - b) < radius + reach] = False
    if terrain.r.bridge is not None:
        good &= ~((np.abs(y - terrain.r.bridge) < 700)[:, None] & (np.abs(x) < 900)[None])
    off = np.min([np.hypot(x[None] - a, y[:, None] - b) for a, b in stop.where.spots(terrain)], axis=0)
    good &= off < stop.shift
    if not good.any():
        return None
    # Further along the road is still by the road, and further away from it is not.
    worth = off + 3 * np.maximum(0, road - stop.where.off) if isinstance(stop.where, Beside) else off
    return ground.middle(*np.unravel_index(np.where(good, worth, np.inf).argmin(), off.shape))


def taken(scene):
    """What is spoken for: the tolls and the meetings so far. The sights that change from trip to trip count as lots."""
    from .roadside import tolls
    for part in tolls(scene.terrain):
        yield part.x, part.y, 2300
    yield from scene.camps


def along(terrain, walk):
    """Where a walk should lead, out on one shoulder of the road and back on the other."""
    first, last = (share * terrain.r.mouths for share in (walk.start, walk.end))
    ys = np.linspace(first, last, max(2, round(abs(last - first) / 1400)) + 1)
    return [terrain.beside(y, 520, 0, walk.low) for y in ys] + [terrain.beside(y, -520, 0, walk.low) for y in ys[::-1]]


def crowd(spots):
    """The most that are ever loaded together: five squares by five, wherever the traveller stands."""
    squares = defaultdict(int)
    for x, y in spots:
        squares[math.floor(x / 4096), math.floor(y / 4096)] += 1
    middles = {(x + i, y + j) for x, y in squares for i in range(-2, 3) for j in range(-2, 3)}
    return max((sum(squares.get((x + i, y + j), 0) for i in range(-2, 3) for j in range(-2, 3)) for x, y in middles), default=0)


def settled(scene):
    """After the ground is baked: everybody stands on it, and has a way to where they want to go."""
    from .walkable import pieces
    label, (bottom, left) = pieces(scene)
    def piece(x, y):
        return label[math.floor(y / STEP) - bottom, math.floor(x / STEP) - left]
    spots = {one.number: (one.x, one.y) for one in scene.residents} | {mark: spot[:2] for mark, spot in scene.marks.items()}
    for one in scene.residents:
        if not piece(one.x, one.y):
            raise ValueError(f'{scene.r.key} {one.meeting}: {one.form:x} has no ground at {one.x:.0f}, {one.y:.0f}')
        if one.link and piece(*spots[one.link]) != piece(one.x, one.y):
            raise ValueError(f'{scene.r.key} {one.meeting}: {one.form:x} cannot reach its mark at {spots[one.link]}')
    for mark, (x, y, after) in scene.marks.items():
        if after and piece(x, y) != piece(*spots[after]):
            raise ValueError(f'{scene.r.key}: no way on from the mark at {x:.0f}, {y:.0f} to {spots[after]}')
