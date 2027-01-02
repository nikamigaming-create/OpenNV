"""The insides of a mission's houses: a cell for each, and the doors between it and the land.

A room keeps the places of the land, so a spot on the map means the same indoors and outdoors. A pane hangs in every doorway,
once on each side, and the two lead to each other.
"""
import math
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from ..classic.doors import PASSAGE, WOOD, record
from ..classic.lamps import Lamps
from ..classic.paths import Level, Paths
from ..classic.rooms import EYE, GLOW, LAMP, light
from ..classic.source import M
from ..crosscountry.records import P, group, portal, rec, ref, sub
from .floors import furnished, paths
from .houses import House, Opening
from .linings import lamps

# What the houses need has a part of the mission's block that nothing else uses, so that all other numbers stay as they are.
CELLS, SHEETS, DOORS, MODELS, THINGS, END = 0x500, 0x540, 0x580, 0x680, 0x940, 0xc00
HUNG, HUNG_END = 0x1d00, 0x2000           # and its lamps another one, between the lights and the models of the land


class Numbers:
    """Form numbers from one stretch of a block, one after the other."""

    def __init__(self, what, first, end): self.what, self.next, self.end = what, first, end

    def __call__(self):
        if self.next >= self.end: raise ValueError(f'The houses have more {self.what} than there are numbers for')
        self.next += 1
        return self.next - 1


@dataclass
class Passage:
    """One doorway with its two doors. ``outer`` hangs in the land and ``inner`` in the room."""
    house: House
    way: Opening
    model: str
    outer: int
    inner: int

    @property
    def yaw(self):
        """Which way somebody looks who goes in."""
        return math.degrees(math.atan2(self.way.inward[0], self.way.inward[1])) % 360

    @property
    def middle(self): return tuple((self.way.at + (0, 0, self.way.height / 2)) * M)


