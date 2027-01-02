"""Made-up missions, small enough to see at a glance, in the words of the real ones. They need no game and no exported file.

Everything is built of blocks as in the original: whole quarters of a metre, in metres of the mission, x east, y up, z south.
"""
import sys
from types import ModuleType, SimpleNamespace

import numpy as np

from worlds import home
from worlds.classic.nif import Skin

GROUND = 32.                               # the height at which a mission lays its ground
FACES = (                                  # the corners of each side of a block, clockwise seen from outside, and where it looks
    (((0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)), (0, 1, 0)),
    (((0, 0, 1), (1, 0, 1), (1, 0, 0), (0, 0, 0)), (0, -1, 0)),
    (((0, 1, 1), (1, 1, 1), (1, 0, 1), (0, 0, 1)), (0, 0, 1)),
    (((1, 1, 0), (0, 1, 0), (0, 0, 0), (1, 0, 0)), (0, 0, -1)),
    (((1, 1, 1), (1, 1, 0), (1, 0, 0), (1, 0, 1)), (1, 0, 0)),
    (((0, 1, 0), (0, 1, 1), (0, 0, 1), (0, 0, 0)), (-1, 0, 0)),
)


def without_kits():
    """Stands in for the two kits of ``mods`` that the builder borrows, where only ``worlds`` is checked out."""
    if (home.ROOT / 'mods/king-tide/kit').is_dir(): return
    kit, nif, people, squad = (ModuleType(name) for name in ('kit', 'kit.nif', 'kit.people', 'squad'))
    nif.Skin = Skin
    people.ASIAN = people.BLACK = people.HISPANIC = people.WHITE = 0
    people.STATS = ()
    people.Face = people.Person = lambda *said, **more: SimpleNamespace()
    people.human = lambda *said: b''
    squad.PLAYER, squad.FOLLOW, squad.TRAVEL, squad.RUN, squad.SWIM = 0x14, 1, 6, 0x2000, 0x40000
    squad.package = lambda form, name, *how: b''
    sys.modules |= {'kit': kit, 'kit.nif': nif, 'kit.people': people, 'squad': squad}


class Scenery(dict):
    """A document whose arrays lie in it as they are."""
    folder = None

    def array(self, values): return np.asarray(values)