class Rooms:
    """All rooms of one mission. ``loose`` and ``fixed`` take what stands in each, by the number of its house."""

    def __init__(self, title, key, base, standing):
        self.title, self.key, self.standing, self.homes = title, key, standing, standing.homes
        stretches = zip(('rooms', 'paths', 'doors', 'models', 'things'), (CELLS, SHEETS, DOORS, MODELS, THINGS), (SHEETS, DOORS, MODELS, THINGS, END))
        cell, sheet, door, self.model, self.thing = (Numbers(what, base + first, base + end) for what, first, end in stretches)
        self.hung = Numbers('lamps', base + HUNG, base + HUNG_END)
        self.loose, self.fixed = defaultdict(bytearray), defaultdict(bytearray)
        self.lit, self.lights = defaultdict(list), b''      # the lamps of the original in each house, as place and reach in metres
        self.cells = {house.number: cell() for house in self.homes}
        self.sheets = {house.number: sheet() for house in self.homes}
        self.taken = {}
        for house in self.homes:
            inside = [place for place, home in zip(standing.places, standing.owners) if home == house.number]
            self.taken[house.number] = furnished(self.homes.spots, standing.models, inside)
            for way in house.openings:
                if not way.shut: continue
                model = standing.door(way.width, way.height, True)
                name = 'shut_' + model
                standing.more[name] = standing.doors.pop(model)
                pane = Passage(house, way, name, 0, 0)
                for home in (None, house.number): standing.added.append((home, name, pane.middle, pane.yaw, 1.))
        self.passages = [Passage(house, way, standing.door(way.width, way.height, way.door), door(), door()) for house in self.homes for way in house.doorways]
        self.ids = {name: self.model() for name in (*standing.more, *standing.doors)}
        self.pathless = []

    def spot(self, number): return tuple(self.homes.spots.places[number] * M + (0, 0, EYE))

    # --- records
    def statics(self):
        """The models that are only there because of the houses."""
        return b''.join(rec('STAT', self.ids[name], sub('EDID', f'{self.key}_{name}') + sub('OBND', self._box(made)) + sub('MODL', self._file(name))) for name, made in self.standing.more.items())

    def doors(self):
        """The doors as things. What had a door in the original is called so, and the rest is a passage."""
        return b''.join(record(self.ids[name], f'{self.key}_{name}', PASSAGE, self._file(name), made[2], WOOD.title if name.startswith('door') else '')
                        for name, made in self.standing.doors.items())

    def _file(self, name): return f'FCTactics\\{self.key}\\{name}.nif'

    @staticmethod
    def _box(made): return P('<6h', *np.clip(made[2], -32000, 32000))

    def entrances(self, walk):
        """The doors in the land that its paths can lead to: number and the spot before each."""
        for passage in self.passages:
            if passage.way.inside is None or passage.way.outside is None:
                self.pathless.append(f'{passage.outer:08x}')
                continue
            spot = self.homes.spots.places[passage.way.outside] * M
            if walk.reaches(spot): yield passage.outer, tuple(spot)
            else: self.pathless.append(f'{passage.outer:08x}')

    def gates(self, gates):
        """The same by the sheet of paths on which each door lies, as the index of paths wants it."""
        doors = defaultdict(tuple)
        for door, (sheet, _) in gates.items(): doors[sheet] += (door,)
        return doors

    def outside(self, gates):
        """Every door that hangs in the land. ``gates``: the piece of path before each, as far as there is one."""
        return b''.join(self._hang(passage, passage.outer, passage.inner, passage.way.inside, passage.yaw, gates) for passage in self.passages)

    def _hang(self, passage, door, other, arrival, yaw, gates):
        """One door. ``other``: the one it leads to, and ``arrival`` the spot where somebody then stands, looking along ``yaw``."""
        leads = portal(other, self.spot(arrival), yaw)
        if door in gates: leads += sub('XNDP', P('<IHH', *gates[door], 0))
        return ref(door, self.ids[passage.model], passage.middle, passage.yaw, persist=True, extra=leads)

    def add(self):
        """Stands up what was made for the houses. Answers what of it belongs to the land, as spot and record."""
        for home, name, spot, yaw, scale in self.standing.added:
            made = ref(self.thing(), self.ids[name], spot, yaw, scale=scale)
            if home is None: yield spot, made
            else: self.loose[home] += made

    def light(self, home, spot, reach):
        """Takes note of a lamp of the original. ``reach``: in metres."""
        self.lit[home].append((np.array(spot) / M, reach))

    def hang_lamps(self):
        """New Vegas' own lamp and its light wherever a house has none near. All those of the original have to be there before."""
        ours = Lamps(self.hung())
        for house in self.homes:
            for ceiling, bulb in lamps(self.homes.spots, house, self.lit[house.number]):
                self.loose[house.number] += ref(self.hung(), LAMP, tuple(ceiling * M)) + ref(self.hung(), ours.form(GLOW), tuple(bulb * M))
        self.lights = bytes(ours.records)

    def made(self, people):
        """Every room as a record by its number, and what the index of paths needs: the sheets, and the doors on each.
        ``people``: the places of everybody, and the house of whoever is in one, as ``People`` has them."""
        rooms, listed, doors = {}, [], {}
        for house in self.homes:
            cell, sheet = self.cells[house.number], self.sheets[house.number]
            own = [passage for passage in self.passages if passage.house is house]
            starts = [passage.way.inside for passage in own] + [self.homes.spots.nearest(np.array(spot) / M) for _, spot, *_, name in people.places if people.homes.get(name) == house.number]
            ground = paths(self.homes.spots, house, self.taken[house.number], starts)
            nav, row, gates = Paths(sheet, cell, Level(0), cell).enclosed(sheet, cell, {passage.inner: self.spot(passage.way.inside) for passage in own}, ground)
            gates = {door: (sheet, triangle) for door, triangle in gates.items()}
            fixed = bytes(self.fixed[house.number]) + b''.join(self._hang(passage, passage.inner, passage.outer, passage.way.outside, (passage.yaw + 180) % 360, gates) for passage in own)
            said = sub('EDID', f'{self.key}House{house.number + 1}') + sub('FULL', f'{self.title} - House {house.number + 1}') + sub('DATA', b'\1') + sub('XCLL', light(False))
            rooms[cell] = rec('CELL', cell, said) + group(cell, 6, group(cell, 8, fixed) + group(cell, 9, nav + bytes(self.loose[house.number])))
            listed.append(row)
            doors[sheet] = tuple(gates)
        return rooms, listed, doors