class SmallMission:
    """What ``worlds.tactics.mission.Mission`` answers, without its files. ``block`` and the others build it up."""
    name, number, title = 'mission01', 1, 'Small Town'

    def __init__(self, side=40):
        """``side``: metres from one edge of the map to the other."""
        from worlds.tactics.mission import Mission
        self.spot = lambda places: Mission.spot(self, places)
        self.middle = np.array([side / 2, GROUND, side / 2])
        self.blocks, self.people, self.fixtures = [], [], []
        self.scenery = Scenery({'Building': ['brick'], 'Ground': ['dirt', 'sand', 'rock', 'grassy'], 'From': [0, 0, 0], 'To': [side, 64, side],
                                'Groups': [], 'Carvings': [], 'Marks': [], 'Meshes': []})
        self.story = {'People': self.people, 'Fixtures': self.fixtures, 'Speeches': [],
                      'Teams': [{'Number': n, 'Name': f'Team {n}', 'Enabled': True, 'Feelings': [0, 0, 0]} for n in range(3)],
                      'Players': [{'Number': 2, 'Team': 2}]}
        self.scene = {'Pictures': [], 'Surfaces': [{'Kind': 'plain', 'Tint': [.5, .4, .3, 1], 'Values': {}, 'Sides': 'front'}], 'Shapes': [], 'Pieces': []}
        self.places = np.zeros((0, 4, 3))
        self.arrival = self.spot([2, GROUND, 2])
        self.lamps = []
        self.side = side
        self.rough = 0.

    # --- building
    def block(self, low, high, solid=True):
        """Something built from one corner to the other. Heights count from the ground."""
        self.blocks.append((np.array(low, 'f8') + (0, GROUND, 0), np.array(high, 'f8') + (0, GROUND, 0), solid))

    def walls(self, x, z, wide, deep, high, low=0., doors=(), thick=.5):
        """Four walls round a rectangle. ``doors``: (side, from, to, top) along the side, with the height at which the wall goes on."""
        ends = {'north': ((x, z), (x + wide, z + thick)), 'south': ((x, z + deep - thick), (x + wide, z + deep)),
                'west': ((x, z), (x + thick, z + deep)), 'east': ((x + wide - thick, z), (x + wide, z + deep))}
        for side, (first, last) in ends.items():
            along = 0 if side in ('north', 'south') else 1
            at = first[along]
            for _, start, end, top in sorted(door for door in doors if door[0] == side):
                self._wall(first, last, along, at, start, low, high)
                self._wall(first, last, along, start, end, low + top, high)
                at = end
            self._wall(first, last, along, at, last[along], low, high)

    def _wall(self, first, last, along, start, end, low, high):
        if end <= start or high <= low: return
        first, last = list(first), list(last)
        first[along], last[along] = start, end
        self.block((first[0], low, first[1]), (last[0], high, last[1]))

    def hut(self, x=14, z=14, wide=6, deep=5, door=('south', 16, 17, 2.25)):
        """One room with a floor, a roof and a door."""
        self.block((x, 0, z), (x + wide, .25, z + deep))
        self.walls(x, z, wide, deep, 3.25, .25, [door])
        self.block((x, 3.25, z), (x + wide, 3.5, z + deep))

    def somebody(self, x, z, up=0., player=2):
        number = 100 + len(self.people)
        self.people.append({'Is': {'Id': f'fallout-tactics/mission/{self.name}/{number}', 'Kind': 'Actor', 'Shown': 'Somebody', 'Sprite': 'sprites/Raider.spr',
                                   'Entity': 'raider', 'Player': player, 'Position': [x, GROUND + up, z], 'Turn': [0, 0, 0, 1]}, 'Gender': 'male'})
        return number

    def door(self, x, z, up=0.):
        self.fixtures.append({'Is': {'Kind': 'Door', 'Position': [x, GROUND + up, z]}})

    def thing(self, stem, x, z, up=0., size=(1, 1, 1), plant=False):
        """A box that stands somewhere, as furniture does. ``plant``: it grows there."""
        points, normals, order, *_ = self._masonry([(np.array([-.5, 0, -.5]), np.array([.5, 1, .5]), True)], True)
        number = len(self.scene['Pieces'])
        self.scene['Pieces'].append({'Points': points, 'Normals': normals, 'Order': order.ravel()})
        self.scene['Shapes'].append([{'Piece': number, 'Surface': 0, 'Place': len(self.places)}])
        self.scenery['Groups'].append({'Shape': number, 'Model': f'tactics/{stem}.glb', 'Count': 1, 'Plant': plant})
        self.places = np.concatenate((self.places, [[*np.diag(size), (x, GROUND + up, z)]]))

    def lamp(self, x, z, up):
        self.lamps.append(({'range': 6., 'colour': [1., .8, .6], 'energy': 4.}, self.spot([x, GROUND + up, z])))

    # --- what the builder asks for
    def meshes(self, *kinds):
        if 'ground' in kinds: yield self._ground()
        for solid in (True, False):
            blocks = [block for block in self.blocks if block[2] == solid]
            if 'masonry' in kinds and blocks: yield self._masonry(blocks, solid)

    def _ground(self):
        """The bare land. ``rough``: how many metres its bumps are high and deep, as no real ground is quite level."""
        step = .5 if self.rough else 2.
        line = np.arange(0, self.side + step, step)
        x, z = (axis.ravel() for axis in np.meshgrid(line, line))
        points = np.column_stack((x, GROUND + self.rough * (1 + np.sin(1.3 * x) * np.cos(1.1 * z)), z))
        row = len(line)
        first = np.array([n * row + m for n in range(row - 1) for m in range(row - 1)])
        order = np.concatenate((np.column_stack((first, first + 1, first + row + 1)), np.column_stack((first, first + row + 1, first + row))))
        stuffs = np.zeros((len(points), 16), 'f4')
        stuffs[:, 0] = 1
        return points, np.tile([0., 1, 0], (len(points), 1)), order, np.full((len(points), 3), .2), stuffs, True

    @staticmethod
    def _masonry(blocks, solid):
        points, normals, order = [], [], []
        for low, high, _ in blocks:
            for corners, way in FACES:
                first = len(points)
                points += [low + (high - low) * corner for corner in corners]
                normals += [way] * 4
                order += [(first, first + 1, first + 2), (first, first + 2, first + 3)]
        stuffs = np.column_stack((np.zeros(len(points)), np.ones(len(points))))
        return np.array(points), np.array(normals, 'f8'), np.array(order), np.full((len(points), 4), 128, 'u1'), stuffs, solid

    def tiles(self, kind): return np.zeros((0, 3)), np.zeros((0, 3))

    def shack(self, x=14, z=14):
        """A room of boards on the bare ground, with slits between some of them, too narrow for anybody."""
        self.walls(x, z, 6, 5, 3, doors=[('south', x + 2, x + 3, 2.25), ('north', x + 3, x + 3.1, 3), ('east', z + 2, z + 2.1, 3)], thick=.25)
        self.block((x, 3, z), (x + 6, 3.25, z + 5))

    def two_storeys(self, x=12, z=12, wide=8, deep=8, door=('south', 15, 16.5, 2.25), gallery=False):
        """A house with a room above the other. Stairs half as wide as the front door lead up along the west wall, through a hole in the floor."""
        self.block((x, 0, z), (x + wide, .25, z + deep))
        if gallery:
            self.walls(x, z, wide, deep, 3.5, .25, [door])
            self.walls(x, z, wide, deep, 6.75, 3.5, [('north', x + 3, x + 4, 2.25)])
            self.block((x + 2, 3.25, z - 2), (x + 5, 3.5, z + .5))
        else: self.walls(x, z, wide, deep, 6.75, .25, [door])
        self.block((x, 6.75, z), (x + wide, 7, z + deep))
        for step in range(13): self.block((x + .5, .25, z + 5.5 - step * .25), (x + 1.25, .5 + step * .25, z + 5.75 - step * .25))
        self.block((x + .5, 3.25, z + .5), (x + wide - .5, 3.5, z + 2.5))             # the floor upstairs, round the stairs
        self.block((x + 1.25, 3.25, z + 2.5), (x + wide - .5, 3.5, z + deep - .5))
